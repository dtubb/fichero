"""The claim routes' refusal of a date or number as a subject (`kg.dates.never-a-subject-or-an-entity`). Lives apart
from `claims.py` so that module stays under its size ratchet."""

from __future__ import annotations

from fastapi import HTTPException

from fichero_server.knowledge.svo_quality import date_subject_refusal


def refuse_date_subject(*subjects: str | None) -> None:
    """422 when a claim's subject is a date or a bare number."""
    for subject in subjects:
        refusal = date_subject_refusal(subject)
        if refusal:
            raise HTTPException(status_code=422, detail=refusal)
