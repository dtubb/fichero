"""Mixed-type KG search — claims + entities + notes + annotations.

Single endpoint returns hits across every KG row type so the
SwiftUI search bar can show a unified result list. Each hit
carries its type so the UI renders the right preview cell.
"""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel

from fichero_server.api.library_header import optional_library_path
from fichero_server.api.main import claim_visible, document_reader, entity_visible, get_library_database
from fichero_server.db import Database
from fichero_server.knowledge.dedupe import normalize_name, spelling_key
from fichero_server.models.knowledge import (
    Annotation,
    AuthoritySnapshot,
    EntityType,
    KnowledgeClaim,
    KnowledgeEntity,
    Note,
)
from fichero_server.core.off_loop import off_loop

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/kg/search")


HitType = Literal["entity", "claim", "note", "annotation"]


class KGSearchHit(BaseModel):
    """One mixed-type hit."""
    hit_type: HitType
    id: str
    title: str
    snippet: str
    score: float  # 0-1 substring match strength
    document_id: str | None = None
    entity_id: str | None = None
    #: How the query met this hit: a substring of the lower-cased text, the same text with accents and
    #: punctuation set aside, or with old spellings set aside too ("exact", "folded", "spelling"), or an
    #: authority's other name ("authority"). Entities and statements only.
    matched_by: str | None = None


class KGSearchResponse(BaseModel):
    query: str
    hits: list[KGSearchHit]
    counts: dict[str, int]  # per-type result counts


@router.get(
    "",
    response_model=KGSearchResponse,
    summary="Mixed-type KG search — one call, hits across entities + claims + notes + annotations",
)
@off_loop
def search_kg(
    request: Request,
    q: str = Query(..., min_length=1),
    limit: int = Query(default=50, ge=1, le=200),
    entity_type: EntityType | None = Query(default=None, description="Entities of this type only."),
    state: str | None = Query(
        default=None,
        description="Entities or statements in this curation state only (entities: unreviewed, verified, rejected, merged; statements: unreviewed, shortlisted, curated, rejected).",
    ),
    min_confidence: float | None = Query(default=None, ge=0.0, le=1.0, description="Statements at or above this confidence; one with no figure is left out."),
    year_from: int | None = Query(default=None, description="Statements and entities whose dates end in or after this year (a range with no end counts)."),
    year_to: int | None = Query(default=None, description="Statements and entities whose dates begin in or before this year (a range with no start counts)."),
    types: list[HitType] | None = Query(
        default=None,
        description=(
            "Filter to specific row types — pass repeated 'types' "
            "params. Defaults to all four when omitted."
        ),
    ),
    db: Database = Depends(get_library_database),
) -> KGSearchResponse:
    may_read = document_reader(request, optional_library_path(request))
    needle = q.lower()
    forms = _query_forms(q)
    dated = year_from is not None or year_to is not None
    requested = set(types) if types else {"entity", "claim", "note", "annotation"}
    hits: list[KGSearchHit] = []
    counts: dict[str, int] = {"entity": 0, "claim": 0, "note": 0, "annotation": 0}

    from fichero_server.knowledge.trash_visibility import (
        trashed_document_ids,
        visible_claims,
        visible_entities,
    )

    # Knowledge resting only on trashed pages is not found (`safety.trash.dependants-go-with-their-source`).
    trashed = trashed_document_ids(db)
    if "entity" in requested:
        other_names = _authority_names(db)
        for e in visible_entities(db, db.query(KnowledgeEntity), trashed):
            if not entity_visible(may_read, e):
                continue
            if entity_type is not None and e.entity_type != entity_type:
                continue
            if state is not None and getattr(e.curation_state, "value", e.curation_state) != state:
                continue
            if dated and not _overlaps(e.date_values, year_from, year_to):
                continue
            name = (e.canonical_name or "").lower()
            aliases = " ".join(e.aliases or []).lower()
            description = (e.description or "").lower()
            haystack = name + " " + aliases + " " + description
            authority = " ".join(other_names.get(e.id, ())).lower()
            matched = _matched_by(forms, haystack, (e.canonical_name or "") + " " + " ".join(e.aliases or []))
            if matched is None and authority:
                matched = "authority" if _matched_by(forms, authority, authority) else None
            if matched is not None:
                hits.append(KGSearchHit(
                    hit_type="entity",
                    id=e.id,
                    title=e.canonical_name,
                    snippet=e.description or ", ".join(e.aliases or []),
                    score=_score(needle, haystack) if matched == "exact" else 0.5,
                    entity_id=e.id,
                    matched_by=matched,
                ))
                counts["entity"] += 1

    if "claim" in requested:
        for c in visible_claims(db, db.query(KnowledgeClaim), trashed):
            if not claim_visible(may_read, c):
                continue
            if state is not None and getattr(c.curation_state, "value", c.curation_state) != state:
                continue
            if min_confidence is not None and (c.confidence is None or c.confidence < min_confidence):
                continue
            if dated and not _overlaps(c.date_values, year_from, year_to, c.time_start, c.time_end):
                continue
            text = (c.text or "").lower()
            excerpt = (c.source_excerpt or "").lower()
            matched = _matched_by(forms, text + " " + excerpt, (c.text or "") + " " + (c.source_excerpt or ""))
            if matched is not None:
                hits.append(KGSearchHit(
                    hit_type="claim",
                    id=c.id,
                    title=c.text[:120],
                    snippet=c.source_excerpt or c.text[:200],
                    score=_score(needle, text + " " + excerpt) if matched == "exact" else 0.5,
                    document_id=c.source_document_id,
                    matched_by=matched,
                ))
                counts["claim"] += 1

    if "note" in requested:
        for n in db.query(Note):
            if may_read is not None and not all(may_read(d) for d in {n.page_id, n.folder_id, *n.linked_document_ids} if d):  # its page and folder too (#6325 H2)
                continue
            title = (n.title or "").lower()
            body = (n.body or "").lower()
            tags = " ".join(n.tags or []).lower()
            if _matched_by(forms, title + " " + body + " " + tags, (n.title or "") + " " + (n.body or "") + " " + " ".join(n.tags or [])):
                hits.append(KGSearchHit(
                    hit_type="note",
                    id=n.id,
                    title=n.title or _first_line(n.body),
                    snippet=_snippet_around(n.body, needle),
                    score=_score(needle, title + " " + body + " " + tags),
                ))
                counts["note"] += 1

    if "annotation" in requested:
        for a in db.query(Annotation):
            if may_read is not None and a.document_id and not may_read(a.document_id):
                continue
            text = (a.text or "").lower()
            tags = " ".join(a.tags or []).lower()
            if _matched_by(forms, text + " " + tags, (a.text or "") + " " + " ".join(a.tags or [])):
                hits.append(KGSearchHit(
                    hit_type="annotation",
                    id=a.id,
                    title=f"[{a.kind.value}] {(a.text or '')[:80]}",
                    snippet=a.text or "",
                    score=_score(needle, text + " " + tags),
                    document_id=a.document_id,
                ))
                counts["annotation"] += 1

    hits.sort(key=lambda h: -h.score)
    return KGSearchResponse(query=q, hits=hits[:limit], counts=counts)


