"""Entities and statements found by keyword straight from the record: no search model, found the moment they are saved
(#8475, `search.names-and-statements-are-searchable`). One bound SQL query per scope with a LIMIT, so only the rows that
match are read into models. Lives apart from `core.py` so that module stays under its size ratchet."""

from __future__ import annotations

from typing import Any

from fichero_server.db import Database
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity


def _needles(queries: list[str]) -> list[str]:
    return [f"%{q.strip()}%" for q in queries if q and q.strip()]


def keyword_entity_hits(*, db: Database, queries: list[str], limit: int) -> list[dict[str, Any]]:
    """Entities whose name or alias contains a query, accents and case ignored. Merged-away entities are not hits."""
    needles = _needles(queries)
    if not needles:
        return []
    clauses = " OR ".join(
        "(strip_accents(lower(canonical_name)) LIKE strip_accents(lower(?)) "
        "OR strip_accents(lower(CAST(json(aliases) AS VARCHAR))) LIKE strip_accents(lower(?)))"
        for _ in needles
    )
    params = [needle for needle in needles for _ in range(2)]
    rows = db._rows_where(
        KnowledgeEntity, f"merged_into_id IS NULL AND ({clauses}) LIMIT {int(limit)}", params
    )
    return [{**row.model_dump(), "similarity_score": 1.0} for row in rows]


def keyword_claim_hits(*, db: Database, queries: list[str], limit: int) -> list[dict[str, Any]]:
    """Statements whose text contains a query, accents and case ignored."""
    needles = _needles(queries)
    if not needles:
        return []
    clauses = " OR ".join("strip_accents(lower(text)) LIKE strip_accents(lower(?))" for _ in needles)
    rows = db._rows_where(KnowledgeClaim, f"({clauses}) LIMIT {int(limit)}", needles)
    return [{**row.model_dump(), "similarity_score": 1.0} for row in rows]
