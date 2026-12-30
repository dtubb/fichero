"""#9173: nothing but the queue write holds queue.lock; a slow tick phase names its holder."""
from __future__ import annotations

import json
import threading
import time

from fichero_builder import journal, queue, tick_lock


def _lane():
    return {"id": "L", "cursor": 0, "paused": False, "worktree": "/w", "feed": "", "seq": 0, "kind": "worker", "steps": []}


def test_a_clean_up_that_waits_on_a_subprocess_leaves_queue_lock_free(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(queue, "load", lambda: [_lane()])
    started, release, got = threading.Event(), threading.Event(), {}

    def slow_clean_up(lane):  # stands for the git calls of queue.clean_up: it runs until the second thread has the lock
        started.set()
        release.wait(10)

    t = threading.Thread(target=tick_lock.clean_up_outside, args=("L", queue.load, slow_clean_up))
    t.start()
    assert started.wait(5)
    t0 = time.monotonic()
    with journal.Lock("queue"):
        got["s"] = time.monotonic() - t0
    release.set()
    t.join()
    assert got["s"] < 1, "the second thread took queue.lock while the clean-up subprocess slept"


def test_a_clean_up_of_a_lane_that_left_the_queue_runs_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    seen = []
    tick_lock.clean_up_outside("gone", lambda: [_lane()], seen.append)
    assert seen == []


def test_the_clean_up_of_a_tick_goes_through_the_lock_free_path():
    import inspect

    assert "tick_lock.clean_up_outside" in inspect.getsource(queue._tick)


def test_a_phase_over_the_limit_writes_one_tick_slow_row_naming_the_phase_and_the_children(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(tick_lock, "SLOW_S", 0.2)
    monkeypatch.setattr(tick_lock, "children", lambda: [4242])
    monkeypatch.setattr(queue, "PHASES", {})
    queue._mark("lanes")
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and not (journal.path().exists() and "tick-slow" in journal.path().read_text()):
        time.sleep(0.05)  # poll: ok
    queue._mark("")
    rows = [json.loads(x) for x in journal.path().read_text().splitlines()]
    slow = [r for r in rows if r.get("state") == "tick-slow"]
    assert len(slow) == 1 and slow[0]["phase"] == "lanes" and slow[0]["child"] == [4242]


def test_a_phase_that_ends_in_time_writes_no_row(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(tick_lock, "SLOW_S", 0.5)
    queue._mark("lanes")
    assert tick_lock._TIMER[0] is not None
    queue._mark("")
    assert tick_lock._TIMER[0] is None, "ending the part cancels its timer, so no row can follow"
    assert not journal.path().exists() or "tick-slow" not in journal.path().read_text()
