"""`POST /api/kg/clear` and `GET /api/kg/clear/preview` (#8582): the HTTP route for the `kg.clear` action in `fichero_server.actions.kg_clear`."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

import fichero_server.actions.kg_clear  # noqa: F401  (registers kg.clear and kg.clear.restore)
from fichero_server.actions.kg_clear import preview_clear
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.auth import request_actor
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.db import Database


class KgClearRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include_edits: bool = False
    folder_id: str | None = None


class KgClearResponse(BaseModel):
    deleted_claims: int
    deleted_entities: int
    kept_claims: int
    audit_id: str | None = None


router = APIRouter(prefix="/kg/clear")


@router.get("/preview")
def clear_preview(
    folder_id: str | None = Query(default=None),
    include_edits: bool = Query(default=False),
    db: Database = Depends(get_library_database),
) -> dict[str, int]:
    """What a `kg.clear` with this scope would remove. Read-only."""
    return preview_clear(db, folder_id=folder_id, include_edits=include_edits)


@router.post("", response_model=KgClearResponse)
def clear_graph(
    request: KgClearRequest,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> KgClearResponse:
    """Clear the stored graph (or one folder's tree) in one audited, undoable action; `audit_id` undoes it."""
    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    result = registry.invoke(db, "kg.clear", request.model_dump(mode="json"), ctx)
    return KgClearResponse(**result.result, audit_id=result.audit_id)
