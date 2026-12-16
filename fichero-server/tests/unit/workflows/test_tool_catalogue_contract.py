"""Catalogue contract (#4322): every registered tool runs and has an owning spec line.

Misses that exist today sit in tool_catalogue_baseline.json, each with its
reason. The baseline may only shrink: an entry whose tool is now fine fails
until it is deleted, and a new miss fails because it is not listed.
"""

import json
import re
from pathlib import Path

from _scan_files import scan_rglob
from fichero_server.workflows.registry import is_tool_executable, list_tools

BASELINE = json.loads((Path(__file__).parent / "tool_catalogue_baseline.json").read_text())
SPECS = Path(__file__).resolve().parents[4] / "docs" / "contributor_manual" / "specs"


def _names() -> list[str]:
    return [t.name for t in list_tools()]


def _spec_text() -> str:
    files = sorted(scan_rglob(SPECS, "*.md"))
    assert files, f"no spec files under {SPECS}"
    return "\n".join(p.read_text() for p in files)


def _unnamed(names: list[str]) -> set[str]:
    text = _spec_text()
    return {
        n for n in names
        if not re.search(r"(?<![\w.-])" + re.escape(n) + r"(?![\w-])", text)
    }


def test_every_definition_has_an_implementation():
    base = BASELINE["no_implementation"]
    missing = {n for n in _names() if not is_tool_executable(n)}
    assert not missing - base.keys(), f"not in the baseline, fix them: {sorted(missing - base.keys())}"
    assert not base.keys() - missing, f"fixed, delete from the baseline: {sorted(base.keys() - missing)}"


def test_every_tool_is_named_in_a_spec():
    base = BASELINE["unnamed_in_specs"]
    unnamed = _unnamed(_names())
    assert not unnamed - base.keys(), f"not in the baseline, fix them: {sorted(unnamed - base.keys())}"
    assert not base.keys() - unnamed, f"named now, delete from the baseline: {sorted(base.keys() - unnamed)}"


def test_a_tool_with_no_line_is_caught():
    assert "no_such_tool_zz" in _unnamed(_names() + ["no_such_tool_zz"])
