"""The sources' own words (`terms.vocabulary.table-of-any-set`, `terms.concordance.every-occurrence-in-its-line`, #7017).

Read-only. Both routes read the counting reading of `kind` (at `level`) of every line under `folder_id` (the whole project
when empty) and answer with counts and lines only: `fichero_server.terms` holds the counting.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from fichero_server.api.library_header import require_library_path
from fichero_server.api.main import assert_library_reads_every, documents_under, get_library_database
from fichero_server.core.off_loop import off_loop
from fichero_server.db import Database

router = APIRouter(prefix="/terms", tags=["terms"])


class TermLines(BaseModel):
    """The query that returns the lines a count counts: the term's concordance."""

    term: str


class VocabularyTerm(BaseModel):
    term: str
    count: int
    rate_per_thousand: float
    documents: int
    first_jdn: int | None = None
    last_jdn: int | None = None
    unevenness: float | None = None
    forms: list[str]
    lines: TermLines


class VocabularyResponse(BaseModel):
    kind: str
    level: str | None = None
    words_read: int
    lines_read: int
    term_count: int
    terms: list[VocabularyTerm]
    waits_for: list[str]


class ConcordanceRow(BaseModel):
    segment_id: str
    document_id: str
    page_id: str | None = None
    date_jdn: int | None = None
    left: list[str]
    term: str
    right: list[str]
    position: int
    order: int


class ConcordanceResponse(BaseModel):
    kind: str
    level: str | None = None
    term: str
    window: int
    count: int
    rows: list[ConcordanceRow]
    waits_for: list[str]


def _lines(db: Database, http: Request, library_path: str, folder_id: str, kind: str, level: str | None) -> list[Any]:
    from fichero_server.search import terms

    if folder_id:
        scope = documents_under(db, folder_id)
        if not scope:
            raise HTTPException(status_code=404, detail=f"{folder_id} is not a live document of this project")
    else:
        scope = documents_under(db, None)
    assert_library_reads_every(http, library_path, [folder_id or None], lambda: scope)
    return terms.lines_of(db, scope, kind=kind, level=level)


@router.get("/vocabulary", response_model=VocabularyResponse, operation_id="terms_vocabulary")
@off_loop
def vocabulary(
    http: Request,
    folder_id: str = Query("", description="the set: a folder and everything under it; empty is the whole project"),
    kind: str = Query("transcription", description="which reading is counted"),
    level: str | None = Query(None, description="at which level of that reading"),
    sort: str = Query("count", description="count, rate, documents, first, last, unevenness or term"),
    descending: bool = True,
    min_count: int = Query(1, ge=1),
    limit: int | None = Query(None, ge=1, le=100000),
    db: Database = Depends(get_library_database),
    library_path: str = Depends(require_library_path),
) -> VocabularyResponse:
    """Every term the set's sources use: count, rate per thousand words read, documents, first and last attestation."""
    from fichero_server.search import terms

    lines = _lines(db, http, library_path, folder_id, kind, level)
    try:
        body = terms.vocabulary(lines, sort=sort, descending=descending, min_count=min_count, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return VocabularyResponse(kind=kind, level=level, **body)


@router.get("/concordance", response_model=ConcordanceResponse, operation_id="terms_concordance")
@off_loop
def concordance(
    http: Request,
    term: str = Query(..., min_length=1),
    folder_id: str = Query(""),
    kind: str = Query("transcription"),
    level: str | None = Query(None),
    window: int = Query(6, ge=0, le=50, description="words kept each side of the term"),
    sort: str = Query("order", description="left, right, date or order"),
    descending: bool = False,
    limit: int | None = Query(None, ge=1, le=100000, description="rows returned; `count` stays the total"),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_library_database),
    library_path: str = Depends(require_library_path),
) -> ConcordanceResponse:
    """Every occurrence of a term in its line, the term centred; each row names its line and page."""
    from fichero_server.search import terms

    lines = _lines(db, http, library_path, folder_id, kind, level)
    try:
        body = terms.concordance(lines, term, window=window, sort=sort, descending=descending)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    body["rows"] = body["rows"][offset:offset + limit] if limit else body["rows"][offset:]
    return ConcordanceResponse(kind=kind, level=level, **body)
