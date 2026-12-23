"""`terms.vocabulary.table-of-any-set` (#7017): a set's terms as a table, counted from the lines of its sources."""
from __future__ import annotations

import re

import pytest

from fichero_server.search import terms
from tests.unit.search._terms_planted import PAGES, plant

pytestmark = pytest.mark.source_model


def _hand_count(word: str) -> int:
    """The planted lines, split on spaces with edge punctuation off: no engine code."""
    return sum(
        1 for _jdn, lines in PAGES.values() for line in lines for token in line.split()
        if re.sub(r"^\W+|\W+$", "", token).casefold() == word
    )


def _terms(client, folder_id: str, **params) -> dict:
    response = client.get("/api/terms/vocabulary", params={"folder_id": folder_id, **params})
    assert response.status_code == 200, response.text
    return response.json()


def test_counts_equal_a_hand_count_through_the_route(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    body = _terms(client, folder_id)
    by_term = {row["term"]: row for row in body["terms"]}
    assert by_term["viuda"]["count"] == _hand_count("viuda") == 6
    assert by_term["doncella"]["count"] == _hand_count("doncella") == 2
    assert by_term["bruja"]["count"] == 1
    total = sum(len(line.split()) for _jdn, lines in PAGES.values() for line in lines)
    assert body["words_read"] == total
    assert by_term["viuda"]["rate_per_thousand"] == pytest.approx(6 * 1000 / total, abs=1e-3)
    assert body["kind"] == "transcription"


def test_documents_first_last_and_unevenness(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    by_term = {row["term"]: row for row in _terms(client, folder_id)["terms"]}
    viuda = by_term["viuda"]
    assert viuda["documents"] == 3
    assert (viuda["first_jdn"], viuda["last_jdn"]) == (2300000, 2310000), "the undated page is attested but dates nothing"
    assert by_term["bruja"]["first_jdn"] is None
    # the two dated documents hold 3 and 2 uses of "viuda": Gini of [2, 3] = 0.1; "bruja" is in the undated page alone
    assert viuda["unevenness"] == pytest.approx(0.1, abs=1e-4)
    assert by_term["bruja"]["unevenness"] is None


def test_every_row_carries_the_query_of_its_lines_and_no_prose(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    body = _terms(client, folder_id)
    assert set(body) == {"kind", "level", "words_read", "lines_read", "too_unsure_to_count", "term_count", "terms", "waits_for"}
    for row in body["terms"]:
        assert set(row) == {"term", "count", "rate_per_thousand", "documents", "first_jdn", "last_jdn", "unevenness",
                            "forms", "lines"}
        assert row["lines"] == {"term": row["term"]}


def test_rows_sort_on_a_named_column_only(db, client, tmp_path):
    folder_id, _ids = plant(db, tmp_path)
    counts = [row["count"] for row in _terms(client, folder_id, sort="count")["terms"]]
    assert counts == sorted(counts, reverse=True)
    names = [row["term"] for row in _terms(client, folder_id, sort="term", descending="false")["terms"]]
    assert names == sorted(names)
    assert len(_terms(client, folder_id, min_count=2)["terms"]) == 3  # viuda, doncella, de
    refused = client.get("/api/terms/vocabulary", params={"folder_id": folder_id, "sort": "importance"})
    assert refused.status_code == 422 and "count" in refused.text


def test_it_says_which_reading_was_counted(db, client, tmp_path):
    """WHY: counting the as-written line and its regularised level gives different words (`explore.corpus.which-reading`)."""
    folder_id, ids = plant(db, tmp_path)
    assert _terms(client, folder_id, kind="transcription", level="regularised")["terms"] == []
    body = _terms(client, folder_id, kind="transcription", level="as_written")
    assert body["level"] == "as_written" and body["term_count"] > 0


def test_a_folder_that_is_not_a_document_is_refused(client):
    assert client.get("/api/terms/vocabulary", params={"folder_id": "nope"}).status_code == 404


def test_the_unevenness_of_a_term_in_one_document_is_the_most_uneven():
    lines = [terms.Line("a", "d1", None, "x x x", 1, 0), terms.Line("b", "d2", None, "y", 2, 1)]
    row = {r["term"]: r for r in terms.vocabulary(lines)["terms"]}["x"]
    assert row["unevenness"] == pytest.approx(0.5)


def test_unevenness_reads_only_the_documents_that_use_the_term():
    """The zero documents take the lowest ranks, so the Gini is computed from the non-zero counts and how many
    documents are dated: the same number as the Gini over the whole list with its zeros."""
    def dense(per_document):
        n, total = len(per_document), sum(per_document)
        ordered = sorted(per_document)
        return round(2 * sum((i + 1) * v for i, v in enumerate(ordered)) / (n * total) - (n + 1) / n, 6)

    for used, dated in (([3], 2), ([1, 1], 2), ([5, 1, 2], 10), ([4], 1000)):
        assert terms._unevenness(used, dated) == dense(used + [0] * (dated - len(used)))
    assert terms._unevenness([3], 1) is None
