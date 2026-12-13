"""The engine's source cites the specs, never a build note (source-audit-1, #7191).

The `build-notes-*.md` files under `docs/contributor_manual/specs/` were folded
into the specs that own their behaviours and deleted (for example
`readings-and-apparatus.md` and `segments-and-geometry.md` hold the former
slice notes). A docstring or comment in `fichero_server` that still names a
build note points a reader at a file that is not there.
"""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "fichero_server"


def test_no_engine_source_file_names_a_build_note():
    assert SRC.is_dir(), SRC
    citing = sorted(
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if "build-notes-" in p.read_text(encoding="utf-8")
    )
    assert citing == [], f"these files cite a deleted build note: {citing}"
