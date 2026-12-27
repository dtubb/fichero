"""Marks, read with their identification counts (`decipher.mark.before-sign`; #5329).

Writes go through the audited actions in `actions/identifications.py`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

import fichero_server.actions.identifications  # noqa: F401  (registers the actions)
from fichero_server.api.auth import request_actor
from fichero_server.api.main import get_library_database
from fichero_server.db import Database
from fichero_server.models.identifications import (
    AnnotationCampaign,
    CountingRule,
    Identification,
    Mark,
    counting_identification,
)
from fichero_server.models.segments import Segment
from fichero_server.models.signs import DeclaredSign, SignList

router = APIRouter(prefix="/marks")
campaigns_router = APIRouter(prefix="/campaigns")


def _blind_pages(db: Database, actor: str) -> set[str]:
    """Pages where `actor` must not see others' identifications: an open blind campaign they have not finished.

    The lead and anyone not assigned are not annotators, so they see everything (`decipher.campaign.blind`).
    """
    pages: set[str] = set()
    for campaign in db.query(AnnotationCampaign, blind=True):
        if campaign.closed_at is None and actor in campaign.assignments and actor not in campaign.finished:
            pages.update(campaign.assignments[actor])
    return pages


def _visible(db: Database, actor: str, mark: Mark, idents: list[Identification], blind: set[str]) -> list[Identification]:
    if not blind:
        return idents
    segment = db.get(Segment, mark.segment_id)
    if segment is None or segment.document_id not in blind:
        return idents
    return [i for i in idents if i.maker == actor]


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
    actor: str = Depends(request_actor),
) -> MarksResponse:
    rows = sorted(db.query_fields(Mark, ["id", "segment_id"]), key=lambda m: m.id)
    rule = db.get(CountingRule, "project") or CountingRule()
    by_mark: dict[str, list[Identification]] = {}
    for ident in db.all(Identification):
        by_mark.setdefault(ident.mark_id, []).append(ident)
    blind = _blind_pages(db, actor)
    marks = {m.id: m for m in rows}
    judged = {
        m: c for m, ids in by_mark.items()
        if m in marks and (c := counting_identification(_visible(db, actor, marks[m], ids, blind), rule)) is not None
    }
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
def mark_identifications(
    mark_id: str, db: Database = Depends(get_library_database), actor: str = Depends(request_actor),
) -> IdentificationsResponse:
    """Every identification of the mark, oldest first, side by side (less what a blind campaign withholds)."""
    mark = db.get(Mark, mark_id)
    if mark is None:
        raise HTTPException(status_code=404, detail=f"Mark not found: {mark_id}")
    seen = _visible(db, actor, mark, db.query(Identification, mark_id=mark_id), _blind_pages(db, actor))
    return IdentificationsResponse(items=sorted(seen, key=lambda i: i.created_at))


class CountingResponse(BaseModel):
    identification: Identification | None


@router.get("/{mark_id}/counting", response_model=CountingResponse)
def mark_counting(
    mark_id: str, db: Database = Depends(get_library_database), actor: str = Depends(request_actor),
) -> CountingResponse:
    """The identification the project's rule counts for the mark, or none."""
    mark = db.get(Mark, mark_id)
    if mark is None:
        raise HTTPException(status_code=404, detail=f"Mark not found: {mark_id}")
    rule = db.get(CountingRule, "project") or CountingRule()
    seen = _visible(db, actor, mark, db.query(Identification, mark_id=mark_id), _blind_pages(db, actor))
    return CountingResponse(identification=counting_identification(seen, rule))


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
def line_text(
    segment_id: str, db: Database = Depends(get_library_database), actor: str = Depends(request_actor),
) -> LineTextResponse:
    """A line's text, worked out now from its marks' counting identifications (`decipher.text.derived-from-identifications`).

    Nothing is stored, so a changed identification reaches every reader of the text.
    """
    if db.get(Segment, segment_id) is None:
        raise HTTPException(status_code=404, detail=f"Segment not found: {segment_id}")
    rule = db.get(CountingRule, "project") or CountingRule()
    # ponytail: left to right by box; a line's own direction is not consulted yet.
    children = sorted(db.query(Segment, parent_segment_id=segment_id), key=lambda s: (s.bbox_x, s.id))
    blind = _blind_pages(db, actor)
    parts: list[str] = []
    used: list[str] = []
    for child in children:
        for mark in db.query(Mark, segment_id=child.id):
            counted = counting_identification(_visible(db, actor, mark, db.query(Identification, mark_id=mark.id), blind), rule)
            if counted is None:
                continue
            parts.append(_sign_text(db, counted) if counted.value == "sign" else _VALUE_TEXT[counted.value])
            used.append(mark.id)
    return LineTextResponse(text="".join(parts), mark_ids=used)


class AgreementCount(BaseModel):
    compared: int = 0
    agreed: int = 0


class DisputedSign(BaseModel):
    sign: str
    disputed: int


class AgreementResponse(BaseModel):
    pages: dict[str, AgreementCount]
    annotators: dict[str, AgreementCount]
    #: Signs named in a disagreement, the most-disputed first.
    most_disputed: list[DisputedSign]


def _key(ident: Identification) -> str:
    if ident.value != "sign":
        return ident.value
    return f"sign:{ident.sign_id}" if ident.sign_id else f"{ident.list_id}:{ident.list_number}"


@campaigns_router.get("/{campaign_id}/agreement", response_model=AgreementResponse)
def campaign_agreement(
    campaign_id: str, db: Database = Depends(get_library_database), actor: str = Depends(request_actor),
) -> AgreementResponse:
    """How far the annotators agree, per page, annotator and sign (`decipher.campaign.agreement`). The lead's to read.

    A mark is compared when two or more annotators judged it; each annotator's newest identification counts.
    It agrees when they all name the same thing.
    """
    campaign = db.get(AnnotationCampaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail=f"Campaign not found: {campaign_id}")
    if actor != campaign.created_by:
        raise HTTPException(status_code=403, detail="only the campaign's lead reads its agreement")
    pages: dict[str, AgreementCount] = {}
    annotators: dict[str, AgreementCount] = {}
    disputed: dict[str, int] = {}
    for page in {p for ps in campaign.assignments.values() for p in ps}:
        annotating = [a for a, ps in campaign.assignments.items() if page in ps]
        for seg in db.query_fields(Segment, ["id"], document_id=page):
            for mark in db.query(Mark, segment_id=seg.id):
                newest: dict[str, Identification] = {}
                for ident in sorted(db.query(Identification, mark_id=mark.id), key=lambda i: i.created_at):
                    if ident.maker in annotating and ident.campaign_id is None:
                        newest[ident.maker] = ident
                if len(newest) < 2:
                    continue
                keys = {_key(i) for i in newest.values()}
                agreed = len(keys) == 1
                for count in (pages.setdefault(page, AgreementCount()), *(annotators.setdefault(a, AgreementCount()) for a in newest)):
                    count.compared += 1
                    count.agreed += agreed
                if not agreed:
                    for key in keys:
                        disputed[key] = disputed.get(key, 0) + 1
    ranked = sorted(disputed.items(), key=lambda kv: (-kv[1], kv[0]))
    return AgreementResponse(pages=pages, annotators=annotators,
                             most_disputed=[DisputedSign(sign=k, disputed=n) for k, n in ranked])
