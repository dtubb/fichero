#!/usr/bin/env python3
"""The generated inventory of mutating route handlers outside the action layer (#4084).

Prints every `@<router>.post/put/patch/delete` function under the WHOLE
`api/routes/` tree with no `registry.invoke(` in its own body, each with what
`scripts/routes_action_layer_allowlist.json` says of it or `[unreviewed]`.

It reads the scan and the allowlist of `scripts/check_routes_use_action_layer.py`
(the guard holds only `kg/` and `entity/` to the rule), so the two cannot
disagree about what a bare handler is. Without a flag it lists and exits 0.

`--check` is the ratchet (#4084): the unreviewed handlers may only fall.
`fichero-server/scripts/routes_outside_action_layer_baseline.json` lists the `{file, function}` of
every unreviewed handler there is today. A bare handler that is in neither the
allowlist nor the baseline fails, and so does a baseline entry whose handler now calls
`registry.invoke(`, is classed or no longer exists: delete it, never add one. Hand-edit only.

A handler outside `kg/` and `entity/` is classed in
`fichero-server/scripts/routes_outside_action_layer_classes.json`: `{file, function, class, reason}`
with a class of `CLASSES` and the reason it writes outside an action. An entry with another
class, no reason, or a handler that is no longer bare fails.

Run from the repository root:
    python fichero-server/scripts/audit_routes_outside_action_layer.py [--check]
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts"))
import check_routes_use_action_layer as check  # noqa: E402
from _scan_files import scan_rglob  # noqa: E402

AUDIT_ROOT = pathlib.Path("fichero-server/src/fichero_server/api/routes")
BASELINE_PATH = pathlib.Path("fichero-server/scripts/routes_outside_action_layer_baseline.json")
CLASSES_PATH = pathlib.Path("fichero-server/scripts/routes_outside_action_layer_classes.json")
#: What a handler that writes outside an action may be (the spec's list, less "action").
CLASSES = ("read-only", "setting", "job", "owner-question")


def _scan() -> tuple[int, list[dict]]:
    total_routes = 0
    findings: list[dict] = []
    for path in sorted(scan_rglob(AUDIT_ROOT, "*.py")):
        if "__pycache__" in path.parts:
            continue
        n, found = check.scan_file(path)
        total_routes += n
        findings.extend(found)
    return total_routes, findings


def _classes() -> dict[tuple[str, str], dict]:
    return {(e["file"], e["function"]): e for e in json.loads(CLASSES_PATH.read_text(encoding="utf-8"))}


def ratchet() -> int:
    """1 when an unreviewed handler is outside the baseline, or a baseline entry or a class is stale or not valid."""
    _, findings = _scan()
    found = {(f["file"], f["function"]) for f in findings}
    classes = _classes()
    bare = found - {(e.get("file"), e.get("function")) for e in check._load_allowlist()} - set(classes)
    baseline = {(e["file"], e["function"]) for e in json.loads(BASELINE_PATH.read_text(encoding="utf-8"))}
    problems = [
        f"{file} {function}: a bare handler that is not in the baseline: call `registry.invoke(` in its body or class it in the allowlist"
        for file, function in sorted(bare - baseline)
    ] + [
        f"{file} {function}: in the baseline but no longer an unreviewed bare handler: remove it from the baseline"
        for file, function in sorted(baseline - bare)
    ] + [
        f"{file} {function}: classed but no longer a bare handler: remove its class from {CLASSES_PATH.name}"
        for file, function in sorted(set(classes) - found)
    ] + [
        f"{file} {function}: its class must be one of {', '.join(CLASSES)} and carry a reason"
        for (file, function), e in sorted(classes.items())
        if e.get("class") not in CLASSES or not str(e.get("reason", "")).strip()
    ]
    for line in problems:
        print(line)
    print(f"{'FAIL' if problems else 'OK'} audit_routes_outside_action_layer: {len(bare)} unreviewed, "
          f"{len(baseline)} in the baseline, {len(problems)} problem(s).")
    return 1 if problems else 0


def audit() -> int:
    total_routes, findings = _scan()
    reviewed = {(e.get("file"), e.get("function")): e for e in check._load_allowlist()} | _classes()
    unreviewed = 0
    for f in findings:
        entry = reviewed.get((f["file"], f["function"]))
        unreviewed += entry is None
        note = f"[{entry.get('class')}: {entry.get('reason')}]" if entry else "[unreviewed]"
        print(f"{f['file']}:{f['line']} {f['function']} {note}")
    print(
        f"{len(findings)} of {total_routes} mutating handler(s) under {AUDIT_ROOT} "
        f"call no `registry.invoke(` in their own body; {unreviewed} unreviewed."
    )
    return 0


def main(argv: list[str]) -> int:
    if argv[1:] == ["--check"]:
        return ratchet()
    if len(argv) != 1:
        print("usage: python fichero-server/scripts/audit_routes_outside_action_layer.py [--check]", file=sys.stderr)
        return 2
    return audit()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
