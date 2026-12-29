"""#8592 (ruled 2026-12-29): the clock check and the train-waiting check of the daily builds. A new module, so queue.py stays at its
size baseline; it imports nothing from queue (the caller passes the lanes and the "cannot move" rule)."""
from __future__ import annotations

import time

HOURS: list = [(1, 5)]  # [loop].daily_hours: the daily builds' window (#8592), set by queue.apply_loop_cfg


def daily_hours_of(v) -> tuple:
    """`[loop].daily_hours` as (from, to): from 0-23, to 0-24, in local hours. A bad value is a ValueError, never a default."""
    try:
        a, b = (int(x) for x in v)
    except (TypeError, ValueError):
        raise ValueError(f"[loop].daily_hours is [from, to] in local hours, e.g. [1, 5]: got {v!r}") from None
    if not (0 <= a <= 23 and 0 <= b <= 24):
        raise ValueError(f"[loop].daily_hours is [from, to] in local hours: from 0-23, to 0-24, got {v!r}")
    return a, b


def in_daily_window(now: float, hours: tuple) -> bool:
    """Whether the local hour of `now` is inside `hours` = (from, to): from is in, to is out; from > to wraps midnight; from == to is all day."""
    a, b = hours
    h = time.localtime(now).tm_hour
    if a == b:
        return True
    return a <= h < b if a < b else h >= a or h < b


def train_waiting(lanes: list, cannot_move) -> bool:
    """A step waits for a merge train: in the `train` state, no train carries it yet, and `cannot_move(lane, step)` is false (a paused lane's step is not waiting)."""
    return any(st["state"] == "train" and not st.get("train_id") and not cannot_move(x, st) for x in lanes for st in x["steps"])
