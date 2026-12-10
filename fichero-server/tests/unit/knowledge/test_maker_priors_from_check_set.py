"""kg.confidence.calibrated-on-the-check-set (#6763): the measured share of positive decisions per maker and kind, and
the score-to-probability fit with its reliability table."""
from __future__ import annotations

import pytest

import fichero_server.api.routes.kg.review  # noqa: F401  (registers review.*)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.knowledge.decision_labels import calibrated, fit_calibration
from fichero_server.models.knowledge import EntityType, KnowledgeEntity

PERSON = ActionContext(actor="human")


def _decide(db, method, score, accept):
    from fichero_server.models.knowledge import EntityMatchCandidate, PendingMatchMethod

    left, right = (KnowledgeEntity(canonical_name=n, entity_type=EntityType.person) for n in ("L", "R"))
    db.save(left)
    db.save(right)
    row = EntityMatchCandidate(survivor_entity_id=left.id, candidate_entity_id=right.id, score=score,
                               method=PendingMatchMethod(method))
    db.save(row)
    registry.invoke(db, "review.accept" if accept else "review.reject", {"pair_id": row.id}, PERSON)


def test_the_prior_is_the_share_accepted_per_method(client, db):
    for i in range(4):
        _decide(db, "splink", 0.9, accept=i < 3)
    _decide(db, "embedding_cosine", 0.8, accept=False)
    items = client.get("/api/kg/review/labels?priors=true").json()["items"]
    assert items == [
        {"kind": "pair", "maker": "embedding_cosine", "category": "embedding_cosine", "labelled": 1, "positive": 0,
         "prior": 0.0},
        {"kind": "pair", "maker": "splink", "category": "splink", "labelled": 4, "positive": 3, "prior": 0.75},
    ]


def test_no_decisions_give_no_prior(client, db):
    assert client.get("/api/kg/review/labels?priors=true").json()["items"] == []


def test_fit_needs_fifty_scored_rows():
    assert fit_calibration([(0.5, True)] * 49) is None
    assert fit_calibration([(i / 50, i % 2 == 0) for i in range(50)]) is not None


def test_fit_is_monotone_and_reports_its_reliability_table():
    # 100 rows: score .1 is right 20% of the time, .5 50%, .9 90%.
    rows = ([(0.1, i < 4) for i in range(20)] + [(0.5, i < 10) for i in range(20)] + [(0.9, i < 18) for i in range(20)]
            + [(0.3, i < 2) for i in range(20)] + [(0.7, i < 16) for i in range(20)])
    fit = fit_calibration(rows)
    probs = [p for _, p in fit["steps"]]
    assert probs == sorted(probs)
    assert calibrated(fit, 0.9) == pytest.approx(0.9)
    assert calibrated(fit, 0.0) == fit["steps"][0][1]
    assert len(fit["reliability"]) == 10 and sum(b["count"] for b in fit["reliability"]) == 100
    assert 0.0 <= fit["ece"] <= 1.0
    assert fit["reliability"][5]["share_positive"] == 0.5


def test_fit_pools_a_score_that_is_wrong_the_other_way():
    # higher scores right less often: the fit is flat, not decreasing.
    rows = [(0.2, i < 15) for i in range(30)] + [(0.8, i < 5) for i in range(30)]
    fit = fit_calibration(rows)
    assert [p for _, p in fit["steps"]] == [0.3333333333333333]
