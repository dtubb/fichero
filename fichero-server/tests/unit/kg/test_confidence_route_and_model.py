"""`kg.confidence.source-is-true` and `kg.confidence.no-made-up-figure` (#6761)."""

from __future__ import annotations

import pytest

from fichero_server.knowledge._common import CONFIDENCE_SOURCES
from fichero_server.models.knowledge import KnowledgeClaim


def test_closed_vocabulary():
    assert CONFIDENCE_SOURCES == ("measured", "rule", "prior")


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


def test_a_measured_claim_with_no_figure_is_not_unsure():
    from fichero_server.knowledge.readable import _unsure

    assert _unsure(KnowledgeClaim(text="x", confidence_source="measured")) is False


def test_a_patch_with_a_source_and_no_figure_is_refused():
    from pydantic import ValidationError

    from fichero_server.api.routes.claim.claims import ClaimPatchRequest

    with pytest.raises(ValidationError):
        ClaimPatchRequest(confidence_source="measured")


def test_clearing_the_source_of_a_figure_is_refused_and_clearing_the_figure_clears_the_source():
    import tempfile
    from pathlib import Path

    from fastapi import HTTPException

    from fichero_server.api.routes.claim.claims import ClaimPatchRequest, patch_claim_impl
    from fichero_server.db import Database

    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "t.fichero")
        claim = KnowledgeClaim(text="x", confidence=0.9, confidence_source="measured")
        db.save(claim)
        with pytest.raises(HTTPException) as err:
            patch_claim_impl(db, claim.id, ClaimPatchRequest(confidence_source=None))
        assert err.value.status_code == 422
        patched, _ = patch_claim_impl(db, claim.id, ClaimPatchRequest(confidence=None))
        assert patched.confidence is None and patched.confidence_source is None


@pytest.mark.parametrize("name", ["ClaimCreateRequest", "ClaimPatchRequest"])
def test_a_source_without_a_figure_is_refused_on_create_and_patch(name):
    from pydantic import ValidationError

    from fichero_server.api.routes.claim import claims

    cls = getattr(claims, name)
    base = {"text": "t", "source_document_id": "d"} if name == "ClaimCreateRequest" else {}
    with pytest.raises(ValidationError):
        cls(**base, confidence_source="measured")
    with pytest.raises(ValidationError):
        cls(**base, confidence=0.5)
