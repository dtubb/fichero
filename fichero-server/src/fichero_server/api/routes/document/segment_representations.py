"""A segment's representations, the ones a caller names (#4763).

Spec: `segments-and-geometry.md`, build order Stage 4 "Representations". Behaviours `segment.read.representations`,
`segment.rep.honest-absence`, `segment.access.consumer-chooses`.

No route of its own: `GET /api/segments/{segment_id}` (`segments.py`) takes `representations` and calls
`representations_of`. The picture is `media/segment_pictures.py`'s, cut on asking and cached per segment
version; the text is the transcription that counts for the segment, the one a list row shows.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from fichero_server.media.region_crops import RegionCropUnavailable
from fichero_server.media.segment_pictures import segment_picture
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import Segment, SegmentRead

#: The kinds the spec names. The first two are produced here; no store holds the other three for a segment,
#: so each is answered as not available.
# ponytail: when a per-segment vector or token store exists, read it here in place of the fixed reason.
PRODUCED_KINDS = ("image-crop", "text")
NOT_PRODUCED_KINDS = ("tokens", "image-vector", "text-vector")
KNOWN_KINDS = PRODUCED_KINDS + NOT_PRODUCED_KINDS


class SegmentRepresentation(BaseModel):
    """One representation of a segment that the caller asked for, or the reason it cannot be given."""

    kind: str
    #: False when it has not been produced or cannot be: every field below is then unset and `reason` says why.
    available: bool
    reason: str | None = None
    #: `image-crop`: the segment's version the picture was cut at. `text`: the reading's place, oldest first,
    #: among the segment's transcriptions at its level (a later reading is a later version; none is replaced).
    version: int | None = None
    #: Who made it: the reading's maker for `text`, the segment's for the picture cut to its shape.
    provenance_kind: ProvenanceKind | None = None
    produced_by: str | None = None
    #: The record it is: the reading's id for `text`, the stored rendition's id for `image-crop`.
    source_id: str | None = None
    created_at: datetime | None = None
    text: str | None = None
    language: str | None = None
    script: str | None = None
    level: str | None = None
    #: Where the picture's bytes are read (`GET`, relative to the engine); never a local path.
    href: str | None = None
    media_type: str | None = None


class UnknownRepresentationKind(ValueError):
    pass


def wanted_kinds(representations: str | None) -> list[str]:
    """The kinds asked for, in the order asked, each once. Separated by commas, `+` or spaces."""
    kinds = list(dict.fromkeys(part for part in re.split(r"[,+\s]+", representations or "") if part))
    unknown = [kind for kind in kinds if kind not in KNOWN_KINDS]
    if unknown:
        raise UnknownRepresentationKind(
            f"unknown representation kind(s) {', '.join(unknown)}; the kinds are {', '.join(KNOWN_KINDS)}"
        )
    return kinds


def _absent(kind: str, reason: str) -> SegmentRepresentation:
    return SegmentRepresentation(kind=kind, available=False, reason=reason)


def _picture(db: Any, row: Segment) -> SegmentRepresentation:
    try:
        rendition = segment_picture(db, row.id)
    except (RegionCropUnavailable, ValueError) as exc:
        return _absent("image-crop", str(exc))
    return SegmentRepresentation(
        kind="image-crop", available=True, version=row.version, provenance_kind=row.provenance_kind,
        source_id=rendition.id,
        href=f"/api/segments/{row.id}/picture", media_type="image/png",
    )


def _text(db: Any, row: Segment, read: SegmentRead) -> SegmentRepresentation:
    from fichero_server.api.routes.document.segment_readings import (  # noqa: PLC0415  (it imports segments.py)
        counting_readings,
        matches_kind_filter,
        readings_of_segment,
    )

    reading = counting_readings(db, [row]).get(row.id)
    if reading is None or read.text is None:
        return _absent("text", "no transcription counts for this segment")
    earlier = [
        item for item in readings_of_segment(db, row.id)
        if matches_kind_filter(item, "transcription") and item.level == reading.level
        and (item.created_at, item.id) < (reading.created_at, reading.id)
    ]
    return SegmentRepresentation(
        kind="text", available=True, version=len(earlier) + 1, provenance_kind=reading.provenance_kind,
        produced_by=reading.producer_model or reading.created_by, source_id=reading.id, created_at=reading.created_at,
        text=read.text, language=reading.language, script=reading.script, level=reading.level,
    )


def representations_of(db: Any, row: Segment, read: SegmentRead, kinds: list[str]) -> list[SegmentRepresentation]:
    """One answer per kind asked for, in that order; nothing is produced for a kind not named."""
    answers: list[SegmentRepresentation] = []
    for kind in kinds:
        if kind == "image-crop":
            answers.append(_picture(db, row))
        elif kind == "text":
            answers.append(_text(db, row, read))
        else:
            answers.append(_absent(kind, f"no {kind} has been produced for this segment"))
    return answers
