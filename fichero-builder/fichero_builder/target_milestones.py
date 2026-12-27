"""The one reader of the target milestone list (#8513, one plan): `docs/contributor_manual/specs/milestones.txt`, generated
from the GitHub milestones' Build order; never hand-edit (GitHub is the plan, owner 2026-12-23: each milestone's description
starts "Build order: N of M" and the Project "Fichero 1.0" mirrors it; the file is a snapshot so the guards run offline, and
only `builder order` and the builder's GitHub walk write it). One name per line in build order, `#` lines are comments; a `# parked: NAME` comment line names a parked milestone or bucket (an fnmatch
pattern like `Bugs - *`), never a target. `scripts/check_spec_milestones.py`, `builder file` and `scripts/file_issue.sh`
(`python3 -m fichero_builder.target_milestones --has NAME`) all read it here. Standard library only; Python 3.9 runs it."""
from __future__ import annotations

import re
import sys
from pathlib import Path

PATH = "docs/contributor_manual/specs/milestones.txt"
REPO = Path(__file__).resolve().parents[2]


_RANK_PREFIX = re.compile(r"^\s*(\d{1,3})\s+")
_RANK_DESC = re.compile(r"Build order:\s*(\d+)", re.I)


def milestone_name(title: str) -> str:
    """The milestone's plain name: a leading build-order number is dropped ("13 source-model" -> "source-model", #8649). The one
    place milestone titles are compared by name, so a rename to "NN name" and a later renumbering break nothing."""
    return _RANK_PREFIX.sub("", title, count=1).strip()


def milestone_rank(title: str, description: str = "") -> int | None:
    """The build order: the title's leading number when it has one, else the description's `Build order: N`, else None."""
    m = _RANK_PREFIX.match(title) or _RANK_DESC.search(description or "")
    return int(m.group(1)) if m else None


def same(a: str, b: str) -> bool:
    """Two milestone titles name the same milestone, with or without a build-order number."""
    return milestone_name(a) == milestone_name(b)


def find(title: str, titles) -> str | None:
    """The one of `titles` that is `title` by name (exact title first), else None."""
    titles = list(titles)
    return title if title in titles else next((t for t in titles if same(t, title)), None)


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
    """The current milestone: the one `# cursor: NAME` line of milestones.txt (#8622), committed and moved only by a commit.
    Raises ValueError when the line is missing, repeated, empty, or names a milestone not in the build order."""
    text = (Path(root or REPO) / PATH).read_text(encoding="utf-8")
    found = [ln.strip()[len(CURSOR):].strip() for ln in text.splitlines() if ln.strip().startswith(CURSOR)]
    if len(found) != 1 or not found[0] or find(found[0], parse(text)) is None:
        raise ValueError(f"{PATH} needs exactly one `{CURSOR} NAME` line naming a milestone in the build order, got {found!r}")
    return found[0]


def position(name: str, root=None) -> tuple[int, int] | None:
    """(1-based place, count) of a milestone in the build order, for telling a worker its step's place; None when not listed."""
    ns = names(root)
    at = find(name, ns)
    return (ns.index(at) + 1, len(ns)) if at is not None else None


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "--has":
        print("usage: python3 -m fichero_builder.target_milestones --has NAME", file=sys.stderr)
        return 2
    return 0 if find(argv[1], names()) is not None else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
