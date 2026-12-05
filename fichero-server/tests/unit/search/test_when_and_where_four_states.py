"""`terms.sheet.when-and-where-in-four-states`, `explore.corpus.word-use-over-time` (#7019): a term's use by year is a rate
against the words read, and each year is present, absent in pages read with confidence, unknown (pages unread or read
unsurely) or no pages held. A zero is never given for the last two."""
from __future__ import annotations

import pytest

from fichero_server.histdate import gregorian_to_jdn
from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.training import evaluation
from tests.unit.search._terms_planted import plant, read_by_kraken

pytestmark = pytest.mark.source_model

FIT = {"fitted": True, "method": "temperature", "small_sample": False, "fitted_at": "2026-11-29T10:00:00+00:00",
       "word": {"mapping": {"method": "temperature", "temperature": 1.0}, "report": {"ece": 0.04}}}
PAGES = {
    "y1700": (gregorian_to_jdn(1700, 5, 1), ["viuda de Juan", "la viuda"]),
    "y1701": (gregorian_to_jdn(1701, 5, 1), ["doncella de Sevilla"]),
    "y1703": (gregorian_to_jdn(1703, 5, 1), ["bruja o hechicera"]),
    "y1705": (gregorian_to_jdn(1705, 5, 1), ["viuda"]),
    "undated": (None, ["viuda"]),
}


def _get(client, **params) -> dict:
    response = client.get("/api/terms/when-and-where", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _planted(db, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "model_evaluations", lambda model, reader: [{"calibration": FIT}])
    folder_id, ids = plant(db, tmp_path, PAGES)
    read_by_kraken(db, ids["y1703"], "bruja o hechicera", 0.5)  # every word unsure
    # a dated page nobody has read
    db.save(Document(name="y1704", doc_type=DocType.file, file_type=FileType.image, path="/p/y1704.jpg",
                     status=Status.completed, parent_id=folder_id, sequence=9, date_jdn=gregorian_to_jdn(1704, 5, 1)))
    return folder_id


def test_each_year_is_in_one_of_four_states_and_only_the_first_two_have_a_rate(db, client, tmp_path, monkeypatch):
    folder_id = _planted(db, tmp_path, monkeypatch)
    body = _get(client, term="viuda", folder_id=folder_id)
    years = {row["period"]: row for row in body["periods"]}
    assert [row["period"] for row in body["periods"]] == [1700, 1701, 1702, 1703, 1704, 1705]
    assert {y: r["state"] for y, r in years.items()} == {
        1700: "present", 1701: "absent_read_with_confidence", 1702: "no_pages_held", 1703: "unknown",
        1704: "unknown", 1705: "present"}
    assert years[1700]["count"] == 2 and years[1700]["words_read"] == 5
    assert years[1700]["rate_per_thousand"] == round(2 * 1000 / 5, 4)
    assert years[1701]["count"] == 0 and years[1701]["rate_per_thousand"] == 0.0
    for year in (1702, 1703, 1704):
        assert years[year]["count"] is None and years[year]["rate_per_thousand"] is None, "no zero for an unknown or empty year"


def test_unsure_words_are_shown_beside_the_rate_and_undated_pages_are_counted(db, client, tmp_path, monkeypatch):
    folder_id = _planted(db, tmp_path, monkeypatch)
    body = _get(client, term="viuda", folder_id=folder_id)
    years = {row["period"]: row for row in body["periods"]}
    assert years[1703]["words_unsure"] == 3 and years[1703]["words_read"] == 0
    assert years[1704]["documents"] == 1 and years[1704]["words_read"] == 0
    assert years[1702]["documents"] == 0
    assert body["undated_documents"] == 1
    assert {a: b for a, b in body["waits_for"].items()} == {"place": "a place on documents", "archive": "an archive on documents"}


def test_a_term_with_no_letters_is_refused(db, client, tmp_path, monkeypatch):
    folder_id = _planted(db, tmp_path, monkeypatch)
    response = client.get("/api/terms/when-and-where", params={"term": "...", "folder_id": folder_id})
    assert response.status_code == 422
