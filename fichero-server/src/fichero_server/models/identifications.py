"""Marks and the identifications made of them (#5329; `undeciphered-scripts.md`, "Marks and identifications").

A **mark** is a shape on a page: a segment, recorded before anyone says what sign it is.
An **identification** is a claim about a mark, with its maker, certainty, sign list and note.
Identifications are only ever added, so one never overwrites another.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from fichero_server.core.timeutil import utc_now
from fichero_server.models.knowledge import ProvenanceKind


def _new_id() -> str:
    return uuid.uuid4().hex


class Mark(BaseModel):
    id: str = Field(default_factory=_new_id)
    #: The segment whose box is the mark's shape. One live mark per segment.
    segment_id: str
    provenance_kind: ProvenanceKind = ProvenanceKind.unknown
    created_by: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
