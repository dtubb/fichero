"""`kg.teach.names-error-table` (#5545): one page with one error of each kind gives five rows of one, each with its
example a person can open on the page."""
from __future__ import annotations

from fichero_server.knowledge.names_scorer import score_names

TEXT = "Pedro Ruiz met Doña Ana in Sevilla and the mayor spoke on 3 May."
#                                0         1         2         3         4         5
CHECKED = {"p": [(0, 10, "person"), (15, 23, "person"), (27, 34, "place"), (62, 63, "place")]}


def test_one_error_of_each_kind_is_one_row_of_one_with_an_example():
    predicted = {"p": [(0, 10, "place"),      # the right stretch, the wrong kind
                       (19, 23, "person"),    # a title cut off the name: wrong boundary
                       (27, 34, "place"),     # right
                       (39, 48, "person")],   # "the mayor": overlaps no checked name: invented
                 }                            # (62, 63) is never predicted: missed
    result = score_names(CHECKED, predicted, texts={"p": TEXT}, not_on_page={"p": ["Pedro Ruíz"]})
    rows = {r["error"]: r for r in result["errors"]["table"]}
    assert set(rows) == {"wrong_kind", "wrong_boundary", "invented", "missed", "not_on_page"}
    assert all(r["count"] == 1 and len(r["examples"]) == 1 for r in rows.values())
    assert rows["wrong_kind"]["examples"][0]["text"] == "Pedro Ruiz"
    assert rows["wrong_kind"]["examples"][0]["checked_kind"] == "person"
    assert rows["wrong_boundary"]["examples"][0]["checked_text"] == "Doña Ana"
    assert rows["invented"]["examples"][0]["text"] == TEXT[39:48]
    assert rows["missed"]["examples"][0]["document"] == "p"
    assert rows["not_on_page"]["examples"][0]["text"] == "Pedro Ruíz"
    kinds = {(r["error"], r["kind"]) for r in result["errors"]["by_kind"]}
    assert ("missed", "place") in kinds and ("invented", "person") in kinds


def test_examples_stop_at_three():
    checked = {"p": [(i * 4, i * 4 + 2, "person") for i in range(6)]}
    result = score_names(checked, {}, texts={"p": "ab cd ef gh ij kl mn"})
    (row,) = result["errors"]["table"]
    assert row["error"] == "missed" and row["count"] == 6 and len(row["examples"]) == 3
