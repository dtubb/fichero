"""How the Start plan is worked out for a poll (`GET /api/recipes/project/start`), taken out of `recipes.py` to keep it under its length cap.

A plan is worked out once at a time per shape (`single_flight`) and kept when it lands (`change_cache`, and `_LAST_PLAN` for a poll that
will not wait). A poll that has an earlier plan of the same shape waits at most `PLAN_WAIT_S` for the new one; past it, the earlier plan
answers and the new one is there for the next poll. The app's request deadline is 60 s and a busy engine made the plan run past it (2026-12-10)."""

from __future__ import annotations

import asyncio
from typing import Any, Callable, Optional

from fichero_server.core.single_flight import single_flight
from fichero_server.recipes.cloud_cap import only_if_set

PLAN_WAIT_S = 4.0
_LAST_PLAN: dict[tuple, dict[str, Any]] = {}  # the latest plan of each shape, per library
_LAST_PLAN_CAP = 32


@single_flight
async def plan_once(*, start_plan: Callable[..., dict], db: Any, folder_id: Optional[str], clusters: tuple[str, ...], first_pages: Optional[int],
                    setup_saved: Any = None, steps: tuple[str, ...] = (), key: Any = None) -> dict[str, Any]:
    """`setup_saved` only keys the flight: a load after a save gets a plan of its own. A plan a caller is already waiting for is shared: past
    the app's deadline, asking again stacked plans, each from the start. Off the loop: the plan reads every page's lines (variant A's price)
    and waits on the database's gate. With a `key` the flight keeps its plan itself, so a caller that gave up on it still leaves it kept."""
    from fichero_server.api.change_stream import library_generation
    from fichero_server.core import change_cache

    library = str(db.path.parent)
    generation = library_generation(library)
    plan = await asyncio.to_thread(lambda: start_plan(db, folder_id, clusters=clusters, **only_if_set(first_pages=first_pages, steps=steps or None)))
    if key is not None:
        change_cache.put(library, key, generation, plan)
        _LAST_PLAN[(library, folder_id, clusters, first_pages, steps)] = plan
        while len(_LAST_PLAN) > _LAST_PLAN_CAP:
            _LAST_PLAN.pop(next(iter(_LAST_PLAN)))
    return plan


async def plan_or_earlier(*, library: str, key: tuple, **flight: Any) -> tuple[dict[str, Any], bool]:
    """The plan for `key` and whether it is current: the earlier plan of this shape is not, once the new one is slow. LookupError passes."""
    running = asyncio.ensure_future(plan_once(key=key, **flight))
    running.add_done_callback(lambda f: f.cancelled() or f.exception())  # read, so a plan nobody waited for logs no "never retrieved"
    earlier = _LAST_PLAN.get((library, flight["folder_id"], flight["clusters"], flight["first_pages"], flight["steps"]))
    if earlier is None:
        return await running, True
    try:
        return await asyncio.wait_for(asyncio.shield(running), PLAN_WAIT_S), True
    except asyncio.TimeoutError:
        return earlier, False
