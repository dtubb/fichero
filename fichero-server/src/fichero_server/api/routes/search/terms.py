"""The sources' own words (`terms.vocabulary.table-of-any-set`, `terms.concordance.every-occurrence-in-its-line`, #7017).

Read-only. Both routes read the counting reading of `kind` (at `level`) of every line under `folder_id` (the whole project
when empty) and answer with counts and lines only: `fichero_server.terms` holds the counting.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from fichero_server.api.errors import ErrorDetail
from fichero_server.api.library_header import require_library_path
from fichero_server.api.main import assert_library_reads_every, documents_under, get_library_database
from fichero_server.core.off_loop import off_loop
from fichero_server.db import Database
from fichero_server.search import term_forms  # noqa: F401  (registers terms.forms.accept and terms.forms.cut)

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
    too_unsure_to_count: int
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
    too_unsure_to_count: int
    rows: list[ConcordanceRow]
    waits_for: list[str]


def _lines_of(db: Any, document_ids: list[str], *, kind: str = "transcription", level: str | None = None) -> list[Any]:
    """The lines of each document's working pass that have a counting reading of `kind` (at `level`), in document order and
    each page's reading order, with that reading's text. A line with none is not here: it is a page "not read" to the
    count, never an empty string."""
    from fichero_server.api.routes.document.segment_readings import (
        put_bands, say_who_read, counting_readings, ordered_lines, working_pass,
    )
    from fichero_server.models import Document
    from fichero_server.search.terms import Line, unsure_places

    documents = {d.id: d for d in db.query_in(Document, "id", sorted(document_ids))}
    per_document: list[tuple[str, list[Any], dict[str, Any]]] = []
    for document_id in sorted(documents, key=lambda i: (documents[i].sequence or 0, documents[i].name, i)):
        pass_id = working_pass(db, document_id).pass_id
        if not pass_id:
            continue
        rows = ordered_lines(db, pass_id)
        per_document.append((document_id, rows, counting_readings(db, rows, kind, level)))
    every_reading = [r for _, _, texts in per_document for r in texts.values()]
    say_who_read(db, every_reading)
    put_bands(every_reading)
    out: list[Line] = []
    order = 0
    for document_id, rows, texts in per_document:
        for row in rows:
            if row.id in texts:
                out.append(Line(row.id, document_id, row.anchor.page_id, texts[row.id].content,
                                documents[document_id].date_jdn, order, unsure_places(texts[row.id].bands)))
                order += 1
    return out


def _lines(db: Database, http: Request, library_path: str, folder_id: str, kind: str, level: str | None) -> list[Any]:
    if folder_id:
        scope = documents_under(db, folder_id)
        if not scope:
            raise HTTPException(status_code=404, detail=f"{folder_id} is not a live document of this project")
    else:
        scope = documents_under(db, None)
    assert_library_reads_every(http, library_path, [folder_id or None], lambda: scope)
    return _lines_of(db, scope, kind=kind, level=level)


@router.get("/vocabulary", response_model=VocabularyResponse, operation_id="terms_vocabulary",
            responses={404: {"model": ErrorDetail, "description": "The folder is not a live document of this project."}})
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
        body = terms.vocabulary(lines, sort=sort, descending=descending, min_count=min_count, limit=limit,
                                grouped=term_forms.head_of(db))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return VocabularyResponse(kind=kind, level=level, **body)


@router.get("/concordance", response_model=ConcordanceResponse, operation_id="terms_concordance",
            responses={404: {"model": ErrorDetail, "description": "The folder is not a live document of this project."}})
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
        body = terms.concordance(lines, term, window=window, sort=sort, descending=descending,
                                 grouped=term_forms.head_of(db))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    body["rows"] = body["rows"][offset:offset + limit] if limit else body["rows"][offset:]
    return ConcordanceResponse(kind=kind, level=level, **body)


class WhenPeriod(BaseModel):
    period: int
    state: str
    documents: int
    words_read: int
    words_unsure: int
    count: int | None = None
    rate_per_thousand: float | None = None
    lines: TermLines


class WhenAndWhereResponse(BaseModel):
    kind: str
    level: str | None = None
    term: str
    periods: list[WhenPeriod]
    undated_documents: int
    waits_for: dict[str, str]


@router.get("/when-and-where", response_model=WhenAndWhereResponse, operation_id="terms_when_and_where")
@off_loop
def when_and_where(
    http: Request,
    term: str = Query(..., min_length=1),
    folder_id: str = Query(""),
    kind: str = Query("transcription"),
    level: str | None = Query(None),
    db: Database = Depends(get_library_database),
    library_path: str = Depends(require_library_path),
) -> WhenAndWhereResponse:
    """A term's use by year of the document date as a rate per thousand words read; each year is present, absent in
    pages read with confidence, unknown, or has no pages held. Unknown and no-pages years carry no count."""
    from fichero_server.models import DocType, Document
    from fichero_server.search import terms

    lines = _lines(db, http, library_path, folder_id, kind, level)
    scope = documents_under(db, folder_id or None)
    held = [(d.id, d.date_jdn) for d in db.query_in(Document, "id", sorted(scope)) if d.doc_type == DocType.file]
    try:
        body = terms.when_and_where(lines, held, term, grouped=term_forms.head_of(db))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return WhenAndWhereResponse(kind=kind, level=level, **body)


class FormMethod(BaseModel):
    name: str
    version: int
    describes: str


class TermFormRow(BaseModel):
    form: str
    count: int
    state: str
    term: str | None = None
    lines: TermLines


class FormGroup(BaseModel):
    term: str
    forms: list[str]
    counts: list[int] | None = None
    method: FormMethod | None = None


class FormsResponse(BaseModel):
    kind: str
    level: str | None = None
    method: FormMethod
    too_unsure_to_count: int
    form_count: int
    forms: list[TermFormRow]
    proposals: list[FormGroup]
    accepted: list[FormGroup]


@router.get("/forms", response_model=FormsResponse, operation_id="terms_forms")
@off_loop
def forms(
    http: Request,
    folder_id: str = Query("", description="the set: a folder and everything under it; empty is the whole project"),
    kind: str = Query("transcription"),
    level: str | None = Query(None),
    limit: int | None = Query(None, ge=1, le=100000, description="forms returned; `form_count` stays the total"),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_library_database),
    library_path: str = Depends(require_library_path),
) -> FormsResponse:
    """The spellings of the set's words with their counts, the groupings a method proposes (a proposal changes no count)
    and the groupings a person accepted. A form is `single`, `proposed` or `accepted`."""
    from fichero_server.search import terms

    lines = _lines(db, http, library_path, folder_id, kind, level)
    counts: dict[str, int] = {}
    too_unsure = 0
    for line in lines:
        for _written, key, sure in terms.words_of(line.text, line.unsure):
            if sure:
                counts[key] = counts.get(key, 0) + 1
            else:
                too_unsure += 1
    grouped = term_forms.head_of(db)
    proposed = term_forms.proposals(counts, grouped)
    in_proposal = {form for p in proposed for form in p["forms"]}
    rows = [
        TermFormRow(form=key, count=count, term=grouped.get(key), lines=TermLines(term=key),
                state="accepted" if key in grouped else "proposed" if key in in_proposal else "single")
        for key, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    return FormsResponse(
        kind=kind, level=level, method=term_forms.METHOD, too_unsure_to_count=too_unsure, form_count=len(rows),
        forms=rows[offset:offset + limit] if limit else rows[offset:],
        proposals=[FormGroup(**p) for p in proposed],
        accepted=[FormGroup(term=g["term"], forms=g["forms"], method=g.get("method")) for g in term_forms.accepted(db)],
    )
