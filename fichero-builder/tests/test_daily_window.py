"""#8592: the clock check and the train-waiting check of the daily builds, in fichero_builder.daily_window (a new module, so
queue.py stays at its size baseline)."""
from __future__ import annotations

import time

import pytest

from fichero_builder import daily_window, queue


def at(hour: int, minute: int = 0) -> float:
    """Epoch seconds of 2026-12-29 at `hour`:`minute` local time."""
    return time.mktime((2026, 12, 29, hour, minute, 0, 0, 0, -1))


def test_inside_the_default_window_01_to_05_starts_and_outside_does_not():
    hours = daily_window.daily_hours_of([1, 5])
    assert daily_window.in_daily_window(at(1), hours) and daily_window.in_daily_window(at(4, 59), hours)
    assert not daily_window.in_daily_window(at(0, 59), hours)
    assert not daily_window.in_daily_window(at(5), hours), "to is exclusive"
    assert not daily_window.in_daily_window(at(15, 57), hours), "the working day, where #8592's build started"


def test_a_window_that_wraps_midnight_and_a_window_of_all_day():
    wrap = daily_window.daily_hours_of([22, 7])
    assert daily_window.in_daily_window(at(23), wrap) and daily_window.in_daily_window(at(0), wrap) and daily_window.in_daily_window(at(6), wrap)
    assert not daily_window.in_daily_window(at(7), wrap) and not daily_window.in_daily_window(at(12), wrap)
    allday = daily_window.daily_hours_of([3, 3])
    assert all(daily_window.in_daily_window(at(h), allday) for h in (0, 12, 23))


@pytest.mark.parametrize("bad", [[25, 5], [1, 25], [-1, 5], [1], [1, 2, 3], "01-05", None])
def test_a_bad_daily_hours_is_a_value_error_never_a_default(bad):
    with pytest.raises(ValueError, match=r"\[loop\]\.daily_hours"):
        daily_window.daily_hours_of(bad)


def test_a_waiting_train_step_holds_the_daily_builds_and_a_running_one_does_not():
    cannot = queue._cannot_move
    waiting = [{"id": "m1", "steps": [{"step": "1.1", "state": "train"}]}]
    assert daily_window.train_waiting(waiting, cannot) is True
    running = [{"id": "m1", "steps": [{"step": "1.1", "state": "train", "train_id": "t1"}]}]
    assert daily_window.train_waiting(running, cannot) is False, "a step a running train carries is not waiting for one"
    done = [{"id": "m1", "steps": [{"step": "1.1", "state": "done"}]}]
    assert daily_window.train_waiting(done, cannot) is False


def test_a_step_held_by_a_paused_lane_does_not_hold_the_daily_builds():
    cannot = queue._cannot_move
    paused = [{"id": "m1", "paused": True, "steps": [{"step": "1.1", "state": "train"}]}]
    assert daily_window.train_waiting(paused, cannot) is False
    live = [{"id": "m1", "paused": False, "steps": [{"step": "1.1", "state": "train"}]}]
    assert daily_window.train_waiting(live, cannot) is True
