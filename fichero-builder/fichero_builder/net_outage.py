"""#8634: one alert per network outage, not one per step."""
from __future__ import annotations

import time

QUIET_S = 1800  # a network failure within this long of the last one is the same outage
_LAST = [0.0]


def first() -> bool:
    """True for the first network failure of an outage; False for each later one within QUIET_S of the last."""
    now, new = time.time(), time.time() - _LAST[0] > QUIET_S
    _LAST[0] = now
    return new


def requeue(alert, move, lane_id: str, step: dict, why: str, to: str = "queued") -> bool:
    """A step whose rebase met a network outage goes back to `to` (never a conflict, never blocked): "queued" for one that has not started,
    "done" for a finished one whose check chain met it, so the next tick checks it again; the first failure of an outage is one alert."""
    if first():
        alert(lane_id, step["step"], f"{why[:200]}; the steps wait queued and start again by themselves (one alert for this outage)", "", [])
    move(step, to, why)
    return True
