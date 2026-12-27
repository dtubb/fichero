"""Marks, read with their identification counts (`decipher.mark.before-sign`; #5329).

Writes go through the audited actions in `actions/identifications.py`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

import fichero_server.actions.identifications  # noqa: F401  (registers the actions)
from fichero_server.api.main import get_library_database
from fichero_server.db import Database
from fichero_server.models.identifications import Mark

router = APIRouter(prefix="/marks")


class MarkSummary(BaseModel):
    id: str
    segment_id: str


class MarksResponse(BaseModel):
    items: list[MarkSummary]
    total: int
    #: Marks nobody has identified: they are still counted, as marks.
    unidentified: int


@router.get("", response_model=MarksResponse)
def list_marks(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_library_database),
) -> MarksResponse:
    rows = sorted(db.query_fields(Mark, ["id", "segment_id"]), key=lambda m: m.id)
    return MarksResponse(
        total=len(rows), unidentified=len(rows),
        items=[MarkSummary(id=m.id, segment_id=m.segment_id) for m in rows[offset:offset + limit]],
    )
