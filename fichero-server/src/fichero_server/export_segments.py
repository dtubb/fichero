"""The segment records of the exporter's one record stream (#4943)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from fichero_server.db import Database
from fichero_server.models import Document, Segment


def segment_records(db: Database, doc: Document, columns: dict[str, Any]) -> Iterable[dict[str, Any]]:
    """Yield a `segment` record for each live segment of `doc`; `columns` is its scope and provenance."""
    for segment in sorted(db.query(Segment, document_id=doc.id), key=lambda s: (s.pass_id, s.id)):
        if segment.deleted_at is not None:
            continue
        yield {
            "record_type": "segment",
            **columns,
            "id": segment.id,
            "segment_id": segment.id,
            "document_id": segment.document_id,
            "pass_id": segment.pass_id,
            "parent_segment_id": segment.parent_segment_id,
            "kind": segment.kind,
            "kind_raw": segment.kind_raw,
            "anchor": segment.anchor.model_dump(mode="json", exclude_none=True),
            "baseline": segment.baseline,
            "language": segment.language,
            "script": segment.script,
            "direction": segment.direction,
            "confidence": segment.confidence,
            "provenance_kind": getattr(segment.provenance_kind, "value", segment.provenance_kind),
            "metadata": segment.metadata or None,
        }


# The Parquet row of a segment with nothing in it, so an export with no segments still has the file.
EMPTY_SEGMENT_RECORD: dict[str, Any] = {
    "record_type": "segment",
    **dict.fromkeys(
        (
            "segment_id", "document_id", "pass_id", "parent_segment_id", "kind", "kind_raw", "anchor",
            "baseline", "language", "script", "direction", "confidence", "provenance_kind",
        )
    ),
}
