"""Embeds a live run collects and queues once, when it settles (`runner.local.embed-once-the-run-settles`, #8112)."""
from __future__ import annotations

import logging
import threading
from typing import Any

logger = logging.getLogger(__name__)

#: Per live run: the pages it saved, whose embed waits for the run to settle (`runner.local.embed-once-the-run-settles`, #8112).
#: In memory, like the run: `release_held_embeds` settles it however the run ends.
_held_lock = threading.Lock()
_held_embeds: dict[str, dict[str, Any]] = {}


def hold_for_run(run_id: str, doc_id: str, db: Any, library: str, *, names: bool = False) -> bool:
    """True, and noted, when `run_id` is a live run: the page's embed is collected, once per page, not queued.
    `names` also collects the page's re-read of names, queued with the embed (#8220: a line write is not a correction)."""
    from fichero_server.execution.runner import LIVE_RUN_STATUSES, _running_workflows

    state = _running_workflows.get(run_id) or {}
    if state.get("status") not in LIVE_RUN_STATUSES:
        return False
    run_id = state.get("recipe_run") or run_id  # a recipe step's pages wait for the recipe's last step, not the step's end
    with _held_lock:
        held = _held_embeds.setdefault(run_id, {"docs": {}, "names": {}, "db": db, "library": library})
        held["docs"][doc_id] = None  # a dict keeps the order the pages were saved in
        if names:
            held["names"][doc_id] = None
    return True


def release_held_embeds(run_id: str) -> int:
    """The run stopped, however (completed, failed, cancelled, paused): queue one embed per page it saved, on the text
    it left. Returns how many."""
    with _held_lock:
        held = _held_embeds.pop(run_id, None)
    if not held or not held["docs"]:
        return 0
    from fichero_server.importers.derivatives import _enqueue_embeds

    try:
        _enqueue_embeds(held["db"], held["library"], list(held["docs"]))
        if held["names"]:
            from fichero_server.actions.page_text_cache import queue_reread_names
            from fichero_server.core.timeutil import utc_now

            queue_reread_names(held["db"], list(held["names"]), utc_now(), started_by="automatic")
    except Exception:  # noqa: BLE001 -- the run's own cleanup and its stream end come after this call
        logger.exception("run %s: the held embeds could not be queued", run_id)
        return 0
    return len(held["docs"])


def held_embed_reason(lane_name: str, kind: str) -> str | None:
    """Why a background embed waits while a run a person started reads with a heavy model: it names the run
    (`activity.lane.held-embed-says-why`, #8112). None for any other row."""
    from fichero_server.execution import jobs

    if lane_name != "embed" or not jobs.is_light(jobs.KINDS[kind].model if kind in jobs.KINDS else None):
        return None
    if not jobs._kraken_pages_in_flight():
        return None
    from fichero_server.execution.runner import LIVE_RUN_STATUSES, _running_workflows

    names = sorted({s.get("workflow_name") or "the run" for s in list(_running_workflows.values())
                    if s.get("status") in LIVE_RUN_STATUSES})
    return f"Waiting for {', '.join(names) if names else 'the Kraken run'} to finish"
