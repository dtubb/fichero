"""#8592 (2026-12-24: a load of 82 on 10 cores kept a merge train from starting for 1 h 37 min while the daily builds ran by day):
the daily builds start only inside `[loop].daily_hours` (01:00-05:00 by default) and never while a merge train waits. The
pure checks are in test_daily_window.py; these run them through queue.daily_when_due."""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from fichero_builder import daily_window, journal, queue


def at(hour: int, minute: int = 0) -> float:
    """Epoch seconds of 2026-12-29 at `hour`:`minute` local time."""
    return time.mktime((2026, 12, 29, hour, minute, 0, 0, 0, -1))


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(daily_window, "HOURS", [(1, 5)])
    monkeypatch.setattr(queue, "BUILDS", [])
    return tmp_path


def test_the_default_window_is_read_from_loop_daily_hours_and_is_one_to_five(state):
    assert daily_window.HOURS[0] == (1, 5)
    assert "daily_hours" in queue.PER_TICK_KEYS, "re-read at every tick, like the other [loop] keys"


def test_the_daily_builds_do_not_start_by_day_and_leave_no_day_mark(state, monkeypatch):
    ran = []
    procs = SimpleNamespace(daily_builds=lambda: (ran.append(1), (0, "ios-sim: GREEN"))[1])
    monkeypatch.setattr(queue, "load", lambda: [])
    monkeypatch.setattr(queue, "_now", lambda: at(15, 57))
    queue.daily_when_due(procs, None)
    assert ran == [] and not (journal.STATE / queue.DAILY).exists(), "15:57 is the working day: nothing starts"
    monkeypatch.setattr(queue, "_now", lambda: at(2))
    queue.daily_when_due(procs, None)
    assert ran == [1] and (journal.STATE / queue.DAILY).exists(), "at 02:00, inside the window, they start"


def test_the_daily_builds_wait_while_a_merge_train_waits_for_a_step(state, monkeypatch):
    ran = []
    procs = SimpleNamespace(daily_builds=lambda: (ran.append(1), (0, "ios-sim: GREEN"))[1])
    monkeypatch.setattr(queue, "_now", lambda: at(2))
    monkeypatch.setattr(queue, "load", lambda: [{"id": "m1", "steps": [{"step": "1.1", "state": "train"}]}])
    queue.daily_when_due(procs, None)
    assert ran == [] and not (journal.STATE / queue.DAILY).exists(), "a train waits: no daily build, no day mark"
    monkeypatch.setattr(queue, "load", lambda: [{"id": "m1", "steps": [{"step": "1.1", "state": "train", "train_id": "t1"}]}])
    queue.daily_when_due(procs, None)
    assert ran == [1], "a running train carries the step: not waiting for one, so inside the window they start"


def test_a_step_held_by_a_paused_lane_does_not_hold_the_daily_builds(state, monkeypatch):
    ran = []
    procs = SimpleNamespace(daily_builds=lambda: (ran.append(1), (0, "ios-sim: GREEN"))[1])
    monkeypatch.setattr(queue, "_now", lambda: at(2))
    monkeypatch.setattr(queue, "load", lambda: [{"id": "m1", "paused": True, "steps": [{"step": "1.1", "state": "train"}]}])
    queue.daily_when_due(procs, None)
    assert ran == [1], "a paused lane with no clearance is no train waiting for a window"
