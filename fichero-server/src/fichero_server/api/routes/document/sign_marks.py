"""Marks, read with their identification counts (`decipher.mark.before-sign`; #5329).

Writes go through the audited actions in `actions/identifications.py`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

import fichero_server.actions.identifications  # noqa: F401  (registers the actions)
from fichero_server.api.main import get_library_database
from fichero_server.db import Database
from fichero_server.models.identifications import Identification, Mark

router = APIRouter(prefix="/marks")


class MarkSummary(BaseModel):
    id: str
    segment_id: str


class MarksResponse(BaseModel):
    items: list[MarkSummary]
    total: int
    #: Marks nobody has identified: they are still counted, as marks.
    unidentified: int
    #: How many marks are unclear, damaged or not a sign (a mark's counting identification).
    value_counts: dict[str, int]


@router.get("", response_model=MarksResponse)
def list_marks(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_library_database),
) -> MarksResponse:
    rows = sorted(db.query_fields(Mark, ["id", "segment_id"]), key=lambda m: m.id)
    judged: dict[str, Identification] = {}
    for ident in sorted(db.all(Identification), key=lambda i: i.created_at):
        judged[ident.mark_id] = ident  # ponytail: the latest stands in until the counting rule (#5329)
    counts: dict[str, int] = {}
    for ident in judged.values():
        if ident.value != "sign":
            counts[ident.value] = counts.get(ident.value, 0) + 1
    return MarksResponse(
        total=len(rows), unidentified=sum(1 for m in rows if m.id not in judged), value_counts=counts,
        items=[MarkSummary(id=m.id, segment_id=m.segment_id) for m in rows[offset:offset + limit]],
    )


class IdentificationsResponse(BaseModel):
    items: list[Identification]


@router.get("/{mark_id}/identifications", response_model=IdentificationsResponse)
def mark_identifications(mark_id: str, db: Database = Depends(get_library_database)) -> IdentificationsResponse:
    """Every identification of the mark, oldest first, side by side."""
    if db.get(Mark, mark_id) is None:
        raise HTTPException(status_code=404, detail=f"Mark not found: {mark_id}")
    return IdentificationsResponse(items=sorted(db.query(Identification, mark_id=mark_id), key=lambda i: i.created_at))
