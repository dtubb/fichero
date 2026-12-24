"""Page-only claims migrate (`etp.statement.page-only-claims-migrate`, #7939).

A claim stored before anchors existed names a page and no segment, reading or offsets. Its quotation (the
`source_text` the writer kept), or its subject's surface form where it has none, is looked for in the page's
current text code point for code point, as `etp.statement.quotation-is-checked-exactly` says: found once it becomes
an anchor on the line it lies on, found more than once it is `ambiguous` with every candidate kept, not found it is
`unplaced`. The page reference is left as it is. No claim is written or deleted; a claim that already carries an
`anchor_state` was checked (by the writer or an earlier run) and is left, so a second run changes nothing.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from fichero_server.core.timeutil import utc_now
from fichero_server.db.migrations.runner import MigrationResult, MigrationStatus
from fichero_server.models import Document
from fichero_server.models.knowledge import KnowledgeClaim, MutationOperationType

if TYPE_CHECKING:
    from fichero_server.db.migrations.runner import MigrationRunner

logger = logging.getLogger(__name__)

NAME = "anchor_page_only_claims"
_FIELDS = {"source_char_start", "source_char_end", "source_anchor", "evidence_anchors", "metadata"}


def _page_only(claim: KnowledgeClaim) -> bool:
    """A claim that names a page and nothing on it, and was never checked against it."""
    anchor = claim.source_anchor
    return bool(
        claim.source_document_id
        and claim.source_char_start is None
        and claim.source_segment_id is None
        and (anchor is None or (anchor.segment_id is None and anchor.representation_id is None
                                and anchor.char_start is None))
        and "anchor_state" not in (claim.metadata or {})
    )


def _searched_words(claim: KnowledgeClaim) -> str:
    """The claim's quotation, else its subject's surface form."""
    return str((claim.metadata or {}).get("source_text") or claim.subject_canonical or "").strip()


def anchor_page_only_claims(runner: MigrationRunner, dry_run: bool = False) -> MigrationResult:
    """Anchor every page-only claim on its page's current text, or record why it cannot be."""
    from fichero_server.checking.tie_text import line_spans
    from fichero_server.workflows.tools._page_anchor import _exact_places, line_anchors
    from fichero_server.workflows.tools.extractors import _on_line

    db = runner.db
    result = MigrationResult(migration_name=NAME, status=MigrationStatus.running, dry_run=dry_run)
    run_id = f"anchor_{uuid4().hex[:8]}"
    pages: dict[str, str] = {}
    lines: dict[str, list[Any]] = {}
    claims = db.all(KnowledgeClaim)
    for claim in claims:
        words = _searched_words(claim)
        if not _page_only(claim) or not words:
            result.skipped += 1
            continue
        doc_id = claim.source_document_id
        if doc_id not in pages:
            doc = db.get(Document, doc_id)
            pages[doc_id] = (doc.page_content or "") if doc is not None else ""
        text = pages[doc_id]
        if not text:
            # Nothing to look in: not looked for is not "not found", so the claim is left as it is.
            result.skipped += 1
            continue
        before = claim.model_dump(mode="json", include=_FIELDS)
        meta = dict(claim.metadata or {})
        places = _exact_places(text, words)
        if len(places) == 1:
            start, end = places[0]
            if doc_id not in lines:
                lines[doc_id] = line_spans(db, doc_id, text)
            on_lines = line_anchors(lines[doc_id], doc_id, start, end)
            claim.source_char_start, claim.source_char_end = start, end
            claim.source_anchor = _on_line(claim.source_anchor, on_lines[0] if on_lines else None)
            claim.evidence_anchors = on_lines
            meta["anchor_state"] = "exact"
        elif places:
            meta["anchor_state"] = "ambiguous"
            meta["anchor_candidates"] = [list(place) for place in places]
        else:
            meta["anchor_state"] = "unplaced"
        claim.metadata = meta
        if not dry_run:
            db.save(claim)
            runner._log_mutation(
                entity_type="KnowledgeClaim", entity_id=claim.id, operation=MutationOperationType.update,
                before_state=before, after_state=claim.model_dump(mode="json", include=_FIELDS),
                changed_fields=sorted(_FIELDS), run_id=run_id,
            )
            result.audit_id = run_id
        result.migrated += 1
    result.status = MigrationStatus.completed
    result.completed_at = utc_now()
    result.details = {"run_id": run_id, "total_claims": len(claims)}
    logger.info("Page-only claims: %d checked against their page, %d left", result.migrated, result.skipped)
    return result
