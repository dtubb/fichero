"""`POST /api/kg/predictions/{run_id}/apply` is a job-shaped action (`audit.every-mutating-route-uses-the-registry`, #4831).

Spec: docs/contributor_manual/specs/harness/audited-action-layer.md. The link model is a stand-in: what is pinned is
the audit row, the job row and that the links are written outside the action's transaction.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from fichero_server.api.routes.kg import predictions as routes
from fichero_server.models import ActionAudit
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeClaimLink, KnowledgePredictionRun


def _trained_run(db, tmp_path) -> KnowledgePredictionRun:
    first = KnowledgeClaim(text="a", source_document_id="d", entity_ids=[])
    second = KnowledgeClaim(text="b", source_document_id="d", entity_ids=[])
    db.save(first)
    db.save(second)
    run = KnowledgePredictionRun(model_type="transe", status="trained", model_path=str(tmp_path))
    db.save(run)
    return run


def _stand_in_model(db, monkeypatch, seen: list) -> None:
    import pykeen.models
    import pykeen.predict

    def predict_target(model, *, head, relation, targets, triples_factory):
        row = next(row for row in db.all(ActionAudit) if row.action_name == "kg.predictions.apply")
        seen.append(db.execute_fetchone("SELECT state, kind FROM jobs WHERE id = ?", [row.after["job_id"]]))
        rows = [SimpleNamespace(tail_label=target, score=0.9) for target in targets]
        return SimpleNamespace(df=SimpleNamespace(itertuples=lambda index: iter(rows)))

    model = SimpleNamespace(triples_factory=SimpleNamespace(relation_to_id={"claim_supports": 0}))
    monkeypatch.setattr(routes, "_ensure_pykeen_compat", lambda: None)
    monkeypatch.setattr(pykeen.models.Model, "load_directory", classmethod(lambda cls, path: model), raising=False)
    monkeypatch.setattr(pykeen.predict, "predict_target", predict_target)


def test_applying_a_run_is_a_job_whose_start_is_one_audit_row(db, tmp_path, monkeypatch):
    run = _trained_run(db, tmp_path)
    seen: list = []
    _stand_in_model(db, monkeypatch, seen)

    answered = routes.apply_prediction_run.__wrapped__(run.id, min_confidence=0.7, max_links=10, db=db, actor="alice")

    assert answered.applied == 1 and len(db.all(KnowledgeClaimLink)) == 1
    rows = [row for row in db.all(ActionAudit) if row.action_name == "kg.predictions.apply"]
    assert len(rows) == 1 and rows[0].actor == "alice"
    assert rows[0].after["request"] == {"run_id": run.id, "min_confidence": 0.7, "max_links": 10}
    assert seen and set(seen) == {("running", "link-predictions-apply")}
    assert db.execute_fetchone("SELECT state FROM jobs WHERE id = ?", [rows[0].after["job_id"]]) == ("done",)


def test_an_unknown_run_is_404_and_starts_no_job(db, monkeypatch):
    monkeypatch.setattr(routes, "_ensure_pykeen_compat", lambda: None)

    with pytest.raises(HTTPException) as refused:
        routes.apply_prediction_run.__wrapped__("missing", min_confidence=0.7, max_links=10, db=db, actor="alice")

    assert refused.value.status_code == 404
    assert not [row for row in db.all(ActionAudit) if row.action_name == "kg.predictions.apply"]
