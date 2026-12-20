#!/usr/bin/env python3
"""Every file under a tests/fixtures or Tests/Fixtures folder has a provenance note (#8187).

A fixture copied from an archive, a book or someone's library carries that text into a public repository with no record
of where it came from or under which licence. A file passes when a PROVENANCE.md in its own folder, or in a folder above
it up to the fixtures root, names it in backticks by its path relative to that PROVENANCE.md (`page.txt`, `deep/page.txt`).
The files that predate the guard are listed in scripts/fixture_provenance_baseline.json; an entry whose file is gone or
now has a note fails, so the list only shrinks. Hidden folders and build output are not walked.

Usage: scripts/check_fixture_provenance.py [--root DIR]
Exit codes: 0 clean, 1 a file with no note (or a stale baseline entry), 2 no fixture folder found."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = Path("scripts") / "fixture_provenance_baseline.json"
NOTE = "PROVENANCE.md"
SKIP_DIRS = {"node_modules", "derived", "DerivedData", "build", "SourcePackages"}  # build output, not committed files


def fixture_root(rel: Path) -> int | None:
    """Index of the `fixtures` part of the first tests/fixtures (or Tests/Fixtures) pair in `rel`, or None."""
    parts = rel.parts
    for i in range(1, len(parts)):
        if (parts[i - 1], parts[i]) in {("tests", "fixtures"), ("Tests", "Fixtures")}:
            return i
    return None


def noted(root: Path, rel: Path, top: int) -> bool:
    """True when a PROVENANCE.md from `rel`'s folder up to its fixtures root names it by its relative path."""
    for depth in range(len(rel.parts) - 1, top, -1):
        folder = Path(*rel.parts[:depth])
        note = root / folder / NOTE
        if note.is_file() and f"`{Path(*rel.parts[depth:]).as_posix()}`" in note.read_text(encoding="utf-8"):
            return True
    return False


def violations(root: Path) -> list[str] | None:
    baseline = set(json.loads((root / BASELINE).read_text(encoding="utf-8"))["files"])
    files: list[tuple[Path, int]] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS)
        rel_dir = Path(dirpath).relative_to(root)
        top = fixture_root(rel_dir)
        if top is not None:
            files += [(rel_dir / name, top) for name in sorted(filenames) if name != NOTE]
    if not files:
        return None
    out, seen = [], set()
    for rel, top in files:
        key = rel.as_posix()
        seen.add(key)
        has_note = noted(root, rel, top)
        if key in baseline and has_note:
            out.append(f"{key}: has a provenance note now; drop it from {BASELINE.as_posix()}")
        elif key not in baseline and not has_note:
            out.append(f"{key}: no provenance note; name it in a {NOTE} in its folder (or one above it) with its source and licence")
    out += [f"{key}: in {BASELINE.as_posix()} but no longer exists; drop it" for key in sorted(baseline - seen)]
    return out


def main(argv: list[str]) -> int:
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else ROOT
    found = violations(root)
    if found is None:
        print("BLIND: no file under a tests/fixtures or Tests/Fixtures folder to check")
        return 2
    print("\n".join(found) or "ok: every fixture has a provenance note or is baselined")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
