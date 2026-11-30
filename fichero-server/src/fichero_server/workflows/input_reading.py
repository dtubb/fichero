"""The reading a run on selected segments reads (`segment-actions.input-reading-is-chosen-and-says-what-it-read`, #7112).

`current` (or none) is each segment's counting reading. Any other choice is a reading level (`modernised`) or the id of a run
or of one reading; a segment that lacks it is left out of the answer, never read from another reading in its place.
"""

from __future__ import annotations

from typing import Any

CURRENT = "current"


def choose_readings(db: Any, segments: list[Any], choice: str | None) -> dict[str, Any]:
    """Each segment's chosen transcription reading, by segment id; a segment with none is absent. The values carry
    `id`, `content` and `provisional` (a reading still held by an artifact has no row to name as a source)."""
    from fichero_server.api.routes.document.segment_readings import counting_readings
    from fichero_server.models import ContentRepresentation
    from fichero_server.models.readings import canonical_reading_level

    if not choice or choice == CURRENT:
        return counting_readings(db, segments)
    chosen = counting_readings(db, segments, level=canonical_reading_level(choice))  # the reading that counts at that level
    for row in db.query_in(ContentRepresentation, "segment_id", [s.id for s in segments]):  # a run or reading id names its own
        if row.kind != "transcription" or row.retracted_at or choice not in (row.producer_run_id, row.id):
            continue
        if row.segment_id not in chosen or row.created_at > chosen[row.segment_id].created_at:
            chosen[row.segment_id] = row
    return chosen


def choose_or_refuse(db: Any, segments: list[Any], choice: str | None) -> dict[str, Any]:
    """`choose_readings`, refusing in words when a chosen reading (not `current`) is on none of the segments."""
    from fichero_server.workflows.selection import SelectionRefused

    chosen = choose_readings(db, segments, choice)
    if choice not in (None, CURRENT) and not chosen:
        raise SelectionRefused(f"none of the {len(segments)} {segments[0].kind} have a {choice} reading")
    return chosen
