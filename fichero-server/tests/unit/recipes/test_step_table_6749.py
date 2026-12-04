"""One engine answer per recipe step: every model that ran on the step's ground-truth pages, scored (#6749).

`source/ground-truth.md` `truth.measure.every-model-scored-per-step`. The rows come from the evaluations the models'
cards keep (the bake-off's own scorer); the table adds the cost per 1000 pages and names the cheapest model within the
project's noise band.
"""
from __future__ import annotations

import pytest

from fichero_server.recipes import bakeoff
from fichero_server.training import evaluation
from fichero_server.workflows.transcription_accuracy import POLICIES
from tests.unit.recipes.test_bakeoff_readers import (  # noqa: F401  (fixtures)
    MCCATMUS,
    MEDIEVAL,
    PPOCR,
    READER_IDS,
    folder,
    homes,
    no_apple_vision,
)
from tests.unit.recipes.test_bakeoff_readers import _corrected, _page as _made_page


def _page(doc, distance: int) -> dict:
    chars = 100
    scores = {name: {"cer": distance / chars, "distance": distance, "reference_chars": chars, "hypothesis_chars": chars}
              for name in POLICIES}
    return {"document_id": doc.id, "name": doc.name, "trust": "person", "lines": 10, "scores": scores,
            "words": {"distance": 0, "reference_words": 10}}


@pytest.fixture
def pages(db, tmp_path, folder):  # noqa: F811
    return [_corrected(db, tmp_path, f"p{i}", folder) for i in range(2)]


def _keep(card_id: str, pages, distance: int, seconds: float) -> None:
    evaluation.record_on_card(READER_IDS[card_id], "kraken", {
        "job_id": "j", "pages": [p.id for p in pages], "per_page": [_page(p, distance) for p in pages],
        "speed": evaluation.speed(seconds, len(pages))})


def test_every_model_that_ran_is_a_row_and_the_cheapest_in_the_band_is_proposed(db, tmp_path, pages):
    _keep(PPOCR, pages, 2, 10)
    _keep(MEDIEVAL, pages, 5, 20)
    table = bakeoff.step_table(db, tmp_path, "read-a-line")
    rows = {r["card"]: r for r in table["rows"]}
    assert set(rows) == {PPOCR, MEDIEVAL}
    assert rows[PPOCR]["cer"] == pytest.approx(0.02)
    assert rows[PPOCR]["pages_per_hour"] == pytest.approx(720.0)
    assert rows[PPOCR]["cost_per_1000_usd"] == 0.0
    assert rows[MEDIEVAL]["cer"] == pytest.approx(0.05)
    assert table["proposal"]["card"] == PPOCR


def test_the_cheapest_within_the_noise_band_wins_over_the_best(db, tmp_path, pages, monkeypatch):
    _keep(PPOCR, pages, 2, 10)
    _keep(MEDIEVAL, pages, 2, 20)
    priced = {PPOCR: 5.0, MEDIEVAL: 1.0}
    real = bakeoff._cost
    monkeypatch.setattr(bakeoff, "_cost", lambda card, p, m, v: bakeoff._figure(priced[card.id], "estimate", "test")
                        if card.id in priced else real(card, p, m, v))
    table = bakeoff.step_table(db, tmp_path, "read-a-line")
    assert table["proposal"]["card"] == MEDIEVAL


def test_a_model_with_no_measurement_is_listed_with_why(db, tmp_path, pages):
    _keep(PPOCR, pages, 2, 10)
    evaluation.record_on_card(READER_IDS[MCCATMUS], "kraken", {
        "job_id": "j", "pages": [p.id for p in pages], "per_page": [], "speed": evaluation.speed(1, 2)})
    table = bakeoff.step_table(db, tmp_path, "read-a-line")
    row = next(r for r in table["rows"] if r["card"] == MCCATMUS)
    assert row["measured"] is False and row["cer"] is None and row["why"]
    assert table["proposal"]["card"] == PPOCR


def test_a_step_with_no_scorer_is_refused_naming_the_steps_that_have_one(db, tmp_path):
    with pytest.raises(bakeoff.BakeoffRefused, match="read-a-line"):
        bakeoff.step_table(db, tmp_path, "find-names-tag-words")


def test_a_model_evaluated_only_on_uncorrected_pages_is_not_a_row(db, tmp_path, pages, folder):  # noqa: F811
    plain = [_made_page(db, tmp_path, f"u{i}", folder) for i in range(2)]
    _keep(PPOCR, pages, 2, 10)
    _keep(MEDIEVAL, plain, 1, 10)
    table = bakeoff.step_table(db, tmp_path, "read-a-line")
    assert {r["card"] for r in table["rows"]} == {PPOCR}
