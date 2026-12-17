"""Statements follow a transcription that is replaced (#7972).

Each span names the reading it was cut from. When a newer reading replaces it, the span's words are looked for in the
new text, exactly and then with spelling tolerance. Found: the statement gets a `reanchor` revision with the new place.
Not found, or only by different words: the statement is marked `evidence_changed` and waits for a person, its spans
untouched. Nothing is moved silently and nothing is dropped."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

from fichero_server.knowledge.statement_revisions import changing
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.models.statement_shape import EvidenceSpan

#: How alike two readings of the same words must be to count as a spelling difference, not other words.
SPELLING_TOLERANCE = 0.85


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def locate(words: str, text: str) -> tuple[int, int, str] | None:
    """`(start, end, "exact" | "tolerance")` of `words` in `text`, or none."""
    at = text.find(words)
    if at >= 0:
        return at, at + len(words), "exact"
    tokens = [m.span() for m in re.finditer(r"\S+", text)]
    n = len(words.split())
    want = _fold(words)
    best: tuple[float, int, int] | None = None
    for size in {max(n - 1, 1), n, n + 1}:
        for i in range(len(tokens) - size + 1):
            start, end = tokens[i][0], tokens[i + size - 1][1]
            score = SequenceMatcher(None, want, _fold(text[start:end])).ratio()
            if score >= SPELLING_TOLERANCE and (best is None or score > best[0]):
                best = (score, start, end)
    return (best[1], best[2], "tolerance") if best else None


def _moved(spans: list[EvidenceSpan], new_reading_id: str, new_level: str, new_text: str) -> list[EvidenceSpan] | None:
    moved = []
    for s in spans:
        found = locate(s.text, new_text)
        if found is None:
            return None
        start, end, how = found
        moved.append(s.model_copy(update={"reading_id": new_reading_id, "reading_level": new_level,
                                          "char_start": start, "char_end": end, "text": new_text[start:end],
                                          "matched_by": how}))
    return moved


def reanchor_statements(db: Any, *, old_reading_id: str, new_reading_id: str, new_level: str, new_text: str,
                        document_id: str | None = None) -> dict[str, int]:
    """Re-anchor every statement with a span on `old_reading_id` to `new_text`; counts of `moved` and `waiting`."""
    claims = db.query(KnowledgeClaim, source_document_id=document_id) if document_id else db.query(KnowledgeClaim)  # ponytail: scan; index spans by reading when a library has many statements
    counts = {"moved": 0, "waiting": 0}
    for claim in claims:
        own = [s for s in (*claim.evidence_spans, *claim.status_as_written) if s.reading_id == old_reading_id]
        if not own:
            continue
        spans = _moved(claim.evidence_spans, new_reading_id, new_level, new_text) if all(
            s.reading_id == old_reading_id for s in claim.evidence_spans) else None
        status = _moved(claim.status_as_written, new_reading_id, new_level, new_text) if all(
            s.reading_id == old_reading_id for s in claim.status_as_written) else None
        if spans is not None and status is not None:
            with changing(kind="reanchor", by="re-anchoring", by_kind="process", reason_code="re_anchored",
                          reason_text=f"the words were found again in reading {new_reading_id}"):
                db.save(claim.model_copy(update={"evidence_spans": spans, "status_as_written": status,
                                                 "evidence_changed": False}))
            counts["moved"] += 1
        else:
            with changing(kind="reanchor", by="re-anchoring", by_kind="process", reason_code="evidence_changed",
                          reason_text=f"the words were not found in reading {new_reading_id}"):
                db.save(claim.model_copy(update={"evidence_changed": True}))
            counts["waiting"] += 1
    return counts
