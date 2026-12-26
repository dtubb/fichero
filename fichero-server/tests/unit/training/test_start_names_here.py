"""`kg.teach.spacy-trained-on-this-mac` (#8125): `training.start_names_here` is an audited action, as
`training.start_regions_here` is: invoked through the registry it queues one `train-names-on-this-mac` job; a set
too small to teach the tagger queues none and says why."""
from __future__ import annotations

import pytest

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.execution import jobs
from fichero_server.training import spacy_names_local as trainer
from tests.unit.knowledge.test_spacy_names_trainer import _twelve_pages


def _count(db) -> int:
    jobs.read_job(db, "none")  # makes sure the jobs table exists
    return db.execute_fetchone("SELECT COUNT(*) FROM jobs WHERE kind = ?", [trainer.KIND], committed=True)[0]


def test_the_action_queues_one_names_job(db, monkeypatch):
    _twelve_pages(db)
    monkeypatch.setattr(trainer, "MIN_TRAIN_WORDS", 10)
    result = registry.invoke(db, "training.start_names_here", {"name": "mine"}, ActionContext(actor="ui"))
    assert _count(db) == 1
    assert jobs.read_job(db, result.result["job_id"])["kind"] == trainer.KIND


def test_a_set_too_small_queues_no_job(db):
    _twelve_pages(db)
    with pytest.raises(ValueError, match="needs at least 5000"):
        registry.invoke(db, "training.start_names_here", {"name": "mine"}, ActionContext(actor="ui"))
    assert _count(db) == 0
