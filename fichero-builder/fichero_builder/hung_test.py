"""local.reliable.hung-test-named-and-bounded: a Swift run the idle watcher killed names the test it was in."""
from __future__ import annotations

import re
import time
from pathlib import Path

from fichero_builder import journal

STARTED = re.compile(r"^(?:◇ Test (?!run )(.+?) started\.|Test Case '([^']+)' started\.)", re.M)
FINISHED = re.compile(r"^(?:\S+ Test (?!run )(.+?) (?:passed|failed|skipped) after|Test Case '([^']+)' (?:passed|failed|skipped))", re.M)


def named(row: dict) -> str:
    """The last test the run's log says started and never finished ("" when none, or no log)."""
    log = Path(row.get("log") or "/nonexistent")
    text = log.read_text(errors="replace") if log.is_file() else ""
    done = {a or b for a, b in FINISHED.findall(text)}
    return next((n for a, b in reversed(STARTED.findall(text)) if (n := a or b) not in done), "")


def red(t: dict, hung: str, host: str, t0: float, only) -> dict:
    """The row for a killed run that was in test `hung`: red and naming it. The code's fault, so no runner-fault row and no retry elsewhere."""
    secs = round(time.time() - t0, 1)
    journal.append("check", state="swift-tests", rung="swift-tests", ok=False, seconds=secs, tests=0, failures=1, runner=host, suites=len(only) if only else "whole", hung=hung)
    return {"ok": False, "skipped": False, "stdout_tail": f"RED: swift-tests: a test hung and the run was killed: {t['stuck']}\nfailing: {hung}", "stderr_tail": "",
            "results": t["results"], "failing": [hung], "failures": 1, "seconds": secs}


FLAGS = ("-test-timeouts-enabled", "-default-test-execution-time-allowance", "-maximum-test-execution-time-allowance")


def timeout_flags(argv) -> tuple:
    """The per-test timeout flags (each with its value) of a build tool's argv: a run from a kept .xctestrun takes the place of the rest."""
    return tuple(x for i, a in enumerate(argv) if a in FLAGS for x in argv[i:i + 2])


def over_budget(t: dict, host: str, t0: float, only, budget: float) -> dict:
    """The row for a test run the rung's own budget killed: red, `swift-tests over budget`, naming the test it was in. The test is a case
    name like any failing one, so the train judges it on the base too (a test that hangs there as well is a known red)."""
    hung = named(t["results"][0])
    secs = round(time.time() - t0, 1)
    journal.append("check", state="swift-tests", rung="swift-tests", ok=False, seconds=secs, tests=0, failures=1, runner=host, suites=len(only) if only else "whole", hung=hung, over_budget=True)
    return {"ok": False, "skipped": False, "stdout_tail": f"RED: swift-tests over budget: the run passed {budget:g} s and was killed\nthe test running at the time: {hung or '(none read)'}\nfailing: {hung}",
            "stderr_tail": "", "results": t["results"], "failing": [hung] if hung else [], "failures": 1, "seconds": secs}
