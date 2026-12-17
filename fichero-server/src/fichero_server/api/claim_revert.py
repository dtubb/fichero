"""`claim.revert`: a statement goes back to the version before a revision (#7972).

The action is audited and undoable (its inverse restores the statement as it was before the revert), and the revert is
itself a revision. It lives beside the routes, not in them, so the route modules hold no audited actions.
"""

from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.api.routes.claim.claims import _emit_claim_change_spec, _invert_patch_claim, _resolved_claim_dict
from fichero_server.db import Database
from fichero_server.models.knowledge import KnowledgeClaim


class ClaimRevertParams(BaseModel):
    """Params for claim.revert: go back to the version before `revision_id`."""

    claim_id: str
    revision_id: str


@action(
    "claim.revert",
    ClaimRevertParams,
    domains=["claim"],
    undoable=True,
    invert=_invert_patch_claim,
)
def _action_revert_claim(db: Database, params: ClaimRevertParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.knowledge.statement_revisions import revert_statement

    before = db.get(KnowledgeClaim, params.claim_id)
    if before is None:
        raise HTTPException(status_code=404, detail=f"Claim not found: {params.claim_id}")
    snapshot = before.model_dump(mode="json")
    try:
        claim = revert_statement(db, params.claim_id, params.revision_id, by=ctx.actor)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _resolved_claim_dict(claim), ChangeSpec(
        domains=["claim"],
        target_ids=[claim.id],
        before=snapshot,
        after=claim.model_dump(mode="json"),
        emit_type="claim.updated",
        claim_ids=[claim.id],
        entity_ids=list(claim.entity_ids or []),
        emit_fn=_emit_claim_change_spec,
    )
