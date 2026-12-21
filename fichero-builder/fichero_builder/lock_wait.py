"""local.train.build-reuses-derived: the heavy lock's wait on a runner, taken out of the build row's seconds.
The remote lock wrapper (`check_tool._LOCK_CODE`) prints `heavy-lock-waited N` after its command has ended,
so the lines are the last of the run's stderr; a test run behind the test-host lock and the heavy lock prints two, and both count."""
from __future__ import annotations

import re

from fichero_builder import journal

WAITED = re.compile(r"heavy-lock-waited ([0-9.]+)")
MIN_S = 1.0  # a wait under this is no wait: no row


def seen(r: dict, name: str, runner: str) -> dict:
    """`r` (a run_command result) with `lock_wait_s` set and `seconds` cut by it, plus one `heavy-lock-got` row, when its stderr tail shows a wait."""
    waited = sum(float(w) for w in WAITED.findall(r.get("stderr_tail") or ""))
    if waited >= MIN_S:
        r["lock_wait_s"] = round(waited, 1)
        r["seconds"] = round(max(0.0, (r.get("seconds") or 0) - waited), 1)
        journal.append("check", state="heavy-lock-got", rung=name, runner=runner, waited_s=r["lock_wait_s"])
    return r
