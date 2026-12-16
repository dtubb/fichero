"""Catalogue contract (#4322): every registered tool runs and has an owning spec line.

Misses that exist today sit in tool_catalogue_baseline.json, each with its
reason. The baseline may only shrink: an entry whose tool is now fine fails
until it is deleted, and a new miss fails because it is not listed.
"""

import json
import re
from pathlib import Path

from fichero_server.workflows.registry import is_tool_executable, list_tools

BASELINE = json.loads((Path(__file__).parent / "tool_catalogue_baseline.json").read_text())
SPECS = Path(__file__).resolve().parents[4] / "docs" / "contributor_manual" / "specs"


def _names() -> list[str]:
    return [t.name for t in list_tools()]


def _spec_text() -> str:
    files = sorted(SPECS.rglob("*.md"))
    assert files, f"no spec files under {SPECS}"
    return "\n".join(p.read_text() for p in files)


def _unnamed(names: list[str]) -> set[str]:
    text = _spec_text()
    return {
        n for n in names
        if not re.search(r"(?<![\w.-])" + re.escape(n) + r"(?![\w-])", text)
    }


def _check(found: set[str], baseline: dict[str, str], what: str) -> None:
    new = found - baseline.keys()
    assert not new, f"{what}: not in the baseline, fix them: {sorted(new)}"
    fixed = baseline.keys() - found
    assert not fixed, f"{what}: fixed, delete from the baseline: {sorted(fixed)}"


def test_every_definition_has_an_implementation():
    missing = {n for n in _names() if not is_tool_executable(n)}
    _check(missing, BASELINE["no_implementation"], "definition without an implementation")


def test_every_tool_is_named_in_a_spec():
    _check(_unnamed(_names()), BASELINE["unnamed_in_specs"], "tool named in no spec")


def test_a_tool_with_no_line_is_caught():
    assert "no_such_tool_zz" in _unnamed(_names() + ["no_such_tool_zz"])
