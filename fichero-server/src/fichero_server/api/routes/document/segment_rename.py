"""Rename in place (`source.editor.rename-in-place`, #7111): a region, word or character keeps a name in its metadata."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.api.routes.document import segments

#: The longest name kept.
MAX_NAME = 200


class SegmentRenameParams(BaseModel):
    """`source.editor.rename-in-place`: one segment's name."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(description="The region, word or character to name.")
    expected_version: int = Field(description="Its version as last read; a changed segment is refused.")
    name: str = Field(max_length=MAX_NAME, description="The name. Empty (or only spaces) clears it.")


@action(
    "segment.rename",
    SegmentRenameParams,
    domains=["segment"],
    undoable=True,
    invert=segments._invert_many_via_previous_version,
)
def _action_rename(db: Any, params: SegmentRenameParams, ctx: ActionContext):
    """The segment's name, kept as `name` in its metadata with the spaces at its ends taken off; an empty name removes
    the key. The rest of the metadata is not touched. A line is refused: its row edits its text, through the correction
    path. One undo, which writes the metadata back as it was."""
    row = segments._live_current_row(db, params.segment_id, params.expected_version)
    if row.kind == "line":
        raise HTTPException(status_code=422, detail="a line's row edits its text, not a name: correct the line instead")
    name = params.name.strip()
    audit_id = uuid.uuid4().hex
    metadata_before = {row.id: dict(row.metadata or {})}
    before = {"segment_id": row.id, "version": row.version}
    segments.snapshot_segment_version(db, row, deleted=False, actor=ctx.actor, audit_id=audit_id)
    kept = {key: value for key, value in (row.metadata or {}).items() if key != "name"}
    row.metadata = {**kept, "name": name} if name else kept
    db.save(row)
    after = {"segment_id": row.id, "version": row.version}
    spec = ChangeSpec(
        audit_id=audit_id,
        domains=["segment"],
        target_ids=[row.id],
        before={"versions": [before]},
        # A version snapshot does not carry metadata: the undo writes this back.
        after={"versions": [after], "metadata": metadata_before},
        emit_type="segment.updated",
        segment_ids=[row.id],
        pass_ids=[row.pass_id],
        document_ids=[row.document_id],
    )
    return {"segment_id": row.id, "version": row.version, "name": name or None}, spec
