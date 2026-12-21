"""A quit checkpoints before it pauses runs, and a checkpoint never runs inside another thread's transaction (#8053,
`data.durability.quit-checkpoints-first`)."""
from __future__ import annotations

import asyncio
import threading
import time

import pytest

from fichero_server.api import main as api_main
from fichero_server.db import Database
from fichero_server.db.manager import DatabaseManager


@pytest.mark.timeout(60, method="thread")
@pytest.mark.asyncio
async def test_the_checkpoints_come_before_a_run_that_will_not_pause(monkeypatch) -> None:
    from fichero_server.db.manager import db_manager
    from fichero_server.execution import runner

    monkeypatch.setattr(api_main, "_seed_builtin_providers", lambda: None)
    monkeypatch.setattr(api_main, "_collapse_duplicate_providers", lambda: None)
    seen: list[str] = []
    monkeypatch.setattr(db_manager, "checkpoint_all", lambda: seen.append("checkpoint"))
    monkeypatch.setattr("fichero_server.db.app.checkpoint_app_db", lambda: seen.append("app-db"))

    async def never_pauses() -> int:
        seen.append("pause-started")
        await asyncio.sleep(3600)
        return 0

    monkeypatch.setattr(runner, "pause_live_runs_for_shutdown", never_pauses)
    started = time.monotonic()
    with pytest.raises(RuntimeError, match="the body failed"):
        async with api_main.lifespan(api_main.app):
            raise RuntimeError("the body failed")

    assert seen[:3] == ["checkpoint", "app-db", "pause-started"], seen
    assert time.monotonic() - started < 30, "a run that would not pause held the quit"


def _library(tmp_path):
    path = tmp_path / "Lib.fichero"
    path.mkdir()
    manager = DatabaseManager()
    db = Database(path / "fichero.duckdb")
    manager._databases[manager._cache_key(path)] = db
    return manager, db, path


def test_quiesce_waits_for_a_transaction_on_another_thread(tmp_path) -> None:
    manager, db, path = _library(tmp_path)
    inside, release = threading.Event(), threading.Event()

    def long_transaction() -> None:
        with db.transaction():
            db.conn.execute("CREATE TABLE IF NOT EXISTS t8053 (x INTEGER)")
            db.conn.execute("INSERT INTO t8053 VALUES (1)")
            inside.set()
            release.wait(30)

    worker = threading.Thread(target=long_transaction)
    worker.start()
    try:
        assert inside.wait(30)
        threading.Timer(0.5, release.set).start()
        manager.quiesce_database(path, checkpoint=True)  # waits for the gate, then checkpoints
    finally:
        release.set()
        worker.join(30)
    assert db.conn.execute("SELECT count(*) FROM t8053").fetchone()[0] == 1


def test_close_does_not_wait_forever_for_a_transaction(tmp_path, monkeypatch) -> None:
    manager, db, _ = _library(tmp_path)
    monkeypatch.setattr("fichero_server.db.CLOSE_GATE_WAIT_SECONDS", 0.2)
    holding, release = threading.Event(), threading.Event()

    def hold_gate() -> None:
        with db._transaction_gate:
            holding.set()
            release.wait(30)

    worker = threading.Thread(target=hold_gate)
    worker.start()
    try:
        assert holding.wait(30)
        started = time.monotonic()
        manager.close_all()  # logs the library it could not close and returns
        assert time.monotonic() - started < 10
    finally:
        release.set()
        worker.join(30)
    db.close()


def test_a_busy_quiesce_leaves_the_library_registered_and_open(tmp_path) -> None:
    from fichero_server.db.manager import DatabaseBusy

    manager, db, path = _library(tmp_path)
    holding, release = threading.Event(), threading.Event()

    def hold_gate() -> None:
        with db._transaction_gate:
            holding.set()
            release.wait(30)

    worker = threading.Thread(target=hold_gate)
    worker.start()
    try:
        assert holding.wait(30)
        with pytest.raises(DatabaseBusy):
            manager.quiesce_database(path, checkpoint=True, close=True, timeout=0.2)
        assert manager.open_library_paths(), "the library was dropped from the table though it was never closed"
    finally:
        release.set()
        worker.join(30)
    assert db.conn.execute("SELECT 1").fetchone() == (1,)
    db.close()
