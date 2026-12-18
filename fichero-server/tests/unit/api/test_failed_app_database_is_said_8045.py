"""An app database that will not open is said on health and ends the engine (#8045).

It used to be swallowed by the provider seed: the engine reported itself started and every request retried the open.
The unopenable file is the real poisoned-WAL fixture of #8041, with recovery switched off.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading

import duckdb
import httpx
import pytest

from fichero_server.api import main as api_main
from fichero_server.core import duckdb_session
from fichero_server.db import app as app_module

_POISON = r"""
import os, signal, sys, duckdb
c = duckdb.connect(sys.argv[1])
c.execute("CREATE TABLE clients (id VARCHAR PRIMARY KEY, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
c.execute("CHECKPOINT")
c.execute("ALTER TABLE clients ADD COLUMN key_algorithm VARCHAR")
os.kill(os.getpid(), signal.SIGKILL)
"""


def _poisoned(path) -> None:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    done = subprocess.run([sys.executable, "-c", _POISON, str(path)], env=env, capture_output=True, timeout=120)
    assert done.returncode == -signal.SIGKILL


@pytest.mark.timeout(90, method="thread")
@pytest.mark.asyncio
async def test_an_unopenable_app_database_gives_not_ready_health_and_a_non_zero_exit(tmp_path, monkeypatch):
    path = tmp_path / "app.duckdb"
    _poisoned(path)
    monkeypatch.setattr(type(app_module.settings), "app_db_path", property(lambda self: path))
    monkeypatch.setattr(app_module, "_app_db", None, raising=False)
    # recovery off: the file stays unopenable, as any other open failure would
    monkeypatch.setattr(duckdb_session, "_connect_or_set_wal_aside", lambda database, kwargs, key: duckdb.connect(database, **kwargs))
    monkeypatch.setattr(api_main, "_collapse_duplicate_providers", lambda: None)
    exited = threading.Event()
    codes: list[int] = []
    monkeypatch.setattr(api_main, "_exit_engine", lambda code: (codes.append(code), exited.set()))
    monkeypatch.setattr(api_main, "APP_DB_FAILURE_EXIT_DELAY", 0.2)
    monkeypatch.setattr(api_main, "_ensure_bootstrap_token_written", lambda: None)

    transport = httpx.ASGITransport(app=api_main.app)
    async with api_main.lifespan(api_main.app), httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert await _until(lambda: getattr(api_main.app.state, "app_database_error", None))
        health = (await client.get("/api/health")).json()
        assert health["status"] == "unhealthy", health
        assert health["error"] == "app database failed: InternalException", health
        assert str(tmp_path) not in str(health) and "WAL" not in str(health), health  # unauthenticated: no path, no message
        assert health["dependencies"]["app_database"].startswith("failed: ")
        assert exited.wait(10) and codes == [1]
    api_main.app.state.app_database_error = None


async def _until(check, seconds: float = 30.0):
    import asyncio

    for _ in range(int(seconds * 20)):
        if check():
            return True
        await asyncio.sleep(0.05)
    return False


def test_the_seed_does_not_swallow_a_database_open_error(monkeypatch):
    def boom():
        raise duckdb.IOException("cannot open")

    monkeypatch.setattr(app_module, "get_app_db", boom)
    with pytest.raises(duckdb.IOException):
        api_main._seed_builtin_providers()


@pytest.mark.asyncio
async def test_health_of_a_good_engine_has_no_app_database_failure():
    assert getattr(api_main.app.state, "app_database_error", None) is None
    transport = httpx.ASGITransport(app=api_main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        health = (await client.get("/api/health")).json()
    assert "app_database" not in health.get("dependencies", {}), health
