"""`terms.concordance.every-occurrence-in-its-line` and `explore.corpus.keyword-in-context` (#7017): every occurrence of a
term in its line with the term centred, sortable, each row naming the line and page it opens."""
from __future__ import annotations

import pytest

from fichero_server.search import terms
from tests.unit.search._terms_planted import plant

pytestmark = pytest.mark.source_model


def _rows(client, folder_id: str, term: str = "viuda", **params) -> dict:
    response = client.get("/api/terms/concordance", params={"folder_id": folder_id, "term": term, **params})
    assert response.status_code == 200, response.text
    return response.json()


def test_one_row_per_occurrence_with_the_term_centred(db, client, tmp_path):
    folder_id, ids = plant(db, tmp_path)
    body = _rows(client, folder_id)
    assert body["count"] == len(body["rows"]) == 6
    by_text = {" ".join([*r["left"], r["term"], *r["right"]]): r for r in body["rows"]}
    row = by_text["casada con Maria, viuda"]
    assert (row["left"], row["term"], row["right"]) == (["casada", "con", "Maria,"], "viuda", [])
    assert by_text["viuda de Juan Perez"]["left"] == []
    assert by_text["Viuda y doncella"]["term"] == "Viuda", "the term is shown as written; the match ignores case"
    assert by_text["doncella de Sevilla, viuda."]["term"] == "viuda."
    assert {r["document_id"] for r in body["rows"]} == set(ids.values())


def test_a_row_names_the_line_and_page_it_opens(db, client, tmp_path):
    folder_id, ids = plant(db, tmp_path)
    for row in _rows(client, folder_id)["rows"]:
        listed = client.get(f"/api/segments/document/{row['document_id']}").json()
        line = next(s for s in listed["segments"] if s["id"] == row["segment_id"])
        assert line["kind"] == "line"
        assert row["term"].strip(".,").casefold() in line["text"].casefold()


def test_window_cuts_the_context(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    body = _rows(client, folder_id, term="doncella", window=1)
    assert sorted((r["left"], r["right"]) for r in body["rows"]) == [([], ["de"]), (["y"], [])]


def test_sort_by_left_right_and_date(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    left = [r["left"][-1:] for r in _rows(client, folder_id, sort="left")["rows"]]
    keys = [[w.casefold().strip(",.") for w in side] for side in left]
    assert keys == sorted(keys), "the word nearest the term first, then the next"
    dates = [r["date_jdn"] for r in _rows(client, folder_id, sort="date")["rows"]]
    assert dates == [2300000] * 3 + [2310000] * 2 + [None], "the undated line is last"
    assert [r["date_jdn"] for r in _rows(client, folder_id, sort="date", descending="true")["rows"]][:2] == [2310000] * 2
    refused = client.get("/api/terms/concordance", params={"folder_id": folder_id, "term": "viuda", "sort": "writer"})
    assert refused.status_code == 422, "no writer field yet: a sort on it is refused, not quietly ignored"


def test_a_term_with_no_letters_is_refused(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    assert client.get("/api/terms/concordance", params={"folder_id": folder_id, "term": ".,"}).status_code == 422


def test_the_rows_of_a_vocabulary_term_are_its_count(db, client, tmp_path):
    """WHY: a count that opens to a different number of lines than it states is not a count."""
    folder_id, _ids = plant(db, tmp_path)
    vocabulary = client.get("/api/terms/vocabulary", params={"folder_id": folder_id}).json()
    for row in vocabulary["terms"]:
        assert _rows(client, folder_id, term=row["lines"]["term"])["count"] == row["count"]


def test_left_sort_is_by_the_nearest_word_first():
    lines = [terms.Line("a", "d", None, "zeta alfa X", None, 0), terms.Line("b", "d", None, "alfa beta X", None, 1)]
    rows = terms.concordance(lines, "x", sort="left")["rows"]
    assert [r["segment_id"] for r in rows] == ["a", "b"], "`alfa` (a) is nearer the term than `beta` (b)"


def test_limit_and_offset_page_the_rows_and_count_stays_the_total(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    everything = _rows(client, folder_id)["rows"]
    page = _rows(client, folder_id, limit=2, offset=1)
    assert page["count"] == 6 and page["rows"] == everything[1:3]


def test_a_folder_that_is_not_a_document_is_refused(client):
    assert client.get("/api/terms/concordance", params={"folder_id": "nope", "term": "viuda"}).status_code == 404
