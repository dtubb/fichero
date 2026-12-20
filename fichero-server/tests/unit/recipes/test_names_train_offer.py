"""`training.propose.names-tagger`, `training.propose.greyed-until-enough` (#8125): the names step's offer starts the
spaCy tagger on this Mac once enough pages are checked for names, and says in words what is missing until then."""
from __future__ import annotations

from fichero_server.recipes.train_offers import counted, due_starts, train_offers
from fichero_server.training import spacy_names_local as trainer
from tests.unit.knowledge.test_spacy_names_trainer import _twelve_pages

RECIPE = {"steps": [{"id": "names", "job": "find-names-tag-words"}]}
NONE = {"pages": [], "unmarked": 0, "region_pages": 0, "names_refusal": None}
LOCAL = {"mode": "here", "why": "test"}


def _names(counts):
    (offer,) = train_offers(RECIPE, counts, stays_local=True, setting=LOCAL)
    return offer


def test_eligible_pages_enable_local_training():
    offer = _names(NONE)
    (way,) = offer["ways"]
    assert way["available"] and [(t["place"], t["starts"], t["params"]) for t in way["targets"]] == [
        ("this-mac", "training.start_names_here", {"name": "names"})]
    assert offer["readiness"]["ready"] is True
    assert due_starts([offer]) == [("training.start_names_here", {"name": "names"})]


def test_missing_validation_explains_the_refusal():
    refusal = "the names set has no validation page with a name on it, so training would have no score to stop on"
    offer = _names({**NONE, "names_refusal": refusal})
    assert offer["readiness"] == {"ready": False, "sentence": refusal}
    assert due_starts([offer]) == []


def test_counted_takes_the_refusal_from_the_trainer_itself(db, monkeypatch):
    _twelve_pages(db)  # 12 checked pages: too few words for the real minimum
    assert "at least 5000" in counted(db)["names_refusal"]
    monkeypatch.setattr(trainer, "MIN_TRAIN_WORDS", 10)
    assert counted(db)["names_refusal"] is None
