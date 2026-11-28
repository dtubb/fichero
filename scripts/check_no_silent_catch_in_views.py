#!/usr/bin/env python3
"""A `catch` block in a view that holds no statement fails (#7109, `affordances.failure.no-silent-catch`).

A failed or refused action shows an alert (spec `ui/affordances-and-commands.md`). A `catch` with nothing in it, or
with a comment only, shows nothing, so the person's click has no answer. Walks fichero/fichero/Views with scan_rglob;
a missing folder raises and a folder with no Swift file FAILS.

KNOWN is the count per file on 2026-11-28 and only shrinks: a file over its count fails, and a file under it fails
until its entry is lowered or removed.

ponytail: this is the first rung of the failure-alert guard. It does not see a `catch` that only logs, a `try?` on
an action call, or a message written to a caption; the spec's `affordances.guard.failure-reaches-an-alert` owns those.

Usage: scripts/check_no_silent_catch_in_views.py [--root DIR]
Exit codes: 0 clean, 1 a new silent catch or a stale KNOWN entry, 2 nothing to scan."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
APP = Path("fichero") / "fichero"
CATCH = re.compile(r"\bcatch\s*\{")
BLANK = re.compile(r"(?:[ \t\r\n]+|//[^\n]*)*")  # whitespace and line comments; each step eats a character, so it is linear


def silent_lines(text: str) -> list[int]:
    """The line of each `catch {` whose block holds only whitespace and line comments."""
    out = []
    for m in CATCH.finditer(text):
        end = BLANK.match(text, m.end()).end()
        if text[end:end + 1] == "}":
            out.append(text.count("\n", 0, m.start()) + 1)
    return out
KNOWN = {
    "Views/Components/NodeClassPicker.swift": 1,
    "Views/Inspector/Knowledge/EntityDigestView.swift": 1,
    "Views/Library/LibraryOutlineModel.swift": 1,
    "Views/Library/Notes/NoteListView.swift": 1,
    "Views/Library/ViewModes/Graph/Ontology/Entity/EntityDetailView+Claims.swift": 1,
    "Views/Workflow/Canvas/WorkflowDiagramPreview.swift": 1,
}


def problems(root: Path) -> list[str] | None:
    app = root / APP
    files = sorted(scan_rglob(app / "Views", "*.swift"))
    if not files:
        return None
    out = []
    seen = dict.fromkeys(KNOWN, 0)
    for path in files:
        name = path.relative_to(app).as_posix()
        text = path.read_text(errors="replace")
        lines = silent_lines(text)
        seen[name] = len(lines)
        if len(lines) > KNOWN.get(name, 0):
            out += [f"{name}:{n}: a catch that does nothing; show the failure in an alert" for n in lines]
    out += [f"{name}: no longer has {KNOWN[name]} silent catch(es) (now {seen[name]}); lower its KNOWN entry"
            for name in sorted(KNOWN) if seen[name] < KNOWN[name]]
    return out


def main(argv: list[str]) -> int:
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else ROOT
    found = problems(root)
    if found is None:
        print("BLIND: no Swift file under fichero/fichero/Views to scan")
        return 2
    print("\n".join(found) or "ok: no new silent catch in a view")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
