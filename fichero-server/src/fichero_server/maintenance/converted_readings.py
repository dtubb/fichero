"""A converted segment's words are a reading on it, and nowhere else (`source.store.authoritative-record`, #8185).

`converted_reading` is the one way a result's words become a reading on the segment converted from its box: the
conversion uses it for every box with words, and `record_missing_readings` for rows converted before the conversion
wrote readings (slice 8b), whose words the segments route used to read back from the artifact's kept block. Once
every converted row has its reading, the route reads the segment records only.
"""

from __future__ import annotations

import logging
from typing import Any

from fichero_server.models import Artifact, ContentRepresentation, Segment
from fichero_server.models.segments import words_for_row

logger = logging.getLogger(__name__)

#: The `librarysettings` row that says every converted row with words has its reading.
_DONE = "converted_readings_recorded"


def converted_reading_kind(db: Any, artifact: Artifact) -> str:
    """What kind of reading a result's words are: its own type when that is a reading kind (a `translation` result's
    boxes hold translations), else a transcription, whatever tool made them."""
    from fichero_server.models.readings import reading_kinds

    return artifact.artifact_type if artifact.artifact_type in reading_kinds(db) else "transcription"


def converted_reading(artifact: Artifact, row: Segment, text: str, kind: str,
                      positions: list[Any] | None = None) -> ContentRepresentation:
    """The reading a converted row's words are. Converting is not authorship: the row's own maker wrote them
    (`source.store.converted-boxes-keep-their-maker`). `positions` (each character's place along the baseline) are
    kept when there is one per character (`segment-editor.char-positions-kept`)."""
    return ContentRepresentation(
        document_id=row.document_id,
        segment_id=row.id,
        kind=kind,
        content=text,
        language=artifact.language if hasattr(artifact, "language") else None,
        source_anchor=row.anchor.model_copy(update={"segment_id": row.id}),
        provenance_kind=row.provenance_kind,
        created_by=row.created_by,
        producer_run_id=artifact.run_id,
        producer_tool=artifact.artifact_type,
        producer_model=artifact.model,
        derived_from_artifact_id=artifact.id,
        read_from_rendition_id=row.anchor.rendition_id,
        char_positions=positions if positions and len(positions) == len(text) else None,
    )


def record_missing_readings(db: Any, *, should_stop: Any = None) -> int:
    """Once per library: each converted row (live or deleted) that has words in its result's kept block and no
    reading gets them as its reading, a combined row its members' words joined. One transaction per result; marked
    done in `librarysettings` when every result is through, so a later open reads one setting. Returns how many
    readings it wrote."""
    if db.execute_fetchone("SELECT 1 FROM librarysettings WHERE id = ?", [_DONE]) is not None:
        return 0
    written = 0
    ids = [row[0] for row in db.execute_fetchall(
        "SELECT id FROM artifacts WHERE geometry_superseded_by_pass_id IS NOT NULL ORDER BY created_at, id")]
    for artifact_id in ids:
        if should_stop is not None and should_stop():
            return written
        artifact = db.get(Artifact, artifact_id)
        block = artifact.ocr_geometry  # raw-geometry-ok: the words of rows converted before readings were written
        rows = db.query(Segment, pass_id=artifact.geometry_superseded_by_pass_id)
        read = {rep.segment_id for rep in db.query_in(ContentRepresentation, "segment_id", [r.id for r in rows])}
        kind = converted_reading_kind(db, artifact)
        missing = [converted_reading(artifact, row, text, kind) for row in rows
                   if row.id not in read and (text := words_for_row(block, row.metadata))]
        if missing:
            with db.transaction():
                db.save_many(missing)
            written += len(missing)
    db.execute("INSERT INTO librarysettings (id, value, updated_at) VALUES (?, '1', now()) ON CONFLICT (id) DO NOTHING",
               [_DONE])
    if written:
        logger.info("Converted readings: %d row(s) converted before readings were written got their words", written)
    return written


def clear_import_actor(db: Any) -> None:
    """Readings a file import stamped with the person who ran it (#8318): that person did not read them. Their maker is
    cleared (a reading with none shows as "unknown"), and they say a file import made them. Idempotent: it touches only
    imported readings that still name a maker and no producer, and a person a file names is a human reading, never one."""
    db.execute("UPDATE contentrepresentations SET created_by = NULL, producer_tool = 'file-import' "
               "WHERE provenance_kind = 'external_import' AND created_by IS NOT NULL AND producer_tool IS NULL "
               "AND producer_model IS NULL")
