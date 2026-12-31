"""A poll that ran slow is not run again at once (#9437): its callers get the last good answer, marked stale, for as long
as the slow run took (capped), so the activity poll stops queueing behind itself on every open library."""
import asyncio
from types import SimpleNamespace

from fichero_server.core import single_flight


class _Db:
    path = "/lib/a/library.duckdb"

    def execute(self):  # makes the key use the library path
        ...


def test_a_slow_poll_is_not_rerun_during_its_backoff(monkeypatch):
    monkeypatch.setattr(single_flight, "WARN_MS", 1000)
    now = [100.0]  # a clock the poll itself advances: a 5 s run, without waiting 5 s
    monkeypatch.setattr(single_flight, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: list[int] = []

    @single_flight.single_flight(backoff=True)
    async def poll(*, db):
        calls.append(1)
        now[0] += 5.0
        return {"n": len(calls)}

    async def go():
        db = _Db()
        first = await poll(db=db)
        second = await poll(db=db)
        return first, second

    first, second = asyncio.run(go())
    assert first == {"n": 1}
    assert second == {"n": 1, "stale": True}
    assert len(calls) == 1


def test_a_fast_poll_runs_every_time():
    calls: list[int] = []

    @single_flight.single_flight(backoff=True)
    async def poll(*, db):
        calls.append(1)
        return {"n": len(calls)}

    async def go():
        db = _Db()
        return await poll(db=db), await poll(db=db)

    assert asyncio.run(go()) == ({"n": 1}, {"n": 2})


def test_the_backoff_ends_after_the_slow_run_took(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(single_flight, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: list[int] = []

    @single_flight.single_flight(backoff=True)
    async def poll(*, db):
        calls.append(1)
        now[0] += 5.0  # a 5 s run: backed off for 5 s
        return {"n": len(calls)}

    async def go():
        db = _Db()
        await poll(db=db)
        during = await poll(db=db)
        now[0] += 5.0
        return during, await poll(db=db)

    during, after = asyncio.run(go())
    assert during == {"n": 1, "stale": True}
    assert after == {"n": 2}


def test_a_route_that_does_not_opt_in_is_never_backed_off(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(single_flight, "time", SimpleNamespace(monotonic=lambda: now[0]))
    calls: list[int] = []

    @single_flight.single_flight
    async def plan(*, db):
        calls.append(1)
        now[0] += 5.0
        return {"n": len(calls)}

    async def go():
        db = _Db()
        return await plan(db=db), await plan(db=db)

    assert asyncio.run(go()) == ({"n": 1}, {"n": 2})


def test_the_activity_jobs_poll_opts_in():
    import inspect

    from fichero_server.api.routes.system import activity

    source = inspect.getsource(activity)
    assert "@single_flight(backoff=True)\n@_reads_committed\nasync def list_background_jobs" in source
