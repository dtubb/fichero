"""The engine's source and tests cite the specs, never a deleted note (source-audit-1, #7191).

The `build-notes-*.md` files under `docs/contributor_manual/specs/`, and the
acceptance run of 2026-09-27, were folded into the specs that own their
behaviours and deleted (for example `readings-and-apparatus.md`,
`segments-and-geometry.md` and `formats-and-training.md` hold them now). A
docstring or comment in `fichero_server` or its tests that still names one
points a reader at a file that is not there.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src" / "fichero_server"
TESTS = ROOT / "tests"
DELETED = ("build-notes-", "acceptance-2026-09-27.md")


def _citing(base: Path) -> list[str]:
    here = Path(__file__).resolve()
    return sorted(
        str(p.relative_to(ROOT))
        for p in base.rglob("*.py")
        if p.resolve() != here
        and any(name in p.read_text(encoding="utf-8") for name in DELETED)
    )


def test_no_engine_source_file_names_a_build_note():
    assert SRC.is_dir(), SRC
    citing = _citing(SRC)
    assert citing == [], f"these files cite a deleted note: {citing}"


def test_no_engine_test_file_names_a_build_note():
    assert TESTS.is_dir(), TESTS
    citing = _citing(TESTS)
    assert citing == [], f"these files cite a deleted note: {citing}"
