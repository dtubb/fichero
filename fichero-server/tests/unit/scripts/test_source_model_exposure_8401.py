"""source.lang step 3 (#8401): every source-model field is readable (and, where the model allows, settable)
through HTTP, the CLI, MCP and AppleScript, and the generated table says so."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[4] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_source_model_exposure as exposure  # noqa: E402

FIELDS = {
    "language", "script", "direction", "line_progression", "encoding", "hands",
    "declared scripts", "declared signs", "regions", "reading order", "passes", "provenance",
}


def test_every_source_model_field_has_a_row():
    assert {r.field for r in exposure.ROWS} == FIELDS


def test_every_row_resolves_on_every_surface():
    assert exposure.problems() == []


def test_a_field_that_is_not_settable_says_why():
    for row in exposure.ROWS:
        assert bool(row.set_route) != bool(row.why_not_settable), row.field


def test_a_missing_route_is_reported():
    bad = exposure.Row("x", ("GET", "/api/nope"), None, None, "reason")
    assert any("/api/nope" in p for p in exposure.problems([bad]))


def test_the_checked_in_table_is_current():
    assert exposure.table() == exposure.TABLE_PATH.read_text()
