"""One query in flight per poll route (#5843).

The app polls Activity, the recipe run and the stats every second or two. A poll that takes longer than that was
answered by a second, third, tenth identical query, and a dozen DuckDB threads fought Kraken for the GIL. `@single_flight`
runs a route once per (library, arguments) at a time: a caller that arrives while it runs awaits the same answer.
It also logs a route that takes over `SLOW_MS`, with how many callers the one query served.

Goes directly above the route body (below `@router.get`). The body may be `async def` or plain `def` (run in a thread).
"""
from __future__ import annotations

import asyncio
import functools
import inspect
import logging
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

SLOW_MS = 200
DEADLINE_S = 2.0  # a caller waits this long for a running flight, then takes the last good answer marked stale (#8457)
STALE_KEYS = 32  # last good answers kept, least recently used dropped
STALE_MAX_AGE_S = 5 * DEADLINE_S  # an older answer is never served as stale
WARN_MS = 1000  # a poll this slow is a warning naming the library (#6446)
# A poll over WARN_MS is not run again for as long as it took, at most STALE_MAX_AGE_S: the stale answer it serves meanwhile
# is no older than that (#9437).


def _key(route: str, kwargs: dict[str, Any]) -> tuple[Any, ...]:
    # The engine runs two uvicorn servers (UDS, and TCP for sharing), each with its own loop. A Future belongs to the
    # loop that made it: a poll arriving on the other loop while one is in flight got "got Future attached to a
    # different loop" -- eight 500s on the run-status poll on the Air (2026-10-30). One flight per loop.
    parts: list[Any] = [route, id(asyncio.get_running_loop())]
    for name in sorted(kwargs):
        value = kwargs[name]
        path = getattr(value, "path", None)
        parts.append((name, str(path) if path is not None and hasattr(value, "execute") else repr(value)))
    return tuple(parts)


def _rows(result: Any) -> int | None:
    items = getattr(result, "items", result)
    try:
        return len(items) if not callable(items) else None
    except TypeError:
        return None


def _stale(result: Any) -> Any:
    """`result` marked stale, or None when it has no way to say so (a route's answer is a dict or a model with `stale`)."""
    if isinstance(result, dict):
        return {**result, "stale": True}
    if "stale" in getattr(type(result), "model_fields", {}):
        return result.model_copy(update={"stale": True})
    return None


def single_flight(fn: Callable[..., Any] | None = None, *, backoff: bool = False) -> Any:
    """`@single_flight`, or `@single_flight(backoff=True)` for a poll that is not run again for as long as a slow run took
    (#9437): only the Activity poll opts in; a route whose answer is kept by generation (the Start plan) must not
    hand out a stale answer as current."""
    if fn is None:
        return functools.partial(single_flight, backoff=backoff)
    route = f"{fn.__module__.rsplit('.', 1)[-1]}.{fn.__name__}"
    flights: dict[tuple[Any, ...], asyncio.Future] = {}
    stats = {"served": 0}
    last_good: OrderedDict[tuple[Any, ...], tuple[float, Any, float]] = OrderedDict()

    async def run(args: tuple[Any, ...], kwargs: dict[str, Any], key: tuple[Any, ...]) -> Any:
        started = time.monotonic()
        try:
            if inspect.iscoroutinefunction(fn):
                result = await fn(*args, **kwargs)
            else:
                result = await asyncio.to_thread(fn, *args, **kwargs)
        finally:
            flights.pop(key, None)
        now = time.monotonic()
        ms = (now - started) * 1000
        if key[0] != "positional":  # kept with its backoff end, so both are bounded by STALE_KEYS
            last_good[key] = (now, result, now + min(ms / 1000, STALE_MAX_AGE_S) if backoff and ms > WARN_MS else 0.0)
            last_good.move_to_end(key)
            while len(last_good) > STALE_KEYS:
                last_good.popitem(last=False)
        if ms > WARN_MS:
            db = kwargs.get("db")
            logger.warning("slow poll %s took %d ms on library %s", route, ms, getattr(db, "path", None))
        elif ms > SLOW_MS:
            logger.info("poll %s took %d ms (%s rows); %d callers were served from a running query so far",
                        route, ms, _rows(result), stats["served"])
        return result

    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        key = _key(route, kwargs) if not args else None
        if key is None:  # called positionally (a test): no sharing
            return await run(args, kwargs, ("positional", id(args)))
        flight = flights.get(key)
        kept = last_good.get(key)
        if flight is None and kept is not None and time.monotonic() < kept[2]:
            # a slow poll just ran: its last good answer, stale, until the backoff ends
            stale = _stale(kept[1])
            if stale is not None:
                return stale
        if flight is None:
            flight = flights[key] = asyncio.ensure_future(run(args, kwargs, key))
        else:
            stats["served"] += 1
        if kept is not None and time.monotonic() - kept[0] > STALE_MAX_AGE_S:
            del last_good[key]
            kept = None
        stale = _stale(kept[1]) if kept is not None else None
        if stale is None:
            return await asyncio.shield(flight)
        try:
            return await asyncio.wait_for(asyncio.shield(flight), DEADLINE_S)
        except asyncio.TimeoutError:
            return stale

    wrapper.single_flight_stats = stats  # type: ignore[attr-defined]
    return wrapper
