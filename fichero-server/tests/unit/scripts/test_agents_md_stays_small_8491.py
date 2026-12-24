"""AGENTS.md is read at every session start, so it stays small and its links resolve (#8491)."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
AGENTS = ROOT / "AGENTS.md"
MOVED = ROOT / "docs" / "contributor_manual" / "agents"
LINK = re.compile(r"\]\(([^)#]+)(?:#[^)]*)?\)")


def test_agents_md_is_under_8_kib() -> None:
    size = len(AGENTS.read_bytes())
    assert size < 8192, f"AGENTS.md is {size} bytes; move a section to {MOVED.relative_to(ROOT)}/"


def test_every_link_in_agents_md_resolves() -> None:
    links = LINK.findall(AGENTS.read_text(encoding="utf-8"))
    assert links, "AGENTS.md has no links: the index of moved sections is gone"
    missing = [x for x in links if not x.startswith("http") and not (ROOT / x).is_file()]
    assert not missing, f"AGENTS.md links to files that do not exist: {missing}"


def test_every_moved_section_file_is_linked_from_agents_md() -> None:
    files = sorted(p.name for p in MOVED.glob("*.md"))
    assert files, "no moved sections under docs/contributor_manual/agents/"
    text = AGENTS.read_text(encoding="utf-8")
    unlinked = [f for f in files if f"agents/{f}" not in text]
    assert not unlinked, f"moved sections not linked from AGENTS.md: {unlinked}"
