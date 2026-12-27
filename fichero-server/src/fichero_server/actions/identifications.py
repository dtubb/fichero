"""The audited actions behind marks and identifications (`api/routes/document/sign_marks.py` is the read surface; #5329)."""

from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from fichero_server.actions.provenance_kind import provenance_kind_from_ctx
from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.models import Segment
from fichero_server.models.identifications import Mark
from fichero_server.models.segments import assert_not_provisional


class MarkRecordParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    segment_id: str


@action("mark.record", MarkRecordParams, domains=["sign"], undoable=False)
def _action_mark_record(db: Database, params: MarkRecordParams, ctx: ActionContext):
    """Record a segment as a mark, with no identification (`decipher.mark.before-sign`)."""
    assert_not_provisional(params.segment_id, what="segment_id")
    if db.get(Segment, params.segment_id) is None:
        raise HTTPException(status_code=404, detail=f"Segment not found: {params.segment_id}")
    if db.query_fields(Mark, ["id"], segment_id=params.segment_id):
        raise HTTPException(status_code=409, detail=f"Segment {params.segment_id} is already a mark")
    mark = Mark(segment_id=params.segment_id, provenance_kind=provenance_kind_from_ctx(ctx),
                created_by=ctx.actor or None)
    db.save(mark)
    spec = ChangeSpec(domains=["sign"], target_ids=[mark.id], before=None,
                      after={"mark_id": mark.id}, emit_type="mark.recorded")
    return {"mark_id": mark.id}, spec
