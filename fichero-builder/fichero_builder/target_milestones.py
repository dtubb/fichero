"""The one reader of the target milestone list (#8513, one plan): `docs/contributor_manual/specs/milestones.txt`, generated
from the GitHub milestones' Build order; never hand-edit (GitHub is the plan, owner 2026-12-23: each milestone's description
starts "Build order: N of M" and the Project "Fichero 1.0" mirrors it; the file is a snapshot so the guards run offline, and
only `builder order` and the builder's GitHub walk write it). One name per line in build order, `#` lines are comments; a `# parked: NAME` comment line names a parked milestone or bucket (an fnmatch
pattern like `Bugs - *`), never a target. `scripts/check_spec_milestones.py`, `builder file` and `scripts/file_issue.sh`
(`python3 -m fichero_builder.target_milestones --has NAME`) all read it here. Standard library only; Python 3.9 runs it."""
from __future__ import annotations

import sys
from pathlib import Path

PATH = "docs/contributor_manual/specs/milestones.txt"
REPO = Path(__file__).resolve().parents[2]


def names(root=None) -> list[str]:
    """The names in build order. A missing file raises: it is the list, never a hint."""
    return parse((Path(root or REPO) / PATH).read_text(encoding="utf-8"))


def parse(text: str) -> list[str]:
    """The names of a milestones.txt text, in build order (comment and blank lines skipped)."""
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]


PARKED = "# parked:"


def parked(root=None) -> list[str]:
    """The parked milestones and buckets (`# parked: NAME` lines; the old build order's Parked list): worked by bug and priority
    or not now, never a lane, owed no spec."""
    text = (Path(root or REPO) / PATH).read_text(encoding="utf-8")
    return [ln.strip()[len(PARKED):].strip() for ln in text.splitlines() if ln.strip().startswith(PARKED)]


CURSOR = "# cursor:"


def cursor(root=None) -> str:
    """The build cursor (`plan.cursor.committed-line`): the `# cursor: NAME` line, else the first name in build order. A cursor
    that names no listed milestone raises: the cursor is never a guess."""
    text = (Path(root or REPO) / PATH).read_text(encoding="utf-8")
    ns = parse(text)
    marked = [ln.strip()[len(CURSOR):].strip() for ln in text.splitlines() if ln.strip().startswith(CURSOR)]
    name = marked[0] if marked else (ns[0] if ns else "")
    if name not in ns:
        raise ValueError(f"the build cursor {name!r} is not a milestone in {PATH}")
    return name


def through_cursor(root=None) -> list[str]:
    """The names at or before the cursor, in build order: the milestones the strict guards judge."""
    ns = names(root)
    return ns[: ns.index(cursor(root)) + 1]


def position(name: str, root=None) -> tuple[int, int] | None:
    """(1-based place, count) of a milestone in the build order, for telling a worker its step's place; None when not listed."""
    ns = names(root)
    return (ns.index(name) + 1, len(ns)) if name in ns else None


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "--has":
        print("usage: python3 -m fichero_builder.target_milestones --has NAME", file=sys.stderr)
        return 2
    return 0 if argv[1] in names() else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
