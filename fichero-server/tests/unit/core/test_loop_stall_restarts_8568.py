"""A stalled event loop ends the engine after a restart limit, so the app's supervisor starts a new one (#8568).

The 2026-12-24 stall held the loop for eight hours: the watcher dumped stacks once and logged, and nothing ended the process.
The watcher now calls the exit hook once the hold passes `restart_seconds`; the stall record is written before that, so the
next engine reports why it restarted (`activity.engine.restart-says-why`).
"""
from __future__ import annotations

import asyncio
import threading
import time

from fichero_server.core import loop_lag


def _block_loop_for(loop: asyncio.AbstractEventLoop, seconds: float) -> None:
    loop.call_soon_threadsafe(time.sleep, seconds)  # runs ON the loop thread and holds it


def test_a_loop_held_past_the_restart_limit_ends_the_engine_and_leaves_its_stall_record(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(loop_lag, "_stall_path", lambda: tmp_path / loop_lag.STALL_FILE)
    exited = threading.Event()
    codes: list[int] = []

    def fake_exit(code: int) -> None:
        codes.append(code)
        exited.set()

    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    stop = loop_lag.start(
        loop, ping_seconds=0.05, slow_seconds=0.1, dump_seconds=60.0, record_seconds=0.05,
        restart_seconds=0.5, dump_file=open("/dev/null", "w"), exit_engine=fake_exit,
    )
    try:
        _block_loop_for(loop, 3.0)
        assert exited.wait(2.5), "a loop held past the restart limit did not end the engine"
        assert codes == [loop_lag.RESTART_EXIT_CODE]
        assert (tmp_path / loop_lag.STALL_FILE).exists(), "the stall was not recorded before the engine ended"
    finally:
        stop.set()
        loop.call_soon_threadsafe(loop.stop)
        thread.join(timeout=5)
        loop.close()


def test_a_loop_that_answers_within_the_restart_limit_is_left_running(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(loop_lag, "_stall_path", lambda: tmp_path / loop_lag.STALL_FILE)
    codes: list[int] = []
    loop = asyncio.new_event_loop()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    stop = loop_lag.start(
        loop, ping_seconds=0.05, slow_seconds=0.1, dump_seconds=60.0, record_seconds=0.05,
        restart_seconds=2.0, dump_file=open("/dev/null", "w"), exit_engine=codes.append,
    )
    try:
        _block_loop_for(loop, 0.4)  # a slow answer, under the limit
        time.sleep(0.8)
        assert codes == [], "an engine that recovered in time was ended anyway"
    finally:
        stop.set()
        loop.call_soon_threadsafe(loop.stop)
        thread.join(timeout=5)
        loop.close()
