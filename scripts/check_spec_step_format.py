#!/usr/bin/env python3
"""The plan-step format (#8649, `plan.waves.step-format`): every `#### Step N.M — <title>` in a spec that a change touches carries a
`Files:` line and a `Done when:` line (`After:` is optional), as `docs/contributor_manual/specs/_TEMPLATE.md` shows.

A ratchet: only a step added or edited since the base ref is judged, in a spec the diff touches; a spec not touched is never failed, and
`_`-prefixed scaffolds are skipped. The base is argv[2], else $FICHERO_SPEC_BASE, else `git merge-base HEAD origin/integration` like
the other spec ratchets; a base that cannot be read, named or found, FAILS (#4382: never a clean read of nothing).

Run: python scripts/check_spec_step_format.py [ROOT [BASE]]
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

SPECS = "docs/contributor_manual/specs"
STEP = re.compile(r"^#### Step \d+\.\d+ — \S")
HEADING = re.compile(r"^#{1,4} ")
LINE = {"Files": re.compile(r"^(?:- )?Files:\s*\S"), "Done when": re.compile(r"^(?:- )?Done when:\s*\S")}


def steps(text: str) -> list[tuple[int, str, str]]:
    """[(line number, heading, block text)] of every step; a block runs to the next heading of level 4 or above."""
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        if STEP.match(lines[i]):
            j = i + 1
            while j < len(lines) and not HEADING.match(lines[j]):
                j += 1
            out.append((i + 1, lines[i], "\n".join(lines[i:j]).rstrip()))
            i = j
        else:
            i += 1
    return out


def missing(block: str) -> list[str]:
    body = block.split("\n")[1:]
    return [name for name, rx in LINE.items() if not any(rx.match(ln.strip()) for ln in body)]


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def problems(root: Path, base: str) -> list[str]:
    root = Path(root)
    if _git(root, "rev-parse", "--verify", "-q", f"{base}^{{commit}}").returncode:
        return [f"base ref {base} cannot be read: the step format is a ratchet against it"]
    diff = _git(root, "diff", "--name-only", "--no-renames", f"{base}...HEAD", "--", SPECS)
    if diff.returncode:
        return [f"git diff {base}...HEAD failed: {diff.stderr.strip()}"]
    out = []
    for rel in diff.stdout.split():
        if not rel.endswith(".md") or Path(rel).name.startswith("_") or not (root / rel).is_file():
            continue
        old = {b for _n, _h, b in steps(_git(root, "show", f"{base}:{rel}").stdout)}
        for n, head, block in steps((root / rel).read_text(encoding="utf-8")):
            if block in old:
                continue
            if lost := missing(block):
                out.append(f"{rel}:{n}: `{head[5:]}` has no " + " or ".join(f"`{x}:`" for x in lost) + " line")
    return out


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    base = (sys.argv[2] if len(sys.argv) > 2 else "") or os.environ.get("FICHERO_SPEC_BASE") or _git(root, "merge-base", "HEAD", "origin/integration").stdout.strip()
    if not base:
        print("FAIL: no base: origin/integration cannot be read here, so the step format has nothing to ratchet against (#4382)")
        print("check_spec_step_format: 1 step(s) off the format")
        return 1
    found = problems(root, base)
    for p in found:
        print(f"FAIL: {p}")
    print(f"check_spec_step_format: {len(found)} step(s) off the format" if found else "check_spec_step_format: OK")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
