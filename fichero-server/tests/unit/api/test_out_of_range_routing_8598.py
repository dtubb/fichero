"""Out-of-range characters in readings (#8598, items 3a and 3b), through the routes the app reads.

3a: where the readers disagree (`GET /api/documents/{id}/disagreement`), a line one reader wrote with an out-of-range character
(a private-use code point, a Cyrillic lookalike in a Latin word) is marked and routed to review, the reader and the kinds named.
3b: compare-readers carries each reader's out-of-range rate, with the kinds and scripts behind it. Both come from the one
function, `recipes/script_sanity.py`."""
from __future__ import annotations

from tests.unit.api.test_where_the_readers_disagree_5665 import _lines, _page, _read

CLEAN = "Yten dixo el testigo"
PRIVATE_USE = "Yten dixo el testigo"
LOOKALIKE = "Yten dixo el testigо"  # Cyrillic о for o


def _two_readers(db, second):
    page, pass_row = _page(db)
    [line] = _lines(db, page, pass_row, 1)
    _read(db, page, line, CLEAN, run="run-1")
    _read(db, page, line, second, run="run-2")
    return page, line


def test_a_line_with_a_private_use_character_is_routed_to_review_in_a_two_reader_recipe(db, client):
    page, line = _two_readers(db, PRIVATE_USE)
    body = client.get(f"/api/documents/{page.id}/disagreement").json()
    [only] = body["lines"]
    assert only["segment_id"] == line.id and only["routed_to_review"] is True
    [flag] = only["out_of_range"]
    assert flag["reader"].endswith("#run-2") and flag["kinds"] == ["private-use"]


def test_a_clean_line_is_not_routed(db, client):
    page, _line = _two_readers(db, CLEAN)
    [only] = client.get(f"/api/documents/{page.id}/disagreement").json()["lines"]
    assert only["routed_to_review"] is False and only["out_of_range"] == []


def test_a_cyrillic_lookalike_in_a_latin_word_routes_the_line_as_a_confusable(db, client):
    page, _line = _two_readers(db, LOOKALIKE)
    [only] = client.get(f"/api/documents/{page.id}/disagreement").json()["lines"]
    assert only["routed_to_review"] is True
    assert "confusable" in only["out_of_range"][0]["kinds"]


def test_compare_readers_shows_each_readers_out_of_range_rate_with_its_kinds_and_scripts(db, client):
    page, _line = _two_readers(db, LOOKALIKE)
    body = client.get(f"/api/documents/{page.id}/compare-readers").json()
    by_run = {r["id"].split("#")[1]: r["out_of_range"] for r in body["readers"]}
    assert by_run["run-1"]["rate"] == 0.0 and by_run["run-1"]["counts"] == {}
    second = by_run["run-2"]
    assert second["rate"] > 0 and second["counts"]["confusable"] == 1
    assert second["by_script"] == {"Cyrl": 1}
