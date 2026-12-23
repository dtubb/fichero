"""Correcting a line, and the origin a pick from the readers' candidates keeps (#5499, #8492).

The request body of `POST /api/segments/{segment_id}/correct` (`source.reading.correct-a-line`) and its answer: the new
reading, with `proposed_by` when the person chose the text from the readers' candidates in the disagreement popover
(`source.disagree.pick-a-candidate-with-its-origin-and-the-word-as-written`). The origin is a `ReadingOrigin` row.
"""
from __future__ import annotations

from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from fichero_server.db import Database
from fichero_server.models import ContentRepresentation
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.readings import ReadingOrigin


#: A line is read by a handful of runs; more proposers than this, or a longer reader id, is not a pick.
MAX_PROPOSERS = 8
MAX_PROPOSER_CHARS = 200


class LineCorrectionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, description="The line's corrected text.")
    kind: str = Field("transcription", description="The kind of reading corrected.")
    expected_counting_id: Optional[str] = Field(None, description=(
        "The reading that counted when you read the line. When another counts now, the correction is "
        "refused (409, naming it) and nothing is written. Unset: the one that counts now."))
    corrects_representation_id: Optional[str] = Field(None, description=(
        "The reading of this line to correct, at ITS level and kind (a compared reading, `source.editor."
        "compare-two-to-four-readings-with-the-line-picture-and-edit-in-line`). Unset: the one that counts now."))
    proposed_by: Optional[list[Annotated[str, StringConstraints(min_length=1, max_length=MAX_PROPOSER_CHARS)]]] = Field(
        None, max_length=MAX_PROPOSERS, description=(
        "The readers (`model#run`, as the disagreement route names them) whose candidate this text is, when the person "
        "chose it from them (#8492); kept as the reading's origin. Unset: the person typed it."))


class LineCorrection(ContentRepresentation):
    """The new reading, and the readers it was chosen from (null: typed)."""

    proposed_by: Optional[list[str]] = None


def with_origin(db: Database, made: ContentRepresentation, proposed_by: Optional[list[str]]) -> LineCorrection:
    """Record which readers proposed a person's reading (a machine's keeps none) and answer it with them."""
    kept = list(proposed_by) if proposed_by and made.provenance_kind is ProvenanceKind.human else None
    if kept:
        db.save(ReadingOrigin(document_id=made.document_id, representation_id=made.id, proposed_by=kept))
    return LineCorrection(**made.model_dump(), proposed_by=kept)


def proposed_by_of(db: Database, representation_ids: list[str]) -> dict[str, list[str]]:
    """The readers each of these readings was chosen from; a reading typed by a person is absent."""
    if not representation_ids:
        return {}
    return {row.representation_id: row.proposed_by
            for row in db.query_in(ReadingOrigin, "representation_id", representation_ids)}
