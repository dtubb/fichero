"""Script families a text-touching test runs over (Testing Constitution, Article 12b).

The list of families is the "Supported script families" table of the source model spec; this helper reads it
and loads one fixture file per family from ``fixtures/languages/``. A test never carries its own list.

    from tests.language_families import FAMILIES, family_samples

    @pytest.mark.parametrize("family", FAMILIES)
    def test_thing(family):
        for sample in family_samples(family): ...
"""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = REPO / "docs/contributor_manual/specs/source/languages-scripts-signs.md"
FIXTURES = Path(__file__).parent / "fixtures" / "languages"
_HEADING = "### Supported script families"
_ROW = re.compile(r"^\|\s*`([a-z0-9-]+)`\s*\|\s*([^|]+?)\s*\|")


def read_families(spec: Path = SPEC) -> list[str]:
    """Family names from the spec's table, in table order. Raises when the table is missing or empty."""
    lines = spec.read_text(encoding="utf-8").splitlines()
    if _HEADING not in lines:
        raise AssertionError(f"{spec}: no '{_HEADING}' section")
    found: list[str] = []
    for line in lines[lines.index(_HEADING) + 1 :]:
        if line.startswith("#"):
            break
        match = _ROW.match(line)
        if match:
            found.append(match.group(1))
    if not found:
        raise AssertionError(f"{spec}: the supported script families table has no rows")
    return found


def family_samples(family: str, fixtures: Path = FIXTURES) -> list[dict]:
    """The synthetic samples of one family. Raises when its fixture file is missing or empty."""
    path = fixtures / f"{family}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["family"] == family, f"{path} declares family {data['family']!r}"
    assert data["samples"], f"{path} has no samples"
    return data["samples"]


FAMILIES = read_families()
