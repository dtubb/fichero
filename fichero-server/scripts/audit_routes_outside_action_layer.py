#!/usr/bin/env python3
"""The generated inventory of mutating route handlers outside the action layer (#4084).

Prints every `@<router>.post/put/patch/delete` function under the WHOLE
`api/routes/` tree with no `registry.invoke(` in its own body, each with what
`scripts/routes_action_layer_allowlist.json` says of it or `[unreviewed]`.

It reads the scan and the allowlist of `scripts/check_routes_use_action_layer.py`
(the guard holds only `kg/` and `entity/` to the rule), so the two cannot
disagree about what a bare handler is. It always exits 0 and gates nothing.

Run from the repository root:
    python fichero-server/scripts/audit_routes_outside_action_layer.py
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts"))
import check_routes_use_action_layer as check  # noqa: E402
from _scan_files import scan_rglob  # noqa: E402

AUDIT_ROOT = pathlib.Path("fichero-server/src/fichero_server/api/routes")


def audit() -> int:
    total_routes = 0
    findings: list[dict] = []
    for path in sorted(scan_rglob(AUDIT_ROOT, "*.py")):
        if "__pycache__" in path.parts:
            continue
        n, found = check.scan_file(path)
        total_routes += n
        findings.extend(found)
    reviewed = {(e.get("file"), e.get("function")): e for e in check._load_allowlist()}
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
    if len(argv) != 1:
        print("usage: python fichero-server/scripts/audit_routes_outside_action_layer.py", file=sys.stderr)
        return 2
    return audit()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
