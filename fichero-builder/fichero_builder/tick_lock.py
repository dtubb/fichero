"""#9173: queue.lock is held for the read of the lane and the write of queue.json, never for a subprocess; a tick phase that runs
long writes one `tick-slow` row naming the phase and the children of this process, while they still run."""
from __future__ import annotations

import os
import subprocess
import threading
from collections.abc import Callable

from fichero_builder import journal

SLOW_S = 120.0  # a tick phase longer than this writes a `tick-slow` row naming the phase and the child pids
_TIMER: list = [None]


def clean_up_outside(lane_id: str, load: Callable[[], list], clean_up: Callable[[dict], None]) -> None:
    """Re-read the lane under the lock (a concurrent `builder done` resets land-<lane>), then run the git work of `clean_up` on that copy
    with the lock released. ponytail: a `builder done` landing between the read and a removal is caught only by clean_up's own
    checks (a tree holding an unlanded sha is kept); a re-check under a second short hold is the upgrade."""
    with journal.Lock("queue"):
        cur = next((x for x in load() if x["id"] == lane_id), None)
    if cur:
        clean_up(cur)


def children() -> list[int]:
    r = subprocess.run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True, timeout=5, check=False)
    return [int(x) for x in r.stdout.split()]


def watch(phase: str) -> None:
    """The tick part that starts now; "" ends the last one. A part still running after SLOW_S writes its row."""
    if _TIMER[0]:
        _TIMER[0].cancel()
    _TIMER[0] = None
    if phase:
        _TIMER[0] = threading.Timer(SLOW_S, lambda: journal.append("loop", state="tick-slow", phase=phase, child=children(), detail=f"the {phase} phase has run over {SLOW_S:.0f} s"))
        _TIMER[0].daemon = True
        _TIMER[0].start()
