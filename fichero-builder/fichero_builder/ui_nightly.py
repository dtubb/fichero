"""local.nightly.ui-runs (#9257): the nightly runs the UX gate (`scripts/ux_gate.sh`: the XCUITest plans and `ux_smoke.py`). A red gate's
output names each failed test; each is one issue found again by a `ui-red:<test>` key line in its body: a new red files it, a red the next
night comments on the open one (so it is never ignored)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from fichero_builder import check_tool, steps, triage

MILESTONE = "ui-testing-strategy"  # the fallback for a test no spec names
LABEL = "filed-by-claude"
ERROR = re.compile(r"error: -\[(?:\w+\.)?(\w+) (\w+)\] : (.*)")
RESULTS = re.compile(r"UX GATE RESULTS: (\S+)")
GATE_FAIL = re.compile(r"^UX GATE(?: RED)?: (.*)$", re.M)


def parse(out: str) -> tuple[list[dict], str]:
    """(the failed tests as {test, failure}, the gate's results dir) of a red gate's output; a red with no named test is one `ux-gate` row."""
    errors = {(m[1], m[2]): m[3].strip() for m in ERROR.finditer(out)}
    reds, seen = [], set()  # failing_cases names one failure twice (the XCTest line and the `Failing tests:` entry): one row per class.test
    for name in check_tool.failing_cases(out):  # ponytail: Swift Testing's `✘ Test … failed` lines are read by neither this nor failing_cases; a red of only those is one `ux-gate` row
        *_, cls, test = ["", *filter(None, re.split(r"[\s/.\[\]-]+", name.replace("()", "")))]
        row = f"{cls}.{test}" if cls else test
        if row not in seen:
            seen.add(row)
            reds.append({"test": row, "failure": errors.get((cls, test), "")})
    lines = [m.group(1) for m in GATE_FAIL.finditer(out)]
    if any("ux_smoke" in ln for ln in lines):
        reds.append({"test": "ux_smoke", "failure": next(ln for ln in lines if "ux_smoke" in ln)})
    if not reds:
        reds = [{"test": "ux-gate", "failure": "; ".join(lines) or out.strip()[-300:]}]
    m = RESULTS.search(out)
    return reds, m.group(1) if m else ""


def _key(test: str) -> str:
    return f"ui-red:{test}"


def milestone_of(test: str, root) -> str:
    """The milestone of the first spec (`triage.spec_files` order) that names the test's class and has a plain `> Milestone:` title; else MILESTONE."""
    cls = test.split(".")[0]
    for p in triage.spec_files(root):
        text = p.read_text()
        if re.search(rf"\b{re.escape(cls)}\b", text) and (m := triage.spec_milestone(text)):
            return m
    return MILESTONE


def file_reds(reds: list[dict], night: str, sha: str, results: str, gh, root=Path(__file__).resolve().parents[2]) -> list[int]:
    """One issue per red test (`steps.file_by_key`) in the milestone of the spec naming its class; an open one found by its key gets a comment for this night. Returns the issue numbers."""
    issues = json.loads(gh("issue", "list", "--label", LABEL, "--state", "open", "--json", "number,body,state", "--limit", "1000") or "[]")
    shots = f"{results}/screenshots" if results else "(no results dir reported)"
    nums = []
    for r in reds:
        what = f"night {night}, {sha[:9]}: {r['failure'] or 'failed'}\nscreenshots and xcresult on the UX machine: {shots}"
        n, new = steps.file_by_key(gh, milestone_of(r["test"], root), _key(r["test"]), f"UI test red: {r['test']}", f"The nightly UX gate found this test red. {what}", issues, LABEL)
        if not new:
            gh("issue", "comment", str(n), "--body", f"Red again. {what}")
        nums.append(n)
    return nums
