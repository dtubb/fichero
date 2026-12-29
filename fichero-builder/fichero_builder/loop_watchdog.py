"""#9172: a supervisor outside the loop process. A launchd job runs `python loop_watchdog.py` every minute; it reads the journal's last
`loop tick` row and imports nothing of the queue (standard library only), so a loop that stopped ticking cannot stop it.

No tick for STALE_S (10 min), or none at all (a reboot, a power return): it dumps the loop's stacks, ends the loop's process group,
removes the state dir's `*.lock` files whose recorded holder pid is dead, starts the loop, writes one `loop restarted-by-watchdog` row
and sends one push. MAX_RESTARTS restarts inside an hour: it restarts nothing more and pages once (`loop watchdog-gave-up`).
The real actions are the defaults of `Actions`; the tests pass fakes for the process table, the kills, the start and the push."""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

STALE_S = 600.0
WINDOW_S = 3600.0
MAX_RESTARTS = 3
TAIL_BYTES = 8 << 20
LOOP_CMD = "fichero_builder loop"


def _ts(s: str) -> float:
    return time.mktime(time.strptime(s, "%Y-%m-%dT%H:%M:%S"))


def read_tail(journal: Path) -> list[dict]:
    """The rows of the journal's last TAIL_BYTES (a whole journal is never read); a half line at the cut is dropped."""
    try:
        with journal.open("rb") as f:
            size = f.seek(0, os.SEEK_END)
            f.seek(max(0, size - TAIL_BYTES))
            data = f.read()
    except OSError:
        return []
    rows = []
    for line in data.splitlines()[1 if size > TAIL_BYTES else 0:]:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def process_table() -> list[tuple[int, int, str]]:
    out = subprocess.run(["ps", "-axo", "pid=,pgid=,command="], capture_output=True, text=True).stdout
    return [(int(p[0]), int(p[1]), p[2]) for ln in out.splitlines() if len(p := ln.split(None, 2)) == 3 and p[0].isdigit() and p[1].isdigit()]


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


@dataclass
class Actions:
    root: str
    state: Path
    procs: Callable[[], list] = process_table
    alive: Callable[[int], bool] = _pid_alive
    killpg: Callable[[int], None] = lambda pgid: os.killpg(pgid, signal.SIGKILL)
    dump: Callable[[int, Path], None] = field(default=None)  # type: ignore[assignment]
    start: Callable[[], int] = field(default=None)  # type: ignore[assignment]
    push: Callable[[str], None] = field(default=None)  # type: ignore[assignment]

    def __post_init__(self):
        self.dump = self.dump or self._dump
        self.start = self.start or self._start
        self.push = self.push or self._push

    def _dump(self, pid: int, to: Path) -> None:  # best effort: a process that is gone has no stacks
        subprocess.run(["/usr/bin/sample", str(pid), "3", "-file", str(to)], capture_output=True, timeout=60)

    def _start(self) -> int:
        pkg = Path(__file__).resolve().parents[1]
        log = open(self.state / "loop.out", "a")
        p = subprocess.Popen([sys.executable, "-m", "fichero_builder", "loop", "--root", self.root, "--state", str(self.state)], cwd=str(pkg),
                             env={**os.environ, "PYTHONPATH": str(pkg)}, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
        return p.pid

    def _push(self, msg: str) -> None:
        to = os.environ.get("FICHERO_NIGHTLY_TEXT_TO")
        if not to:
            raise RuntimeError("FICHERO_NIGHTLY_TEXT_TO names nobody to text")
        q = lambda s: '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'  # noqa: E731
        subprocess.run(["osascript", "-e", f'tell application "Messages" to send {q(msg)} to participant {q(to)} of (1st account whose service type = iMessage)'],
                       check=True, capture_output=True, text=True)


def _append(journal: Path, now: float, **fields) -> None:
    with journal.open("a") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now)), "event": "loop", **fields}, sort_keys=True) + "\n")


def clear_dead_locks(state: Path, alive: Callable[[int], bool]) -> list[str]:
    """Remove the `*.lock` files whose recorded holder (`<pid> <what>`, written by journal.Lock) is a dead pid; the journal's own lock and a
    file that names no pid stay."""
    gone = []
    for p in sorted(state.glob("*.lock")):
        if p.name == "journal.lock":
            continue
        try:
            first = p.read_text().split(None, 1)[0]
        except (OSError, IndexError):
            continue
        if first.isdigit() and not alive(int(first)):
            p.unlink(missing_ok=True)
            gone.append(p.name)
    return gone


def check(act: Actions, now: float | None = None) -> str:
    """One look: "ok", "restarted", "gave-up" (it paged just now) or "gave-up-quiet" (already paged inside the window)."""
    now = time.time() if now is None else now
    journal = act.state / "journal.jsonl"
    rows = read_tail(journal)
    ticks = [r["ts"] for r in rows if r.get("event") == "loop" and r.get("state") == "tick"]
    age = now - _ts(ticks[-1]) if ticks else None
    if age is not None and age < STALE_S:
        return "ok"
    why = f"no loop tick for {int(age)} s" if age is not None else "no loop tick in the journal"
    recent = [_ts(r["ts"]) for r in rows if r.get("event") == "loop" and r.get("state") == "restarted-by-watchdog" and now - _ts(r["ts"]) < WINDOW_S]
    if len(recent) >= MAX_RESTARTS:
        if any(r.get("event") == "loop" and r.get("state") == "watchdog-gave-up" and _ts(r["ts"]) >= min(recent) for r in rows):
            return "gave-up-quiet"
        msg = f"builder loop: {why}; {len(recent)} watchdog restarts in the last hour, not restarting again"
        _append(journal, now, state="watchdog-gave-up", detail=msg)
        act.push(msg)
        return "gave-up"
    me = os.getpid()
    loops = [(pid, pgid) for pid, pgid, cmd in act.procs() if LOOP_CMD in cmd and pid != me]
    for pid, _ in loops:
        act.dump(pid, act.state / f"loop-stacks-{int(now)}-{pid}.txt")
    for pgid in sorted({g for _, g in loops}):
        try:
            act.killpg(pgid)
        except ProcessLookupError:
            pass
    cleared = clear_dead_locks(act.state, act.alive)
    pid = act.start()
    _append(journal, now, state="restarted-by-watchdog", detail=why, pid=pid, was=[p for p, _ in loops], locks_cleared=cleared)
    act.push(f"builder loop restarted by the watchdog: {why}")
    return "restarted"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", required=True, help="the checkout the loop runs from")
    ap.add_argument("--state", required=True, help="the builder's state directory (journal.jsonl)")
    a = ap.parse_args(argv)
    act = Actions(root=a.root, state=Path(a.state))
    try:
        print(check(act))
    except Exception as e:  # noqa: BLE001 - the supervisor's own failure is a line in its log, launchd runs it again in a minute
        print(f"loop_watchdog failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
