"""#8592 (ruled 2026-12-29): the clock check and the train-waiting check of the daily builds. A new module, so queue.py stays at its
size baseline; it imports nothing from queue (the caller passes the lanes and the "cannot move" rule)."""
from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from fichero_builder import journal

HOURS: list = [(1, 5)]  # [loop].daily_hours: the daily builds' window (#8592), set by queue.apply_loop_cfg


def daily_hours_of(v: object) -> tuple[int, int]:
    """`[loop].daily_hours` as (from, to): two ints, from 0-23, to 0-24, in local hours. A bad value is a ValueError, never a default."""
    if not (isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in v)):
        raise ValueError(f"[loop].daily_hours is [from, to] in local hours, e.g. [1, 5]: got {v!r}")
    a, b = v
    if not (0 <= a <= 23 and 0 <= b <= 24):
        raise ValueError(f"[loop].daily_hours is [from, to] in local hours: from 0-23, to 0-24, got {v!r}")
    return a, b


def in_hours(t: int, a: int, b: int) -> bool:
    """Whether `t` (an hour, or minutes of the day) is in [a, b): a > b wraps midnight; a == b is all day."""
    return True if a == b else a <= t < b if a < b else t >= a or t < b


def retry_file(marker: Path) -> Path:
    return marker.with_name("daily-builds.retry")


def retry_now(marker: Path) -> None:
    """A retry on the daily-builds alert (#6502): the day's marker is gone and a one-shot file lets the next tick run the builds outside the window and past a waiting train."""
    marker.unlink(missing_ok=True)
    retry_file(marker).touch()


def started(marker: Path, now: float) -> None:
    """The daily builds start (only them: the other daily jobs keep their own markers): the day's marker is written and the one-shot retry file is spent."""
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(f"{now}\n")
    retry_file(marker).unlink(missing_ok=True)


def in_daily_window(now: float, hours: tuple, marker: Path) -> bool:
    """Whether the local hour of `now` is inside `hours` = (from, to) (see in_hours), or a retry is pending."""
    return retry_file(marker).exists() or in_hours(time.localtime(now).tm_hour, *hours)


def train_waiting(lanes: list, cannot_move: Callable[[dict, dict], str], marker: Path) -> bool:
    """A pending retry never waits for a train. Otherwise a step waits for a merge train: in the `train` state, no train carries it yet, and `cannot_move(lane, step)` is false (a paused lane's step is not waiting)."""
    return not retry_file(marker).exists() and any(st["state"] == "train" and not st.get("train_id") and not cannot_move(x, st) for x in lanes for st in x["steps"])


DAILY_JOBS = 4  # #8592 daily-yields-capped: the daily builds' xcodebuild -jobs ceiling (every core of a runner is a train's too)


def capped(argv) -> list:
    """A daily build's command (#8592): `-jobs` at most DAILY_JOBS (a count that is not a number becomes DAILY_JOBS)."""
    out = list(argv)
    if "-jobs" in out[:-1]:
        i = out.index("-jobs") + 1
        out[i] = str(DAILY_JOBS) if not out[i].isdigit() or int(out[i]) > DAILY_JOBS else out[i]
    return out


def is_daily(name: str, cfg) -> bool:
    return name in cfg.daily_builds or name == "ios"


def for_name(name: str, cfg, argv: list) -> list:
    """The command `_remote_build` starts from for `name`: a daily build's has its `-jobs` capped (#8592); the others are not."""
    return capped(argv) if is_daily(name, cfg) else argv


def under_policy(name: str, cfg, argv: list) -> list:
    """The final command: a daily build runs under `taskpolicy -b` (background priority: a train's build keeps the cores). Added last, so the
    code that looks for the build tool as the first word (derived data, result bundle) has already run."""
    return ["taskpolicy", "-b", *argv] if is_daily(name, cfg) else argv


def host_row(rows: dict, host: str) -> dict | None:
    """The latest runner row of `host` (a runner's key is `host:dir`), or None when no row names it."""
    return next((r for k, r in rows.items() if k.partition(":")[0] == host), None)


def yield_why(train_waiting: bool, row: dict | None, max_load: float) -> str:
    """Why a daily build waits before it starts ("" when it may start): a train waits for the build lock, or the host's load per core is over
    `max_load` (no row: nothing is known to be over load)."""
    if train_waiting:
        return "a train waits for the build lock"
    if row and row["load"] / max(1, row["cores"]) > max_load:
        return f"load {row['load']:g} on {row['cores']} cores is over {max_load:g} a core"
    return ""


def deferred(name: str, train_waiting: bool, row: dict | None, max_load: float) -> bool:
    """Whether the daily build `name` is deferred before it starts (see yield_why); a deferral is a `daily-builds` row saying why."""
    if not (why := yield_why(train_waiting, row, max_load)):
        return False
    journal.append("daily-builds", state="deferred", build=name, detail=f"{name} waits: {why}")
    return True
