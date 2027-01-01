"""Which reading is a page's working one, and why; which readings are not on the image (#9534).

`runs.working.named-and-why` and `runs.working.not-on-the-image`. The ranking is `segment_readings.working_pass`, the
one answer every surface reads; this route only names its answer (the pass, its maker and date) and puts the basis in
words. A transcription result that has text and no line boxes, and no pass made from it, is listed beside it with the
note "not on the image": it is a reading, and is never left out.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from fichero_server.api.main import get_library_database
from fichero_server.api.routes.document.segment_readings import working_pass
from fichero_server.core.off_loop import off_loop
from fichero_server.db import Database
from fichero_server.models import Artifact, Document
from fichero_server.models.readings import PassBasis
from fichero_server.models.segments import LEGACY_ID_PREFIX, SegmentPass, SegmentPassChoice

router = APIRouter(prefix="/documents")

NOT_ON_THE_IMAGE = "not on the image"

#: The rule that placed a pass nobody chose, in the words the page shows after "by rule: ".
_RULE_WORDS = {
    PassBasis.human_touched: "a person made or corrected it",
    PassBasis.text_layer: "it is the file's own text layer",
    PassBasis.imported: "it was imported",
    PassBasis.newest: "it is the newest reading",
    PassBasis.newest_machine_unchosen: "it is the newest machine reading, and this project's rule keeps it unchosen until a person chooses",
    PassBasis.none: "the page has no reading",
}


class WorkingReading(BaseModel):
    pass_id: str
    name: str
    #: Who or what made it: the person or agent, and the model and provider behind it, as the pass records them.
    actor: str | None = None
    model: str | None = None
    provider: str | None = None
    made_at: datetime | None = None
    basis: str
    #: "chosen by PERSON, DATE" or "by rule: REASON".
    reason: str
    chosen_by: str | None = None
    chosen_at: datetime | None = None


class NotOnImageReading(BaseModel):
    artifact_id: str
    name: str
    model: str | None = None
    provider: str | None = None
    made_at: datetime | None = None
    note: str = NOT_ON_THE_IMAGE


class WorkingReadingResponse(BaseModel):
    document_id: str
    working: WorkingReading | None = None
    not_on_image: list[NotOnImageReading]


def _working_reading(db: Database, document_id: str) -> WorkingReading | None:
    answer = working_pass(db, document_id)
    if answer.pass_id is None:
        return None
    if answer.pass_id.startswith(LEGACY_ID_PREFIX):
        artifact = db.get(Artifact, answer.pass_id[len(LEGACY_ID_PREFIX):])
        name, actor, model, provider, made_at = (
            artifact.artifact_type, None, artifact.model, artifact.provider, artifact.created_at)
    else:
        row = db.get(SegmentPass, answer.pass_id)
        name, actor, model, provider, made_at = row.name, row.actor, row.model, row.provider, row.created_at
    chosen_by = chosen_at = None
    if answer.basis is PassBasis.chosen:
        choice = next(c for c in db.query(SegmentPassChoice, document_id=document_id, pass_id=answer.pass_id)
                      if c.superseded_at is None)
        chosen_by, chosen_at = choice.chosen_by, choice.chosen_at
        reason = f"chosen by {chosen_by}, {chosen_at.date().isoformat()}"
    else:
        reason = f"by rule: {_RULE_WORDS[answer.basis]}"
    return WorkingReading(
        pass_id=answer.pass_id, name=name, actor=actor, model=model, provider=provider, made_at=made_at,
        basis=answer.basis.value, reason=reason, chosen_by=chosen_by, chosen_at=chosen_at)


def _not_on_image(db: Database, document_id: str) -> list[NotOnImageReading]:
    made_from = {row.source_artifact_id for row in db.query(SegmentPass, document_id=document_id)}
    return [
        NotOnImageReading(
            artifact_id=a.id, name=a.artifact_type, model=a.model, provider=a.provider, made_at=a.created_at)
        for a in db.query(Artifact, document_id=document_id, artifact_type="transcription")
        if (a.content or "").strip() and not (a.ocr_geometry and a.ocr_geometry.boxes)  # raw-geometry-ok: only asks whether any box exists
        and a.geometry_superseded_by_pass_id is None and a.id not in made_from
    ]


@router.get("/{doc_id}/working-reading", response_model=WorkingReadingResponse)
@off_loop
def get_working_reading(doc_id: str, db: Database = Depends(get_library_database)) -> WorkingReadingResponse:
    """`GET /api/documents/{doc_id}/working-reading` -- the page's working reading, named, with why; and its readings
    that are not on the image."""
    if db.get(Document, doc_id) is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {doc_id}")
    return WorkingReadingResponse(
        document_id=doc_id, working=_working_reading(db, doc_id), not_on_image=_not_on_image(db, doc_id))
