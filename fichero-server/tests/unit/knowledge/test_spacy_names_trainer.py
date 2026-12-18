"""`kg.teach.spacy-trained-on-this-mac` (#5536): the pages a person checked for names train a spaCy tagger as a job
on this Mac; it lands in the model store where a step can be pinned to it, with a card naming its set, base, seed
and scores; a set too small to teach it is refused in words."""
from __future__ import annotations

import json
import time

import pytest

from fichero_server.execution import jobs
from fichero_server.knowledge import spacy_ner
from fichero_server.llm import local_models
from fichero_server.training import spacy_names_local as trainer
from tests.unit.jobs.test_training_on_this_mac import mac  # noqa: F401  (fixture)
from tests.unit.knowledge.test_names_set_from_corrections import _entity, _folder, _page
from fichero_server.models.knowledge import EntityType

PEOPLE = ["Pedro Ruiz", "Ana Lopez", "Juan Soto", "Luis Vega", "Rosa Mena", "Inés Rey"]
TOWNS = ["Quibdó", "Lima", "Cusco", "Tunja", "Cali", "Popayán"]


def _twelve_pages(db):
    pages = []
    for i in range(12):
        who, town = PEOPLE[i % 6], TOWNS[(i * 5) % 6]
        text = f"{who} vive en {town} desde hace años y firmó el libro."
        page = _page(db, _folder(db, f"F{i}"), f"p{i}", text=text)
        _entity(db, who, EntityType.person, page, [(0, len(who))])
        start = text.index(town)
        _entity(db, town, EntityType.location, page, [(start, start + len(town))])
        pages.append(page)
    return pages


def test_a_set_too_small_is_refused_in_words(db):
    _twelve_pages(db)
    with pytest.raises(ValueError, match=r"has \d+ words to train on and a tagger needs at least 5000"):
        trainer.start(db, trainer.TrainNamesHereRequest(name="mine"), started_by="test")


def test_a_name_that_is_not_a_folder_name_is_refused(db):
    with pytest.raises(ValueError, match="cannot name a pipeline"):
        trainer.start(db, trainer.TrainNamesHereRequest(name="../x"), started_by="test")


def test_a_twelve_page_set_trains_on_cpu_and_lands_where_a_step_can_be_pinned(db, tmp_path, mac, monkeypatch):  # noqa: F811
    _twelve_pages(db)
    monkeypatch.setattr(trainer, "MIN_TRAIN_WORDS", 10)
    monkeypatch.setattr(local_models, "MODELS_BASE", tmp_path / "models")
    local_models.clear_spacy_pipelines()
    started = trainer.start(db, trainer.TrainNamesHereRequest(name="mine", max_passes=4, patience=2, seed=7),
                            started_by="test")
    job_id = started["job_id"]
    deadline = time.monotonic() + 120
    while jobs.read_job(db, job_id)["state"] not in ("done", "failed") and time.monotonic() < deadline:
        time.sleep(0.1)
    row = jobs.read_job(db, job_id)
    assert row["state"] == "done", row["reason"]

    stored = spacy_ner._stored_path("mine")
    assert stored is not None and stored.name == f"mine-{local_models.SPACY_PIPELINE_VERSION}"
    card = json.loads((stored / "card.json").read_text())
    assert card["base"] == "blank:xx" and card["seed"] == 7
    assert len(card["set_sha256"]) == 64 and card["set_pages"] == 12
    assert 0.0 <= card["scores"]["validation_f"] <= 1.0 and card["scores"]["labels"] == ["location", "person"]
    import spacy

    assert spacy.load(stored).get_pipe("ner").labels == ("location", "person")
