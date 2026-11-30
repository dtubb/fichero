"""`hands.calib.four-bands-in-the-reader` (#6972): the readings list gives each word of a reading its calibrated
probability and band, through the newest fit on its reader's card; the reading's own figures are not changed."""
from __future__ import annotations

from fichero_server.models import ContentRepresentation
from fichero_server.training import calibration, evaluation
from tests.unit.api.test_segment_readings import _artifact, _convert, _converted_segments, _make_doc, _write

TEXT = "uno dos tres"
CONFIDENCES = [0.99] * 3 + [0.9] + [0.85] * 3 + [0.9] + [0.5] * 4


def _fit(ece: float, at: str, temperature: float = 1.0) -> dict:
    return {"fitted": True, "method": "temperature", "small_sample": False, "fitted_at": at,
            "word": {"mapping": {"method": "temperature", "temperature": temperature}, "report": {"ece": ece}}}


def _reading(db, client, model: str | None):
    artifact = _artifact(db, _make_doc(db))
    _convert(client, artifact.id)
    segment = _converted_segments(db, artifact.id)[2]
    made = _write(db, segment, content=TEXT)
    stored = db.get(ContentRepresentation, made.result["id"])
    db.save(stored.model_copy(update={"char_confidences": CONFIDENCES, "producer_model": model}))
    return segment


def _listed(client, segment) -> dict:
    (item,) = [i for i in client.get(f"/api/segments/{segment.id}/readings").json()["items"] if i["char_confidences"]]
    return item


def test_the_bounds_are_in_one_table():
    assert [calibration.band_of(p) for p in (0.95, 0.949, 0.80, 0.799, 0.0)] == [
        "trusted", "likely", "likely", "unsure", "unsure"]
    assert calibration.band_of(None) == "not read"


def test_each_word_has_its_probability_and_band_and_the_raw_figures_are_kept(db, client, monkeypatch):
    monkeypatch.setattr(evaluation, "model_evaluations", lambda model, reader: [
        {"calibration": _fit(0.9, "old")}, {"calibration": _fit(0.04, "2026-11-29T10:00:00+00:00")},
        {"calibration": {"fitted": False}}])
    segment = _reading(db, client, "reader-a")
    item = _listed(client, segment)
    bands = item["bands"]
    assert bands["calibrated"] and bands["ece"] == 0.04 and bands["fitted_at"] == "2026-11-29T10:00:00+00:00"
    assert [(w["text"], w["band"]) for w in bands["words"]] == [("uno", "trusted"), ("dos", "likely"), ("tres", "unsure")]
    assert [(w["start"], w["end"]) for w in bands["words"]] == [(0, 3), (4, 7), (8, 12)]
    assert [b["band"] for b in bands["bounds"]] == ["trusted", "likely", "unsure"]
    assert item["char_confidences"] == CONFIDENCES


def test_a_reader_with_no_fit_has_no_bands_and_says_why(db, client, monkeypatch):
    monkeypatch.setattr(evaluation, "model_evaluations", lambda model, reader: [])
    segment = _reading(db, client, "reader-b")
    bands = _listed(client, segment)["bands"]
    assert bands["calibrated"] is False and bands["why"] == "not calibrated yet" and bands["words"] == []
