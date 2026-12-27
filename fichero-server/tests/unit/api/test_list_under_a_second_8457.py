"""`activity.list-under-a-second` (#8457): the background-jobs poll answers fast with 1,000+ jobs, a slow flight does not hold
its callers past a deadline, and a poll does not open a checkpointer per run."""
from __future__ import annotations

import asyncio
import time

from fichero_server.api.routes.system import activity
from fichero_server.core import single_flight as single_flight_module
from fichero_server.core.single_flight import single_flight
from fichero_server.execution import jobs, run_page_jobs


def _thousand_jobs(db) -> None:
    jobs._ensure(db)
    db.execute(
        "INSERT INTO jobs (id, kind, subject, state, created_at, started_by) "
        "SELECT 'j' || i, CASE WHEN i % 2 = 0 THEN 'make-thumbnail' ELSE 'embed-for-search' END, 'doc' || i, "
        "CASE WHEN i < 900 THEN 'waiting' WHEN i < 960 THEN 'running' ELSE 'failed' END, "
        "now() - to_seconds(2000 - i), 'automatic' FROM range(1200) t(i)")


def test_the_jobs_list_answers_in_under_a_second_with_a_thousand_jobs(db):
    _thousand_jobs(db)
    from fichero_server.workflows.activity import get_activity_tracker

    async def runs():  # the route lists up to 50 live workflow runs, each with its account
        store = get_activity_tracker(str(db.path)).store
        for i in range(50):
            await store.save_workflow_run(f"run-{i}", "wf", "Workflow", status="running")

    asyncio.run(runs())
    asyncio.run(activity.list_background_jobs(db=db, archived=False))  # the first call may add columns and warm caches
    started = time.monotonic()
    answer = asyncio.run(activity.list_background_jobs(db=db, archived=False))
    elapsed = time.monotonic() - started
    assert answer.count > 0
    assert elapsed < 1.0, f"the list took {elapsed:.2f} s"


def test_a_caller_waits_its_deadline_then_gets_the_last_good_answer_marked_stale(monkeypatch):
    monkeypatch.setattr(single_flight_module, "DEADLINE_S", 0.3)
    delay = {"s": 0.0}

    @single_flight
    async def poll(key: str = "a") -> dict:
        await asyncio.sleep(delay["s"])
        return {"key": key, "n": 1}

    async def go():
        first = await poll(key="a")  # a good answer is kept
        delay["s"] = 5.0
        slow = asyncio.ensure_future(poll(key="a"))  # the 5 s query
        await asyncio.sleep(0.05)
        started = time.monotonic()
        second = await poll(key="a")
        waited = time.monotonic() - started
        slow.cancel()
        return first, second, waited

    first, second, waited = asyncio.run(go())
    assert first == {"key": "a", "n": 1}
    assert second == {"key": "a", "n": 1, "stale": True}
    assert waited < 1.0


def test_a_poll_does_not_open_a_checkpointer_per_call(db, monkeypatch):
    from fichero_server.workflows import checkpointer as cp
    from fichero_server.workflows import run_account

    opened = []
    real = cp.AsyncDuckDBCheckpointer.from_db_path.__func__

    def counting(cls, *args, **kwargs):
        opened.append(args)
        return real(cls, *args, **kwargs)

    monkeypatch.setattr(cp.AsyncDuckDBCheckpointer, "from_db_path", classmethod(counting))
    run_account._READERS.clear()
    for _ in range(5):
        asyncio.run(run_account._checkpoint(db, "thread-x"))
    assert len(opened) == 1


def test_closing_a_library_releases_its_kept_reader(db):
    from fichero_server.workflows import run_account

    run_account._READERS.clear()
    asyncio.run(run_account._checkpoint(db, "thread-x"))
    assert len(run_account._READERS) == 1
    reader = next(iter(run_account._READERS.values()))
    run_account.release_readers(db.path)
    assert not run_account._READERS
    import duckdb
    try:
        reader.conn.execute("SELECT 1")
    except duckdb.Error:
        pass
    else:
        raise AssertionError("the reader's connection is still open")


