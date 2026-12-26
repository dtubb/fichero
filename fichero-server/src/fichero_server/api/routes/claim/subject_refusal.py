"""The claim routes' refusal of a date or number as a subject (`kg.dates.never-a-subject-or-an-entity`), and of a patch
that leaves a statement's anchor empty. Lives apart from `claims.py` so that module stays under its size ratchet."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from fichero_server.knowledge.svo_quality import date_subject_refusal
from fichero_server.models.statement_anchors import empty_anchor_reason


def refuse_date_subject(*subjects: str | None) -> None:
    """422 when a claim's subject is a date or a bare number."""
    for subject in subjects:
        refusal = date_subject_refusal(subject)
        if refusal:
            raise HTTPException(status_code=422, detail=refusal)


def refuse_claim_patch(claim: Any, request: Any, data: dict[str, Any]) -> None:
    """422 when the patch names a date as the subject, or leaves one of the claim's anchors empty. The patch is set
    on the claim field by field, so the model's own check (`refuse_an_empty_anchor`) does not run there."""
    refuse_date_subject(data.get("subject_canonical"), data.get("svo_subject"))
    reason = empty_anchor_reason(claim.model_copy(update={k: getattr(request, k) for k in data}))
    if reason:
        raise HTTPException(status_code=422, detail=reason)
