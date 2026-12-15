"""A word segment's own reading, taken from its line's reading (#7332).

A line read by Kraken is cut into word segments (`segment.cut_words`); each word gets its stretch of the line's
reading as a reading of its own, from the same reader, run and model, so the Segments list says "Word 3 · pasaron"
and the Inspector shows it. A line reading that arrives without word positions (a page reader, a correction) is
tied to the line's existing word boxes by place, only where the number of words in the text and the number of boxes
agree; otherwise each box keeps no reading and says why in its metadata (`no_reading_reason`).
"""

from __future__ import annotations

from typing import Any

from fichero_server.db import Database
from fichero_server.models import ContentRepresentation, Segment

#: The word segment's metadata key holding why it has no reading of its own; read by the app's row label.
NO_READING_REASON = "no_reading_reason"


def word_reading(line_reading: ContentRepresentation, word: Segment, text: str) -> ContentRepresentation:
    """A reading of `word` saying `text`, made by whoever made `line_reading`, in the same run, model and level."""
    return ContentRepresentation(
        document_id=word.document_id,
        segment_id=word.id,
        kind=line_reading.kind,
        content=text,
        language=line_reading.language,
        script=line_reading.script,
        language_meta=line_reading.language_meta,
        script_meta=line_reading.script_meta,
        level=line_reading.level,
        guideline=line_reading.guideline,
        source_anchor=word.anchor.model_copy(update={"segment_id": word.id}),
        derived_from_representation_id=line_reading.id,
        provenance_kind=line_reading.provenance_kind,
        created_by=line_reading.created_by,
        producer_run_id=line_reading.producer_run_id,
        producer_tool=line_reading.producer_tool,
        producer_model=line_reading.producer_model,
        derived_from_artifact_id=line_reading.derived_from_artifact_id,
        read_from_rendition_id=line_reading.read_from_rendition_id,
    )


def live_words(db: Database, line: Segment) -> list[Segment]:
    """The line's live word children in the order they read: by their stretch of the reading when every one has
    one (a cut made them), else by place on the page."""
    from fichero_server.api.routes.document.segment_readings import _segment_order_key

    words = [row for row in db.query(Segment, parent_segment_id=line.id) if row.kind == "word" and row.deleted_at is None]
    if words and all((row.metadata or {}).get("reading_span") for row in words):
        return sorted(words, key=lambda row: row.metadata["reading_span"][0])
    return sorted(words, key=_segment_order_key)


def tie_words_to_reading(db: Database, line: Segment, reading: ContentRepresentation) -> list[str]:
    """Give each of `line`'s word boxes its word of `reading`, where the words and the boxes agree in number.

    Returns the ids of the word readings written (the caller's undo retracts them). Where they disagree nothing is
    written and each box says why. ponytail: tied by order only; a right-to-left line's boxes are in reading order
    through their spans, a hand-drawn set of boxes without spans is in page order."""
    from fichero_server.media.line_cut import word_spans

    words = live_words(db, line)
    if not words or reading.retracted_at is not None:
        return []
    spans = word_spans(reading.content)
    if len(spans) != len(words):
        reason = f"the line's reading has {len(spans)} words, its boxes {len(words)}"
        for word in words:
            word.metadata = {**(word.metadata or {}), NO_READING_REASON: reason}
            db.save(word)
        return []
    written: list[ContentRepresentation] = []
    for word, (start, end) in zip(words, spans):
        meta: dict[str, Any] = {k: v for k, v in (word.metadata or {}).items() if k != NO_READING_REASON}
        word.metadata = {**meta, "reading_span": [start, end], "cut_from_representation_id": reading.id}
        db.save(word)
        written.append(word_reading(reading, word, reading.content[start:end]))
    db.save_many(written)
    return [made.id for made in written]
