"""A statement's versions and going back to one (#7972): `GET /claims/{id}/revisions`, `POST /claims/{id}/revert`.

The revert is the audited action `claim.revert` (`fichero_server.api.claim_revert`); its answer carries the audit row the
app files for Undo.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api import claim_revert  # noqa: F401  (registers claim.revert)
from fichero_server.api.auth import action_context
from fichero_server.api.library_header import optional_library_path
from fichero_server.api.main import document_reader, get_library_database, get_library_database_for_write, whole_library_reader_only
from fichero_server.db import Database
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.models.statement_shape import StatementRevision

router = APIRouter(prefix="/claims", tags=["claims"])


class StatementRevisionList(BaseModel):
    items: list[StatementRevision]
    count: int


class RevertedClaim(KnowledgeClaim):
    """The statement after a revert, with the audit row that reverses it."""

    audit_id: str | None = None


@router.get("/{claim_id}/revisions", response_model=StatementRevisionList)
async def list_claim_revisions(
    claim_id: str,
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Database = Depends(get_library_database),
) -> StatementRevisionList:
    """The statement's earlier versions, oldest first, `limit` at a time from `offset`; `count` is all of them: each the whole earlier shape, who changed it, the verdict and the reason."""
    from fichero_server.knowledge.statement_revisions import history_page

    claim = db.get(KnowledgeClaim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail=f"Claim not found: {claim_id}")
    may_read = document_reader(request, optional_library_path(request))
    if may_read is not None and claim.source_document_id and not may_read(claim.source_document_id):
        raise HTTPException(status_code=403, detail="You may not read the page this claim rests on")
    return StatementRevisionList(items=history_page(db, claim_id, limit, offset), count=db.count(StatementRevision, claim_id=claim_id))


@router.post("/{claim_id}/revert", dependencies=[Depends(whole_library_reader_only)], response_model=RevertedClaim)
async def revert_claim(
    claim_id: str,
    revision_id: str = Query(description="The revision whose earlier shape the statement goes back to"),
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> RevertedClaim:
    result = registry.invoke(db, "claim.revert", {"claim_id": claim_id, "revision_id": revision_id}, ctx)
    return RevertedClaim.model_validate({**result.result, "audit_id": result.audit_id})
