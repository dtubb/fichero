"""Coverage for PyKEEN training and stored-prediction routes."""

from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import ActionContext
from fichero_server.actions.undo import undo_set
from fichero_server.api.routes.kg import pykeen as routes
from fichero_server.knowledge import prediction_verdict
from fichero_server.knowledge.pykeen_inference import (
    PredictionResult, PredictionType, PyKEENInference, StoredPrediction, TrainingResult, TrainingStatus,
)
from fichero_server.models import ActionAudit


def _prediction() -> StoredPrediction:
    return StoredPrediction(
        prediction_id="prediction-1",
        model_id="model-1",
        created_at="2026-01-01T00:00:00",
        prediction_type=PredictionType.tail_prediction,
        predictions=[
            PredictionResult(rank=1, score=0.9, entity_id="entity-2", entity_name="Target", confidence=0.9)
        ],
    )


class FakeInference:
    def __init__(self):
        self.prediction = _prediction()
        self.stored = []

    def get_training_jobs(self):
        return [TrainingResult(
            model_id="model-1", status=TrainingStatus.completed, model_type="TransE",
            epochs_completed=2, training_time_ms=3.0, entity_count=2,
            relation_count=1, triple_count=1,
        )]

    def get_training_job(self, model_id):
        return self.get_training_jobs()[0] if model_id == "model-1" else None

    def list_predictions(self, *, model_id=None, verified=None):
        assert model_id == "model-1"
        assert verified is True
        return [self.prediction]

    def get_prediction(self, prediction_id):
        return self.prediction if prediction_id == self.prediction.prediction_id else None

    def delete_model(self, model_id):
        return model_id == "model-1"

    def store_prediction(self, prediction):
        self.stored.append(prediction)


def test_training_job_list_and_lookup(monkeypatch):
    inference = FakeInference()
    monkeypatch.setattr(routes, "get_inference", lambda: inference)

    listed = asyncio.run(routes.list_training_jobs())
    found = asyncio.run(routes.get_training_job("model-1"))

    assert listed.count == 1
    assert listed.items[0].model_id == "model-1"
    assert found.status is TrainingStatus.completed


def test_training_job_lookup_raises_for_unknown_model(monkeypatch):
    monkeypatch.setattr(routes, "get_inference", lambda: FakeInference())

    with pytest.raises(HTTPException) as caught:
        asyncio.run(routes.get_training_job("missing"))

    assert caught.value.status_code == 404


def test_stored_prediction_list_and_verify(monkeypatch):
    inference = FakeInference()
    monkeypatch.setattr(routes, "get_inference", lambda: inference)

    listed = asyncio.run(routes.list_stored_predictions(model_id="model-1", verified=True))

    assert listed.count == 1


def _verify(db, prediction_id: str, verified: bool, notes: str | None, actor: str = "alice"):
    return asyncio.run(routes.verify_prediction(
        prediction_id, routes.VerifyPredictionRequest(verified=verified, notes=notes), db=db, actor=actor))


def test_a_verdict_on_a_stored_prediction_writes_one_audit_row_that_holds_it(db, monkeypatch):
    """audit.every-mutating-route-uses-the-registry (#4831): the verdict and notes are on the ActionAudit row, with the actor."""
    inference = PyKEENInference()
    inference.store_prediction(_prediction())
    monkeypatch.setattr(prediction_verdict, "get_inference", lambda: inference)
    before = len(db.all(ActionAudit))

    answered = _verify(db, "prediction-1", True, "reviewed")

    assert (answered.verified, answered.notes) == (True, "reviewed")
    rows = [row for row in db.all(ActionAudit) if row.action_name == "pykeen.verify_prediction"]
    assert len(db.all(ActionAudit)) == before + 1 and len(rows) == 1
    assert rows[0].actor == "alice"
    assert rows[0].target_ids == ["prediction-1"]
    assert (rows[0].before["verified"], rows[0].before["notes"]) == (None, None)
    assert (rows[0].after["verified"], rows[0].after["notes"]) == (True, "reviewed")


def test_undoing_a_verdict_puts_the_earlier_verdict_and_notes_back(db, monkeypatch):
    inference = PyKEENInference()
    inference.store_prediction(_prediction())
    monkeypatch.setattr(prediction_verdict, "get_inference", lambda: inference)
    _verify(db, "prediction-1", True, "reviewed")
    _verify(db, "prediction-1", False, None)  # no notes: the earlier notes stay, as the route always did
    second = max((row for row in db.all(ActionAudit) if row.action_name == "pykeen.verify_prediction"), key=lambda row: row.created_at)
    assert (inference.get_prediction("prediction-1").verified, inference.get_prediction("prediction-1").notes) == (False, "reviewed")

    undo_set(db, [second.id], ActionContext(actor="alice", library_path="/lib/test.fichero", is_bootstrap=True))

    assert inference.get_prediction("prediction-1").verified is True
    assert inference.get_prediction("prediction-1").notes == "reviewed"


def test_a_verdict_on_an_unknown_prediction_is_404_and_writes_no_row(db, monkeypatch):
    monkeypatch.setattr(prediction_verdict, "get_inference", lambda: PyKEENInference())
    before = len(db.all(ActionAudit))

    with pytest.raises(HTTPException) as caught:
        _verify(db, "missing", True, None)

    assert caught.value.status_code == 404
    assert len(db.all(ActionAudit)) == before


def test_delete_model_and_missing_prediction_errors(monkeypatch):
    monkeypatch.setattr(routes, "get_inference", lambda: FakeInference())

    deleted = asyncio.run(routes.delete_trained_model("model-1"))
    assert deleted.model_dump() == {"deleted": True, "model_id": "model-1"}

    with pytest.raises(HTTPException) as caught:
        asyncio.run(routes.delete_trained_model("missing"))
    assert caught.value.status_code == 404

    with pytest.raises(HTTPException) as caught:
        asyncio.run(routes.get_stored_prediction("missing"))
    assert caught.value.status_code == 404


def test_training_is_a_job_whose_start_is_one_audit_row(db, monkeypatch):
    """audit.every-mutating-route-uses-the-registry (#4831): the action records the start and the job id; the
    training runs after that row is written, on a job row that is running, and the row ends done."""
    seen = []

    def fake_train(db, *, model_name, embedding_dim, num_epochs):
        row = next(row for row in db.all(ActionAudit) if row.action_name == "pykeen.train")
        seen.append(db.execute_fetchone("SELECT state, kind FROM jobs WHERE id = ?", [row.after["job_id"]]))
        return {"triples": 3, "entities": 2, "relations": 1, "model": model_name, "path": "/m", "trained": True}

    monkeypatch.setattr("fichero_server.knowledge.pykeen_predictor.train_model", fake_train)

    answered = asyncio.run(routes.train(model="TransE", embedding_dim=16, num_epochs=2, db=db, actor="alice"))

    assert answered.trained is True and answered.triples == 3
    rows = [row for row in db.all(ActionAudit) if row.action_name == "pykeen.train"]
    assert len(rows) == 1 and rows[0].actor == "alice"
    assert rows[0].after["request"] == {"model": "TransE", "embedding_dim": 16, "num_epochs": 2}
    assert seen == [("running", "link-model-train")]
    assert db.execute_fetchone("SELECT state FROM jobs WHERE id = ?", [rows[0].after["job_id"]]) == ("done",)
