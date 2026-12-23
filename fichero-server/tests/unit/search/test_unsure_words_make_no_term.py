"""`terms.forms.only-trusted-readings-make-a-term` (#7018): a word read in the unsure band makes no row of the vocabulary,
no concordance row and no proposed form; it is counted as "too unsure to count"."""
from __future__ import annotations

import pytest

from fichero_server.models import Artifact, ContentRepresentation
from fichero_server.training import evaluation
from tests.unit.search._terms_planted import plant

pytestmark = pytest.mark.source_model

PAGES = {"q1": (None, ["viuda de Juan", "bruja o hechicera", "viuda"])}
FIT = {"fitted": True, "method": "temperature", "small_sample": False, "fitted_at": "2026-11-29T10:00:00+00:00",
       "word": {"mapping": {"method": "temperature", "temperature": 1.0}, "report": {"ece": 0.04}}}


def _read_by_kraken(db, document_id: str, text: str, confidence: float) -> None:
    """Give the line `text` a Kraken reading with one confidence figure for every character."""
    for rep in db.query_in(ContentRepresentation, "document_id", [document_id]):
        if rep.content != text:
            continue
        made_by = Artifact(document_id=document_id, artifact_type="transcription", provider="kraken", model="reader-x",
                           content=text)
        db.save(made_by)
        db.save(rep.model_copy(update={"char_confidences": [confidence] * len(text), "producer_model": "reader-x",
                                       "derived_from_artifact_id": made_by.id}))
        return
    raise AssertionError(f"no reading of {text!r}")


def _get(client, path: str, **params) -> dict:
    response = client.get(f"/api/terms/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_a_word_in_the_unsure_band_makes_no_term_and_is_counted_as_too_unsure(db, client, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "model_evaluations", lambda model, reader: [{"calibration": FIT}])
    folder_id, ids = plant(db, tmp_path, PAGES)
    before = _get(client, "vocabulary", folder_id=folder_id)
    assert {"bruja", "hechicera"} <= {row["term"] for row in before["terms"]} and before["too_unsure_to_count"] == 0
    _read_by_kraken(db, ids["q1"], "bruja o hechicera", 0.5)   # every word below 0.80: unsure
    _read_by_kraken(db, ids["q1"], "viuda de Juan", 0.99)      # every word trusted
    after = _get(client, "vocabulary", folder_id=folder_id)
    by_term = {row["term"]: row for row in after["terms"]}
    assert not {"bruja", "o", "hechicera"} & set(by_term), "an unsure word is not a term"
    assert by_term["viuda"]["count"] == 2 and by_term["juan"]["count"] == 1, "trusted words still count"
    assert after["too_unsure_to_count"] == 3
    assert after["words_read"] == before["words_read"] - 3, "unsure words are not in the words read"


def test_the_concordance_does_not_centre_an_unsure_word_and_counts_it(db, client, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "model_evaluations", lambda model, reader: [{"calibration": FIT}])
    folder_id, ids = plant(db, tmp_path, PAGES)
    _read_by_kraken(db, ids["q1"], "bruja o hechicera", 0.5)
    body = _get(client, "concordance", term="bruja", folder_id=folder_id)
    assert body["count"] == 0 and body["rows"] == [] and body["too_unsure_to_count"] == 1


def test_a_reading_with_no_fit_makes_terms_as_before(db, client, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "model_evaluations", lambda model, reader: [])
    folder_id, ids = plant(db, tmp_path, PAGES)
    _read_by_kraken(db, ids["q1"], "bruja o hechicera", 0.5)
    body = _get(client, "vocabulary", folder_id=folder_id)
    assert "bruja" in {row["term"] for row in body["terms"]} and body["too_unsure_to_count"] == 0


def test_an_unsure_spelling_proposes_no_form(db, client, tmp_path, monkeypatch):
    monkeypatch.setattr(evaluation, "model_evaluations", lambda model, reader: [{"calibration": FIT}])
    pages = {"q1": (None, ["viuda", "víuda", "viuda"])}
    folder_id, ids = plant(db, tmp_path, pages)
    assert [p["forms"] for p in _get(client, "forms", folder_id=folder_id)["proposals"]] == [["viuda", "víuda"]]
    _read_by_kraken(db, ids["q1"], "víuda", 0.5)
    body = _get(client, "forms", folder_id=folder_id)
    assert body["proposals"] == [] and body["too_unsure_to_count"] == 1


def test_a_readers_calibration_card_is_read_once_for_all_documents(db, client, tmp_path, monkeypatch):
    from fichero_server.training import calibration

    monkeypatch.setattr(evaluation, "model_evaluations", lambda model, reader: [{"calibration": FIT}])
    folder_id, ids = plant(db, tmp_path, {"q1": (None, ["viuda de Juan"]), "q2": (None, ["bruja o hechicera"])})
    _read_by_kraken(db, ids["q1"], "viuda de Juan", 0.99)
    _read_by_kraken(db, ids["q2"], "bruja o hechicera", 0.5)
    reads: list[str] = []
    real = calibration.latest_word_fit
    monkeypatch.setattr(calibration, "latest_word_fit", lambda model: reads.append(model) or real(model))
    body = _get(client, "vocabulary", folder_id=folder_id)
    assert body["too_unsure_to_count"] == 3
    assert reads == ["reader-x"], "one card read per reader per request, not one per document"
