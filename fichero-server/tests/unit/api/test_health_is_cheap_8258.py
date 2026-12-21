"""`/api/health` is answered from memory (#8258): no app-database open, no Tailscale, no scipy import."""
from __future__ import annotations

import sys
import threading

from fichero_server.db import app as app_module
from fichero_server.llm import kraken_runtime
from fichero_server.security import sharing_report


def _reset(monkeypatch):
    monkeypatch.setattr(sharing_report, "_block", None)
    sharing_report._scheduled.clear()


def test_first_sharing_block_opens_no_database_and_runs_no_tailscale(monkeypatch):
    _reset(monkeypatch)
    started = threading.Event()
    release = threading.Event()

    def slow_reading():
        started.set()
        release.wait(5)

    monkeypatch.setattr(sharing_report, "read_now", slow_reading)
    monkeypatch.setattr(app_module, "get_app_db", lambda: (_ for _ in ()).throw(AssertionError("health opened the app db")))
    monkeypatch.setattr(sharing_report, "_facts", lambda: (_ for _ in ()).throw(AssertionError("health asked Tailscale")))
    try:
        block = sharing_report.health_block()  # returns while the reading is still running
        assert started.wait(5)
        assert block.tailnet_forward == "unknown" and block.addresses == []
    finally:
        release.set()


def test_a_finished_reading_is_what_health_serves_next(monkeypatch):
    _reset(monkeypatch)
    marker = object()
    monkeypatch.setattr(sharing_report, "_block", (sharing_report.time.monotonic(), marker))
    assert sharing_report.health_block() is marker


def test_health_reads_kraken_version_without_importing_scipy(monkeypatch):
    from fichero_server.api import main

    monkeypatch.setattr(kraken_runtime, "is_installed", lambda: True)
    monkeypatch.setattr(main, "package_version", lambda name: "9.9")
    monkeypatch.setattr(main, "_held_dependencies", None)
    monkeypatch.setattr(main, "_static_dependency_versions", lambda: {})
    for name in [m for m in sys.modules if m == "scipy" or m.startswith("scipy.")]:
        monkeypatch.delitem(sys.modules, name)
    assert main._dependency_versions()["kraken"] == "9.9"
    assert "scipy" not in sys.modules


def test_app_database_rebuilds_indexes_once_not_every_open(tmp_path, monkeypatch):
    calls = []
    real = app_module.app_backup.rebuild_secondary_indexes
    monkeypatch.setattr(app_module.app_backup, "rebuild_secondary_indexes", lambda conn: calls.append(1) or real(conn))
    path = tmp_path / "app.duckdb"
    first = app_module.AppDatabase(path)
    first.conn.execute("CHECKPOINT")
    first.conn.close()
    assert len(calls) <= 1
    app_module.AppDatabase(path).conn.close()
    assert len(calls) <= 1  # the second open found the one-time repair recorded and rebuilt nothing
    assert app_module.AppDatabase(path).get_setting(app_module.app_backup.INDEXES_REPAIRED_SETTING) == "1"
