"""#6532 `engine.dev-local-starts-its-engine`: an engine that ends writes one "Engine exiting" line naming why."""
from __future__ import annotations

import asyncio
import logging
import os
import signal
from unittest.mock import MagicMock

import pytest

import fichero_server.__main__ as backend_main
from fichero_server.api import main
from fichero_server.core import engine_log


@pytest.fixture(autouse=True)
def _no_reason_yet(monkeypatch):
    monkeypatch.setattr(engine_log, "exit_reason", None)


def _teardown_lines(monkeypatch, caplog) -> list[str]:
    async def step(what, fn):
        pass

    monkeypatch.setattr(main, "_step", step)
    monkeypatch.setattr(main, "_arm_quit_deadline", lambda *a, **k: MagicMock())
    with caplog.at_level(logging.INFO, logger=main.logger.name):
        asyncio.run(main._teardown(None, parent_watcher=MagicMock(), periodic_snapshot_task=None, bonjour_started=None,
                                   tailnet_forward=None, mcp_tools_started=None, warm_started=None))
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("Engine exiting")]


def test_a_signal_that_stops_the_server_is_named_in_the_exit_line(monkeypatch, caplog):
    server = MagicMock()
    uvicorns_handler = server.handle_exit
    backend_main._say_why_on_exit(server)

    server.handle_exit(signal.SIGTERM, None)

    uvicorns_handler.assert_called_once_with(signal.SIGTERM, None)
    assert _teardown_lines(monkeypatch, caplog) == ["Engine exiting: SIGTERM"]


def test_a_vanished_parent_is_named_and_the_signal_it_sends_itself_is_not(monkeypatch, caplog):
    def fake_kill(pid, sig):
        if sig == 0:
            raise ProcessLookupError
        engine_log.note_exit_reason(signal.Signals(sig).name)  # what the server's handler does with the self-sent signal

    def fake_exit(code):
        raise SystemExit(code)

    async def instant_sleep(_seconds):
        return None

    with monkeypatch.context() as watching, pytest.raises(SystemExit):
        watching.setenv("FICHERO_PARENT_PID", "424242")
        watching.setattr(os, "kill", fake_kill)
        watching.setattr(os, "_exit", fake_exit)
        watching.setattr(asyncio, "sleep", instant_sleep)
        asyncio.run(main._watch_parent_process())

    assert _teardown_lines(monkeypatch, caplog) == ["Engine exiting: parent pid 424242 gone"]


def test_a_teardown_with_no_signal_seen_says_so(monkeypatch, caplog):
    assert _teardown_lines(monkeypatch, caplog) == ["Engine exiting: no signal seen"]


def test_a_server_that_raises_is_one_crash_line_and_the_error_still_rises(caplog):
    def run():
        raise RuntimeError("socket vanished")

    with caplog.at_level(logging.ERROR, logger=backend_main.logger.name), pytest.raises(RuntimeError):
        backend_main._serve(run)

    assert [r.getMessage() for r in caplog.records] == ["Engine exiting: crash: RuntimeError('socket vanished')"]
