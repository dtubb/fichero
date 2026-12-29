"""#8592 (2026-12-24: a load of 82 on 10 cores kept a merge train from starting for 1 h 37 min while the daily builds ran by day):
the daily builds start only inside `[loop].daily_hours` (01:00-05:00 by default) and never while a merge train waits."""
from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from fichero_builder import journal, queue


def at(hour: int, minute: int = 0) -> float:
    """Epoch seconds of 2026-12-29 at `hour`:`minute` local time."""
    return time.mktime((2026, 12, 29, hour, minute, 0, 0, 0, -1))


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "DAILY_HOURS", [(1, 5)])
    monkeypatch.setattr(queue, "BUILDS", [])
    return tmp_path


def test_the_default_window_is_one_to_five_in_the_morning_from_inclusive_to_exclusive(state):
    assert queue.DAILY_HOURS[0] == (1, 5)
    assert queue.in_daily_window(at(1)) and queue.in_daily_window(at(4, 59))
    assert not queue.in_daily_window(at(0, 59)) and not queue.in_daily_window(at(5)) and not queue.in_daily_window(at(15, 57))


def test_a_window_that_wraps_midnight_and_a_window_of_all_day(state, monkeypatch):
    monkeypatch.setattr(queue, "DAILY_HOURS", [(22, 7)])
    assert queue.in_daily_window(at(23)) and queue.in_daily_window(at(0)) and queue.in_daily_window(at(6))
    assert not queue.in_daily_window(at(7)) and not queue.in_daily_window(at(12))
    monkeypatch.setattr(queue, "DAILY_HOURS", [(3, 3)])
    assert all(queue.in_daily_window(at(h)) for h in (0, 12, 23))


def test_loop_daily_hours_is_read_as_a_pair_and_a_bad_value_is_refused(state):
    assert queue.daily_hours_of([2, 6]) == (2, 6) and queue.daily_hours_of((0, 24)) == (0, 24)
    for bad in ([25, 5], [1, 25], [-1, 5], [1], [1, 2, 3], "01-05", None):
        with pytest.raises(ValueError, match=r"\[loop\]\.daily_hours"):
            queue.daily_hours_of(bad)
    assert "daily_hours" in queue.PER_TICK_KEYS, "re-read at every tick, like the other [loop] keys"


def test_the_daily_builds_do_not_start_by_day_and_leave_no_day_mark(state, monkeypatch):
    ran = []
    procs = SimpleNamespace(daily_builds=lambda: (ran.append(1), (0, "ios-sim: GREEN"))[1])
    monkeypatch.setattr(queue, "_now", lambda: at(15, 57))
    queue.daily_when_due(procs, None)
    assert ran == [] and not (journal.STATE / queue.DAILY).exists(), "15:57 is the working day: nothing starts"
    monkeypatch.setattr(queue, "_now", lambda: at(2))
    queue.daily_when_due(procs, None)
    assert ran == [1] and (journal.STATE / queue.DAILY).exists(), "at 02:00, inside the window, they start"


def test_the_daily_builds_wait_while_a_merge_train_waits_for_a_step(state, monkeypatch):
    ran = []
    procs = SimpleNamespace(daily_builds=lambda: (ran.append(1), (0, "ios-sim: GREEN"))[1])
    waiting = [{"id": "m1", "steps": [{"step": "1.1", "state": "train"}]}]
    monkeypatch.setattr(queue, "load", lambda: waiting)
    monkeypatch.setattr(queue, "_now", lambda: at(2))
    queue.daily_when_due(procs, None)
    assert ran == [] and not (journal.STATE / queue.DAILY).exists(), "a train waits: no daily build, no day mark"
    monkeypatch.setattr(queue, "load", lambda: [{"id": "m1", "steps": [{"step": "1.1", "state": "train", "train_id": "t1"}]}])
    assert queue.train_waiting() is False, "a step a running train carries is not waiting for one"
    queue.daily_when_due(procs, None)
    assert ran == [1], "no train waits, inside the window: the daily builds start"


def test_a_step_held_by_a_paused_lane_does_not_hold_the_daily_builds(state, monkeypatch):
    monkeypatch.setattr(queue, "load", lambda: [{"id": "m1", "paused": True, "steps": [{"step": "1.1", "state": "train"}]}])
    assert queue.train_waiting() is False, "a paused lane with no clearance is no train waiting for a window"
    monkeypatch.setattr(queue, "load", lambda: [{"id": "m1", "paused": False, "steps": [{"step": "1.1", "state": "train"}]}])
    assert queue.train_waiting() is True
