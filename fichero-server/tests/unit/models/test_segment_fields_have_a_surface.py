"""Every stored `Segment` field has a row in the spec's field table saying where it is shown and edited.

Spec: `source/segment-metadata.md`, `source.metadata.field-table-guard`. A field added to the model with no row, a row
whose Shown or Edited cell is empty, and a row naming a field the model no longer has, each fail.
"""

from __future__ import annotations

import pathlib
import re

from fichero_server.models.segments import Segment

SPEC = pathlib.Path(__file__).resolve().parents[4] / "docs/contributor_manual/specs/source/segment-metadata.md"
ROW = re.compile(r"^\| `Segment\.(\w+)` \|(.*)\|\s*$")
EMPTY = {"", "-", "—", "?", "TBD"}


def field_rows(text: str) -> dict[str, list[str]]:
    """{field: its row's other cells} for every `| `Segment.<field>` | ... |` line."""
    rows: dict[str, list[str]] = {}
    for line in text.splitlines():
        match = ROW.match(line)
        if match:
            assert match.group(1) not in rows, f"Segment.{match.group(1)} has two rows in the field table"
            rows[match.group(1)] = [cell.strip() for cell in match.group(2).split("|")]
    return rows


def problems(fields: set[str], rows: dict[str, list[str]]) -> list[str]:
    """What is wrong with the table for these model fields, one line each; empty when nothing is."""
    found = [f"Segment.{name} has no row in the field table" for name in sorted(fields - rows.keys())]
    found += [f"the field table names Segment.{name}, which the model does not have" for name in sorted(rows.keys() - fields)]
    for name in sorted(fields & rows.keys()):
        cells = rows[name]
        if len(cells) != 3:
            found.append(f"Segment.{name}'s row needs three cells after the field (attribute, shown, edited); it has {len(cells)}")
            continue
        for label, cell in (("Shown", cells[1]), ("Edited", cells[2])):
            if cell in EMPTY:
                found.append(f"Segment.{name}'s {label} cell is empty: name a surface, a `[GAP]` behaviour id, or `engine-only` with the reason")
    return found


def test_every_segment_field_has_a_shown_and_an_edited_cell():
    assert problems(set(Segment.model_fields), field_rows(SPEC.read_text(encoding="utf-8"))) == []


def test_a_new_field_without_a_row_is_named():
    rows = {"kind": ["Kind", "the outline row", "the Inspector"]}
    assert problems({"kind", "weather"}, rows) == ["Segment.weather has no row in the field table"]


def test_an_empty_cell_and_a_stale_row_are_named():
    rows = field_rows("| `Segment.kind` | Kind | — | the Inspector |\n| `Segment.gone` | Gone | a | b |\n")
    assert problems({"kind"}, rows) == [
        "the field table names Segment.gone, which the model does not have",
        "Segment.kind's Shown cell is empty: name a surface, a `[GAP]` behaviour id, or `engine-only` with the reason",
    ]
