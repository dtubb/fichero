"""Marks, read with their identification counts (`decipher.mark.before-sign`; #5329).

Writes go through the audited actions in `actions/identifications.py`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

import fichero_server.actions.identifications  # noqa: F401  (registers the actions)
from fichero_server.api.main import get_library_database
from fichero_server.db import Database
from fichero_server.models.identifications import CountingRule, Identification, Mark, counting_identification
from fichero_server.models.segments import Segment
from fichero_server.models.signs import DeclaredSign, SignList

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
    rule = db.get(CountingRule, "project") or CountingRule()
    by_mark: dict[str, list[Identification]] = {}
    for ident in db.all(Identification):
        by_mark.setdefault(ident.mark_id, []).append(ident)
    judged = {m: c for m, ids in by_mark.items() if (c := counting_identification(ids, rule)) is not None}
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


class CountingResponse(BaseModel):
    identification: Identification | None


@router.get("/{mark_id}/counting", response_model=CountingResponse)
def mark_counting(mark_id: str, db: Database = Depends(get_library_database)) -> CountingResponse:
    """The identification the project's rule counts for the mark, or none."""
    if db.get(Mark, mark_id) is None:
        raise HTTPException(status_code=404, detail=f"Mark not found: {mark_id}")
    rule = db.get(CountingRule, "project") or CountingRule()
    return CountingResponse(identification=counting_identification(db.query(Identification, mark_id=mark_id), rule))


class LineTextResponse(BaseModel):
    text: str
    #: The marks that counted, left to right.
    mark_ids: list[str]


#: What a non-sign value stands for in a derived text; `not-a-sign` adds nothing.
_VALUE_TEXT = {"unclear": "?", "damaged": "[\u2026]", "not-a-sign": ""}


def _sign_text(db: Database, ident: Identification) -> str:
    if ident.sign_id is not None:
        sign = db.get(DeclaredSign, ident.sign_id)
        if sign is not None:
            return chr(int(sign.code_point[2:], 16)) if sign.code_point else f"\u27e8{sign.name}\u27e9"
    elif ident.list_id is not None:
        lst = db.get(SignList, ident.list_id)
        entry = next((e for e in (lst.entries if lst else []) if e["number"] == ident.list_number), None)
        if entry is not None:
            cp = entry.get("code_point")
            return chr(int(cp[2:], 16)) if cp else f"\u27e8{entry['name']}\u27e9"
    return "?"


@router.get("/lines/{segment_id}/text", response_model=LineTextResponse)
def line_text(segment_id: str, db: Database = Depends(get_library_database)) -> LineTextResponse:
    """A line's text, worked out now from its marks' counting identifications (`decipher.text.derived-from-identifications`).

    Nothing is stored, so a changed identification reaches every reader of the text.
    """
    if db.get(Segment, segment_id) is None:
        raise HTTPException(status_code=404, detail=f"Segment not found: {segment_id}")
    rule = db.get(CountingRule, "project") or CountingRule()
    # ponytail: left to right by box; a line's own direction is not consulted yet.
    children = sorted(db.query(Segment, parent_segment_id=segment_id), key=lambda s: (s.bbox_x, s.id))
    parts: list[str] = []
    used: list[str] = []
    for child in children:
        for mark in db.query(Mark, segment_id=child.id):
            counted = counting_identification(db.query(Identification, mark_id=mark.id), rule)
            if counted is None:
                continue
            parts.append(_sign_text(db, counted) if counted.value == "sign" else _VALUE_TEXT[counted.value])
            used.append(mark.id)
    return LineTextResponse(text="".join(parts), mark_ids=used)