def _query_forms(q: str) -> tuple[str, str, str]:
    """The query as typed (lower-cased), with case, accents and punctuation set aside, and with old spellings set aside too."""
    return q.lower(), normalize_name(q), spelling_key(q)


def _matched_by(forms: tuple[str, str, str], lowered: str, original: str) -> str | None:
    """How the query is found in a text: "exact" (a substring of the lower-cased text), "folded" or "spelling"
    (the same after `normalize_name` / `spelling_key` of whole words), or None."""
    exact, folded, spelling = forms
    if exact in lowered:
        return "exact"
    key = normalize_name(original)
    if folded and f" {folded} " in f" {key} ":
        return "folded"
    key = spelling_key(original)
    if spelling and f" {spelling} " in f" {key} ":
        return "spelling"
    return None


def _authority_names(db: Database) -> dict[str, list[str]]:
    """Entity id -> the label and other names of the authority records its `same_as` links point at (only the
    records cached in this library; nothing is fetched)."""
    from fichero_server.knowledge.authorities import SAME_AS, authority_of_uri
    from fichero_server.models.typed_links import TypedLink

    snapshots = {(s.authority, s.authority_id): [s.label, *s.aliases] for s in db.query(AuthoritySnapshot)}
    if not snapshots:
        return {}
    names: dict[str, list[str]] = {}
    for link in db.query(TypedLink, link_type=SAME_AS):
        if link.to_kind != "uri" or link.deleted_at is not None or link.from_kind != "entity":
            continue
        found = authority_of_uri(link.to_id)
        if found and found in snapshots:
            names.setdefault(link.from_id, []).extend(snapshots[found])
    return names


def _year(value: str | None) -> int | None:
    """The year a date string starts with (``1690``, ``-0330``, ``1690-05-02``), or None."""
    import re

    m = re.match(r"\s*(-?\d{1,4})", value or "")
    return int(m.group(1)) if m else None


def _overlaps(ranges, year_from: int | None, year_to: int | None, start: str | None = None, end: str | None = None) -> bool:
    """True when any date range (or the plain start and end) overlaps the years asked for; a bound that is open
    or unreadable does not exclude. With no dates at all it is False: a dated search leaves undated rows out."""
    spans = [(_year(r.start), _year(r.end), r.open_start, r.open_end) for r in ranges or []]
    if start or end:
        spans.append((_year(start), _year(end), False, False))
    for lo, hi, open_lo, open_hi in spans:
        if lo is None and hi is None and not (open_lo or open_hi):
            continue
        hi = hi if hi is not None else (None if open_hi else lo)
        lo = lo if lo is not None else (None if open_lo else hi)
        if year_from is not None and hi is not None and hi < year_from:
            continue
        if year_to is not None and lo is not None and lo > year_to:
            continue
        return True
    return False


def _score(needle: str, haystack: str) -> float:
    """Cheap relevance — relative frequency + position weighting.

    The first match nearest the start of the haystack scores best.
    No real ranking model; that's the search v2 work (#736). This
    is just better than alphabetical.
    """
    if not haystack:
        return 0.0
    haystack = haystack.lower()
    idx = haystack.find(needle)
    if idx < 0:
        return 0.0
    position_score = 1.0 - (idx / max(len(haystack), 1)) * 0.5  # 0.5-1.0
    count = haystack.count(needle)
    return min(1.0, position_score * (1 + 0.1 * (count - 1)))


def _first_line(text: str | None) -> str:
    if not text:
        return ""
    return text.splitlines()[0][:120] if text else ""


def _snippet_around(text: str | None, needle: str, window: int = 80) -> str:
    """Show ``window`` chars around the first match of ``needle``."""
    if not text:
        return ""
    idx = text.lower().find(needle.lower())
    if idx < 0:
        return text[:200]
    start = max(0, idx - window)
    end = min(len(text), idx + len(needle) + window)
    snippet = text[start:end]
    if start > 0:
        snippet = "…" + snippet
    if end < len(text):
        snippet = snippet + "…"
    return snippet
