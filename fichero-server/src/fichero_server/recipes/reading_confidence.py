"""How sure a page's reader was, from its readings in bulk (#8214: the names gate asked one page at a time)."""
from __future__ import annotations

from typing import Any


def reading_confidences(db: Any, doc_ids: list[str]) -> dict[str, float | None]:
    """`reading_confidence` of each page, its readings fetched in one bulk query (#8214: 500 pages were 500 queries)."""
    from fichero_server.models import ContentRepresentation

    newest: dict[str, dict[str, Any]] = {d: {} for d in doc_ids}
    for r in db.query_in(ContentRepresentation, "document_id", doc_ids):
        if r.segment_id and r.kind == "transcription" and not getattr(r, "retracted_at", None):
            held = newest[r.document_id]
            if r.segment_id not in held or r.created_at > held[r.segment_id].created_at:
                held[r.segment_id] = r
    out: dict[str, float | None] = {}
    for doc_id, rows in newest.items():
        sure = [1.0 if getattr(r.provenance_kind, "value", r.provenance_kind) == "human" else r.machine_confidence
                for r in rows.values()]
        sure = [c for c in sure if c is not None]
        if not sure:
            # A reader whose result became the page's pass (Kraken finding and reading the lines in one go) keeps its
            # certainty on the pass's lines, not on readings (#5704: the reading journey's unsure page went ungated).
            from fichero_server.llm.working_lines import working_lines

            found = working_lines(db, doc_id)
            sure = [s.confidence for s in (found.lines if found else []) if getattr(s, "confidence", None) is not None]
        out[doc_id] = sum(sure) / len(sure) if sure else None
    return out


def reading_confidence(db: Any, doc_id: str) -> float | None:
    """How sure the reader was of the page's lines: the mean of each line's newest machine certainty, a line a
    person read counting as sure. None when no reader gave one (a vision model's reading): not gated."""
    return reading_confidences(db, [doc_id])[doc_id]
