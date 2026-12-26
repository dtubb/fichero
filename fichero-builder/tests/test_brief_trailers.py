"""plan.land.trailers-documented (#8622, docs/contributor_manual/specs/harness/spec-to-close.md): AGENTS.md, the spec template's
Hygiene note and the worker brief state the two commit lines in the same words."""
from __future__ import annotations

import re
from pathlib import Path

from fichero_builder import brief_tool

ROOT = Path(__file__).resolve().parents[2]
LINES = "Every commit of a step carries `Part of #<step issue>`; the commit that completes a spec bullet carries `Behaviour: <id>`."


def _flat(text: str) -> str:
    return " ".join(re.sub(r"(?m)^\s*>\s?", "", text).split())


def test_agents_md_the_template_and_the_brief_say_the_two_lines_in_one_wording():
    places = {"AGENTS.md": (ROOT / "AGENTS.md").read_text(), "_TEMPLATE.md": (ROOT / "docs/contributor_manual/specs/_TEMPLATE.md").read_text(),
              "the brief": "\n".join(brief_tool._CODE_PREAMBLE("#1"))}
    assert [k for k, t in places.items() if LINES not in _flat(t)] == []
