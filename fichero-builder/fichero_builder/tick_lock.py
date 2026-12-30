"""#9173: queue.lock is held for the read of the lane, the write of queue.json and the one `git worktree remove` that must agree with them, never for the slow reads; a tick phase that runs
long writes one `phase-slow` row naming the phase and the children of this process, while they still run."""
from __future__ import annotations

import os
import subprocess
import threading
from collections.abc import Callable

from fichero_builder import journal

SLOW_S = 120.0  # a tick phase longer than this writes a `phase-slow` row naming the phase and the child pids, while it runs (the loop's `tick-slow` row is the whole tick over 600 s, with the stacks of every thread)
_TIMER: list = [None]


def clean_up_outside(lane_id: str, load: Callable[[], list], clean_up: Callable[[dict], None]) -> None:
    """Re-read the lane under the lock, then run the slow reads of `clean_up` (status, rev-parse, merge-base, cherry) on that copy with the
    lock released. The removal itself is `remove`, under the lock again."""
    with journal.Lock("queue"):
        cur = next((x for x in load() if x["id"] == lane_id), None)
    if cur:
        clean_up(cur)


def remove(lane_id: str, load: Callable[[], list], cg: Callable, repo: str, tree: str, head: str) -> subprocess.CompletedProcess:
    """`git worktree remove tree` under queue.lock, after a re-read: a concurrent `builder done` resets land-<lane> to a clean tree and
    queues a step on it, so the tree is kept when a step that has not landed names it or its HEAD is no longer the one the clean-up checked."""
    with journal.Lock("queue"):
        cur = next((x for x in load() if x["id"] == lane_id), None)
        if any(s.get("land_tree") == tree and s["state"] != "landed" for s in (cur or {}).get("steps", ())) or cg(tree, "rev-parse", "HEAD").stdout.strip() != head:
            return subprocess.CompletedProcess([], 1, "", "a step now uses it or its HEAD moved since it was checked")
        return cg(repo, "worktree", "remove", tree)


def children() -> list[int]:
    """The pids of this process's children; [] when pgrep does not answer in 5 s."""
    try:
        r = subprocess.run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True, timeout=5, check=False)
    except subprocess.TimeoutExpired:
        return []
    return [int(x) for x in r.stdout.split()]


def watch(phase: str) -> None:
    """The tick part that starts now; "" ends the last one. A part still running after SLOW_S writes its row."""
    if _TIMER[0]:
        _TIMER[0].cancel()
    _TIMER[0] = None
    if phase:
        _TIMER[0] = threading.Timer(SLOW_S, lambda: journal.append("loop", state="phase-slow", phase=phase, child=children(), detail=f"the {phase} phase has run over {SLOW_S:.0f} s"))
        _TIMER[0].daemon = True
        _TIMER[0].start()
