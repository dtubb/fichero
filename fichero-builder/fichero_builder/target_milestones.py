"""The one reader of the target milestone list (#8513, one plan): `docs/contributor_manual/specs/milestones.txt`, one name per
line in build order, `#` lines are comments. `scripts/check_spec_milestones.py`, `builder file` and `scripts/file_issue.sh`
(`python3 -m fichero_builder.target_milestones --has NAME`) all read it here. Standard library only; Python 3.9 runs it."""
from __future__ import annotations

import sys
from pathlib import Path

PATH = "docs/contributor_manual/specs/milestones.txt"
REPO = Path(__file__).resolve().parents[2]


def names(root=None) -> list[str]:
    """The names in build order. A missing file raises: it is the list, never a hint."""
    text = (Path(root or REPO) / PATH).read_text(encoding="utf-8")
    return [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "--has":
        print("usage: python3 -m fichero_builder.target_milestones --has NAME", file=sys.stderr)
        return 2
    return 0 if argv[1] in names() else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