def test_a_last_good_answer_too_old_is_not_served_as_stale(monkeypatch):
    monkeypatch.setattr(single_flight_module, "DEADLINE_S", 0.1)
    monkeypatch.setattr(single_flight_module, "STALE_MAX_AGE_S", 0.0)
    delay = {"s": 0.0}

    @single_flight
    async def slow(key: str = "a") -> dict:
        await asyncio.sleep(delay["s"])
        return {"key": key}

    async def aged():
        await slow(key="a")
        delay["s"] = 0.5
        started = time.monotonic()
        answer = await slow(key="a")
        return answer, time.monotonic() - started

    answer, took = asyncio.run(aged())
    assert "stale" not in answer and took >= 0.4  # waited for the fresh answer: the old one was too old to serve


def test_execution_locations_are_read_once_for_fifty_runs(db, monkeypatch):
    import json

    jobs._ensure(db)
    expected = {}
    for i in range(50):
        run = f"run-{i}"
        kind = ["none", "local", "cloud", "remote"][i % 4]
        expected[run] = {"none": None, "local": "this-mac", "cloud": "cloud", "remote": "cluster"}[kind]
        if kind == "none":
            continue
        detail = json.dumps({"usage": [{"place": "provider"}]}) if kind == "cloud" else None
        page_kind = "remote-read" if kind == "remote" else "make-thumbnail"
        parent = run if i % 8 < 4 else f"{run}:step"  # a page job sits under the run or under one of its steps
        db.execute("INSERT INTO jobs (id, kind, subject, state, created_at, parent_id, detail) "
                   "VALUES (?, ?, ?, 'done', now(), ?, ?)", [f"p{i}", page_kind, f"d{i}", parent, detail])
    monkeypatch.setattr(activity, "_lane_of", lambda kind: "remote" if kind == "remote-read" else "local")
    queries = []
    real = run_page_jobs.page_jobs_of_runs
    monkeypatch.setattr(run_page_jobs, "page_jobs_of_runs", lambda *a, **k: (queries.append(a[1]), real(*a, **k))[1])
    assert activity._runs_on_of_runs(db, list(expected)) == expected
    assert len(queries) == 1


def test_a_run_with_thousands_of_page_jobs_is_read_up_to_its_cap_and_leaves_the_others_whole(db):
    jobs._ensure(db)
    db.execute("INSERT INTO jobs (id, kind, subject, state, created_at, parent_id) "
               "SELECT 'big' || i, 'make-thumbnail', 'd' || i, 'done', now(), CASE WHEN i % 2 = 0 THEN 'run-big' ELSE 'run-big:step' END "
               "FROM range(3000) t(i)")
    db.execute("INSERT INTO jobs (id, kind, subject, state, created_at, parent_id) VALUES ('s1', 'make-thumbnail', 'x', 'done', now(), 'run-small')")
    read = run_page_jobs.page_jobs_of_runs(db, ["run-big", "run-small", "run-none"])
    assert len(read["run-big"]) == 200 and len(read["run-small"]) == 1 and read["run-none"] == []
    assert len(run_page_jobs.page_jobs_of_runs(db, ["run-big"], limit=5)["run-big"]) == 5


def test_wildcard_characters_in_a_run_id_match_only_that_run(db):
    jobs._ensure(db)
    for i, parent in enumerate(["a_b", "a_b:step", "aXb", "aXb:step", "a%", "abc:step", "a:b"]):
        db.execute("INSERT INTO jobs (id, kind, subject, state, created_at, parent_id) VALUES (?, 'make-thumbnail', 'd', 'done', now(), ?)",
                   [f"w{i}", parent])
    read = run_page_jobs.page_jobs_of_runs(db, ["a_b", "a%", "a", "a:b"])
    assert [len(read[t]) for t in ("a_b", "a%", "a", "a:b")] == [2, 1, 1, 1]  # "a" holds "a:b"'s row under its step prefix


def test_the_slow_poll_warning_names_each_timed_stage(monkeypatch, caplog):
    monkeypatch.setattr(single_flight_module, "WARN_MS", 20)

    @single_flight
    async def poll(key: str = "a") -> dict:
        with single_flight_module.stage("where"):
            await asyncio.sleep(0.05)
        with single_flight_module.stage("queue"):
            await asyncio.sleep(0.01)
        return {}

    with caplog.at_level("WARNING"):
        asyncio.run(poll(key="a"))
    line = next(r.getMessage() for r in caplog.records if "slow poll" in r.getMessage())
    assert "'where': " in line and "'queue': " in line

