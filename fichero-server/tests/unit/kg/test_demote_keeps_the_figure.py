"""kg.confidence.decision-is-a-state (#6765).

A demote rule rejects the statement; the state is the decision, and the stored figure stays
what the maker measured.
"""

from __future__ import annotations

from fichero_server.models.knowledge import (
    ClaimCurationState,
    ClaimSuppressionRule,
    ClaimSuppressionRuleAction,
    KnowledgeClaim,
)
from fichero_server.workflows.tools._entity_writer import save_claim


def _rule(db):
    db.save(
        ClaimSuppressionRule(
            action=ClaimSuppressionRuleAction.demote,
            match_subject_name="Andagoya",
            match_predicate_verb="is",
            match_object_phrase="a place",
            reason="too generic",
        )
    )


def _save(db, confidence, origin):
    return save_claim(
        db,
        text="Andagoya is a place.",
        source_document_id="doc-demote",
        subject_canonical="Andagoya",
        predicate_verb="is",
        object_phrase="a place",
        confidence=confidence,
        confidence_origin=origin,
    )


def test_a_demoted_claim_is_rejected_and_keeps_its_figure(db):
    _rule(db)
    loaded = db.get(KnowledgeClaim, _save(db, 0.8, "measured"))
    assert loaded.curation_state == ClaimCurationState.rejected
    assert loaded.confidence == 0.8
    assert loaded.confidence_source == "measured"
    assert loaded.evidential_confidence == 0.8


def test_a_demoted_claim_with_no_figure_stays_without_one(db):
    _rule(db)
    loaded = db.get(KnowledgeClaim, _save(db, None, None))
    assert loaded.curation_state == ClaimCurationState.rejected
    assert loaded.confidence is None


def test_a_rerun_of_the_extraction_leaves_the_demoted_claim_rejected_and_single(db):
    _rule(db)
    first = _save(db, 0.8, "measured")
    again = _save(db, 0.8, "measured")
    assert again == first
    rows = db.query(KnowledgeClaim, subject_canonical="Andagoya")
    assert [r.id for r in rows] == [first]
    assert rows[0].curation_state == ClaimCurationState.rejected


def test_a_rerun_after_the_rule_fires_does_not_bring_back_a_live_claim(db):
    first = _save(db, 0.8, "measured")
    assert db.get(KnowledgeClaim, first).curation_state != ClaimCurationState.rejected
    _rule(db)
    claim = db.get(KnowledgeClaim, first)
    claim.curation_state = ClaimCurationState.rejected
    db.save(claim)
    again = _save(db, 0.8, "measured")
    rows = db.query(KnowledgeClaim, subject_canonical="Andagoya")
    assert again == first and len(rows) == 1
    assert rows[0].curation_state == ClaimCurationState.rejected
