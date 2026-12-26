"""kg.dates.never-a-subject-or-an-entity (#8482): a date or a bare number is never a claim's subject.

Every writer refuses it: `save_claim`, the claim create route and the claim edit route.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from fichero_server.api.routes.claim.claims import (
    ClaimCreateRequest,
    ClaimPatchRequest,
    create_claim_impl,
    patch_claim_impl,
)
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.workflows.tools._entity_writer import save_claim
from tests.unit.spacy_caches import _no_spacy_pipeline_carried_between_tests  # noqa: F401

BAD_SUBJECTS = ["1933", "2026", "42", "1933-07-23", "23 de julio de 1933"]


@pytest.mark.parametrize("subject", BAD_SUBJECTS)
def test_save_claim_refuses_a_date_or_number_subject(db, subject: str) -> None:
    with pytest.raises(ValueError, match="date"):
        save_claim(
            db, text=f"{subject}: records a petition.", source_document_id="",
            subject_canonical=subject, svo_subject=subject, predicate_verb="records", object_phrase="a petition",
        )
    assert db.query(KnowledgeClaim) == []


def test_save_claim_refuses_a_date_in_the_svo_subject_alone(db) -> None:
    with pytest.raises(ValueError, match="date"):
        save_claim(db, text="2026 signed a deed.", source_document_id="", svo_subject="2026",
                   predicate_verb="signed", object_phrase="a deed")


def test_save_claim_keeps_a_person_subject(db) -> None:
    claim_id = save_claim(
        db, text="Ana Ruiz signed a deed.", source_document_id="", subject_canonical="Ana Ruiz",
        predicate_verb="signed", object_phrase="a deed",
    )
    assert claim_id is not None


@pytest.mark.parametrize("subject", BAD_SUBJECTS)
def test_claim_create_route_refuses_a_date_subject(db, subject: str) -> None:
    request = ClaimCreateRequest(text=f"{subject}: records a petition.", subject_canonical=subject,
                                 predicate_verb="records", object_phrase="a petition")
    with pytest.raises(HTTPException) as refused:
        create_claim_impl(db, request)
    assert refused.value.status_code == 422
    assert db.query(KnowledgeClaim) == []


@pytest.mark.parametrize("subject", BAD_SUBJECTS)
def test_claim_edit_route_refuses_a_date_subject(db, subject: str) -> None:
    claim = KnowledgeClaim(text="Ana Ruiz signed a deed.", subject_canonical="Ana Ruiz", svo_subject="Ana Ruiz",
                           predicate_verb="signed", object_phrase="a deed")
    db.save(claim)
    with pytest.raises(HTTPException) as refused:
        patch_claim_impl(db, claim.id, ClaimPatchRequest(subject_canonical=subject))
    assert refused.value.status_code == 422
    assert db.get(KnowledgeClaim, claim.id).subject_canonical == "Ana Ruiz"
