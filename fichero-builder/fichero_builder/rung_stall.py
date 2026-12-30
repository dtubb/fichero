"""#9096: a train rung that makes no progress and has no live child process for its limit is a stall. `supervise` runs the rung on a thread,
writes a `train rung-heartbeat` row while it shows life, and on a stall journals `rung-stalled`, cuts the thread's locks loose, and runs the
rung once more; a second stall alerts and holds the rung (ok None), so the train ends instead of waiting on silence. The limit is
`limit_s`: FACTOR x the rung's recent p90, never under FLOOR_S. `stall_minutes` is the hourly report's per-train figure."""
from __future__ import annotations

import ctypes
import os
import subprocess
import threading
import time
from typing import Callable

from fichero_builder import journal, rung_stats

FLOOR_S, FACTOR, POLL_S, HEARTBEAT_S = 10 * 60.0, 3.0, 5.0, 5 * 60.0


def limit_s(rows: list[dict], rung: str) -> float:
    """FACTOR x the rung's p90 wall time in the journal's rung rows, never under FLOOR_S (no durations: the floor)."""
    p90 = (rung_stats.stats(rows).get(rung) or {}).get("p90") or 0.0
    return max(FLOOR_S, FACTOR * p90)


def children() -> int:
    """Live descendant processes of this process (a rung running xcodebuild, git, ssh or a test has one)."""
    out = subprocess.run(["/bin/ps", "-Ao", "pid=,ppid="], capture_output=True, text=True, timeout=20).stdout
    kids: dict[int, list[int]] = {}
    for line in out.splitlines():
        a, _, b = line.partition(" ")
        if a.strip().isdigit() and b.strip().isdigit():
            kids.setdefault(int(b), []).append(int(a))
    todo, seen = [os.getpid()], set()
    while todo:
        for c in kids.get(todo.pop(), []):
            if c not in seen:
                seen.add(c)
                todo.append(c)
    return len(seen) - 1 if seen else 0  # ponytail: the `ps` itself is one; per-rung attribution (a process group a rung) is the upgrade


class Stalled(BaseException):
    """Raised in a rung's own thread by its monitor: no progress and no child process for the limit. BaseException: a rung's `except Exception` never eats it."""


def _once(fn: Callable, args: tuple, kw: dict, *, tid: str, rung: str, limit: float, poll_s: float, kids: Callable[[], int]) -> tuple[bool, object, float]:
    """(done, result, stall seconds). fn runs on THIS thread (its thread-local facts and name stay the caller's); a monitor thread raises
    `Stalled` here when there was no child process for `limit` s. The exception unwinds the rung's `with` blocks, so its locks are released.
    ponytail: it lands at the next Python bytecode; a thread blocked inside one C call stays blocked until it returns (upgrade: kill the process group)."""
    me, lock, done, stalled = threading.get_ident(), threading.Lock(), threading.Event(), []

    def watch():
        quiet = beat = time.monotonic()
        while not done.wait(poll_s):
            now = time.monotonic()
            if kids() > 0 or me in journal.ACQUIRING:  # a child process, or the rung waiting on a lock (a polling loop, no child), is life
                quiet = now
                if now - beat >= HEARTBEAT_S:
                    beat = now
                    journal.append("train", id=tid, state="rung-heartbeat", rung=rung)
            elif now - quiet >= limit:
                with lock:
                    if not done.is_set():
                        stalled.append(now - quiet)
                        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(me), ctypes.py_object(Stalled))
                return
    t = threading.Thread(target=watch, name=f"rung-watch-{tid}-{rung}", daemon=True)
    t.start()
    ok, res = False, None
    try:
        res = fn(*args, **kw)
        ok = True
    except Stalled:
        pass
    finally:
        while not done.is_set():  # a Stalled queued as the rung ended lands here or above; it is swallowed, never replaces the rung's own exception
            try:
                with lock:
                    done.set()
            except Stalled:
                pass
    return (True, res, 0.0) if ok else (False, None, stalled[0] if stalled else limit)


def supervise(fn: Callable, rung: str, *args, tid: str, limit: float | None = None, poll_s: float | None = None, kids: Callable[[], int] | None = None, **kw) -> tuple[bool | None, str]:
    """fn(rung, *args, **kw)'s result, run under the stall watchdog above (`limit` seconds without a child process ends it, once retried)."""
    poll_s, kids = POLL_S if poll_s is None else poll_s, kids or children
    limit = limit_s(journal.rows(), rung) if limit is None else limit
    journal.append("train", id=tid, state="rung-heartbeat", rung=rung)
    for retry in (True, False):
        done, res, stalled = _once(fn, (rung, *args), kw, tid=tid, rung=rung, limit=limit, poll_s=poll_s, kids=kids)
        if done:
            return res
        journal.append("train", id=tid, state="rung-stalled", rung=rung, stall_s=round(stalled, 1), retry=retry,
                       detail=f"the {rung} rung showed no progress and no child process for {stalled:.0f} s: ended, its locks released" + ("; run again once" if retry else ""))
    from fichero_builder import queue
    why = f"the {rung} rung of train {tid} stalled twice (no progress, no child process for {limit:.0f} s each)"
    queue.alert("-", f"train-{rung}", why, "journal: train rung-stalled", ["dismiss"])
    return None, why


def stall_minutes(rows: list[dict]) -> dict[str, float]:
    """{train id: minutes} summed over its `rung-stalled` rows."""
    out: dict[str, float] = {}
    for r in rows:
        if r.get("event") == "train" and r.get("state") == "rung-stalled":
            out[r.get("id", "?")] = out.get(r.get("id", "?"), 0.0) + float(r.get("stall_s") or 0) / 60
    return {k: round(v, 1) for k, v in out.items()}
