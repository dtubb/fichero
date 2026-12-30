"""A set-aside WAL is one Activity note, once per file (`data.recovery.unreplayable-wal-is-set-aside`, owner 2026-12-27, #8775)."""

from __future__ import annotations

import os
import signal
import subprocess
import sys

import pytest

from fichero_server.core import duckdb_session
from fichero_server.workflows import activity

_POISON = r"""
import os, signal, sys, duckdb
c = duckdb.connect(sys.argv[1])
c.execute("CREATE TABLE clients (id VARCHAR PRIMARY KEY, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
c.execute("CHECKPOINT")
c.execute("ALTER TABLE clients ADD COLUMN key_algorithm VARCHAR")
os.kill(os.getpid(), signal.SIGKILL)
"""


class _Tracker:
    def __init__(self, db_path: str):
        self.logged: list[tuple[object, str, object]] = []

    def log(self, type, message, level=None, **_):
        self.logged.append((type, message, level))


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    for registry in (duckdb_session._wal_set_aside, duckdb_session._wal_activity_pending, activity._activity_trackers):
        registry.clear()
    monkeypatch.setattr(activity, "ActivityTracker", _Tracker)
    monkeypatch.setattr(activity, "on_background_loop", lambda coro: coro.close(), raising=False)
    yield
    for registry in (duckdb_session._wal_set_aside, duckdb_session._wal_activity_pending, activity._activity_trackers):
        registry.clear()


def test_a_set_aside_wal_notes_activity_once(tmp_path, monkeypatch):
    monkeypatch.setattr("fichero_server.execution.runner.on_background_loop", lambda coro: coro.close())
    path = tmp_path / "library.duckdb"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    done = subprocess.run([sys.executable, "-c", _POISON, str(path)], env=env, capture_output=True, text=True, timeout=180)
    assert done.returncode == -signal.SIGKILL, done.stderr
    duckdb_session.connect_utc(str(path)).close()

    tracker = activity.get_activity_tracker(str(path))
    assert len(tracker.logged) == 1
    kind, message, level = tracker.logged[0]
    assert kind == activity.ActivityType.SYSTEM_WARNING and level == activity.ActivityLevel.WARNING
    assert "library.duckdb" in message and "unreplayable" in message
    assert str(tmp_path) not in message

    assert activity.get_activity_tracker(str(path)) is tracker
    assert len(tracker.logged) == 1, "once per file: a second look at the tracker writes no second note"
    assert duckdb_session.take_wal_set_aside_activity(path) is None
