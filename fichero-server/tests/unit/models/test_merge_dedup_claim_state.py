"""Tests for merge_dedup_only's claim-suppression target-state logic
(#1810 / #1804 dedup gap).

`_claim_target_state` decides the curation state + confidence a claim gets when
a persisted suppression rule fires. The conservative contract: every action
rejects the claim and keeps the claim's own confidence: the state is the decision.
"""

from __future__ import annotations

from fichero_server.models.knowledge import ClaimCurationState, KnowledgeClaim
from fichero_server.workflows.tools.merge_dedup_only import (
    ClaimSuppressionRuleAction,
    _claim_target_state,
    _empty_summary,
)


def _claim(confidence: float) -> KnowledgeClaim:
    return KnowledgeClaim(text="subject relates object", confidence=confidence, confidence_source="measured")


def test_disable_rejects_but_preserves_confidence() -> None:
    state, confidence = _claim_target_state(_claim(0.9), ClaimSuppressionRuleAction.disable)
    assert state == ClaimCurationState.rejected
    assert confidence == 0.9


def test_demote_rejects_and_keeps_the_figure() -> None:
    state, confidence = _claim_target_state(_claim(0.9), ClaimSuppressionRuleAction.demote)
    assert state == ClaimCurationState.rejected
    assert confidence == 0.9


def test_demote_leaves_already_low_confidence_unchanged() -> None:
    _, confidence = _claim_target_state(_claim(0.1), ClaimSuppressionRuleAction.demote)
    assert confidence == 0.1


def test_prune_rejects_and_keeps_the_figure() -> None:
    state, confidence = _claim_target_state(_claim(0.95), ClaimSuppressionRuleAction.prune)
    assert state == ClaimCurationState.rejected
    assert confidence == 0.95


def test_a_claim_with_no_figure_stays_without_one() -> None:
    claim = KnowledgeClaim(text="subject relates object", confidence=None)
    for action in ClaimSuppressionRuleAction:
        assert _claim_target_state(claim, action) == (ClaimCurationState.rejected, None)


def test_empty_summary_is_all_zero_with_expected_keys() -> None:
    summary = _empty_summary()
    expected_keys = {
        "documents_scoped",
        "entities_examined",
        "entities_merged",
        "entities_reclassified",
        "entities_suppressed",
        "claims_examined",
        "claims_suppressed",
        "claims_pruned_trivial",
        "claim_merges",
        # #4415: a run reports what it declined to overwrite and why. These
        # belong in the empty summary too, so the shape does not depend on
        # whether any curated row happened to be in scope.
        "entities_curated_preserved",
        "claims_curated_preserved",
        "conflicts_recorded",
        "conflicts_cleared",
    }
    assert set(summary) == expected_keys
    assert all(value == 0 for value in summary.values())
