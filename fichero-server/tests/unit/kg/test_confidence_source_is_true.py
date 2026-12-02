"""`kg.confidence.source-is-true` and `kg.confidence.no-made-up-figure` (#6761)."""

from __future__ import annotations

import pytest

from fichero_server.models.knowledge import CONFIDENCE_SOURCES, KnowledgeClaim


def test_closed_vocabulary():
    assert CONFIDENCE_SOURCES == {"measured", "rule", "prior"}


@pytest.mark.parametrize("source", sorted(CONFIDENCE_SOURCES))
def test_a_true_source_keeps_its_figure(source):
    claim = KnowledgeClaim(text="x", confidence=0.9, confidence_source=source)
    assert claim.confidence == 0.9
    assert claim.confidence_source == source


@pytest.mark.parametrize("old", ["llm", "heuristic", "llm_logprob", "corroboration", "", None])
def test_an_old_or_missing_source_reads_as_unmeasured(old):
    claim = KnowledgeClaim(text="x", confidence=0.5, confidence_source=old)
    assert claim.confidence is None
    assert claim.confidence_source is None


def test_a_claim_with_no_figure_stores_none():
    claim = KnowledgeClaim(text="x")
    assert claim.confidence is None
    assert claim.confidence_source is None


def test_no_confidence_is_made_up_by_default():
    from fichero_server.models.knowledge import (
        AttributionStep,
        EvidentialDateRange,
        EvidentialPlace,
        SourceSupport,
    )

    assert KnowledgeClaim(text="x").confidence is None
    assert EvidentialDateRange.model_fields["confidence"].default is None
    assert EvidentialPlace.model_fields["confidence"].default is None
    assert AttributionStep.model_fields["confidence"].default is None
    assert SourceSupport.model_fields["support_confidence"].default is None
