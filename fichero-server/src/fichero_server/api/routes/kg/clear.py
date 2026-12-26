"""`kg.clear` (#8582): clears a library's stored knowledge graph in one audited, undoable action.

It removes every stored claim (statement), entity and their mention rows (`kg_mentions` is cleared by `db.delete`).
A merge candidate is computed on read, so it goes with the rows it was read from; nothing is cleared for it. Rows a
person confirmed stay: a claim `curated` or `provenance_kind=human`, an entity `verified`, and any entity a kept claim
names. `include_edits` clears those too. No storage snapshot is taken: the action records each removed row in its
`before`, and `kg.clear.restore` writes them back on undo.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.api.routes.claim.claims import delete_claim_impl, restore_claim_impl
from fichero_server.db import Database
from fichero_server.db.kg_mentions import claim_mention_rows
from fichero_server.models.knowledge import (
    ClaimCurationState,
    EntityCurationState,
    KnowledgeClaim,
    KnowledgeClaimLink,
    KnowledgeEntity,
    ProvenanceKind,
)


class KgClearParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include_edits: bool = False


class KgClearRestoreParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entities: list[dict[str, Any]] = []
    claims: list[dict[str, Any]] = []
    deleted_links: list[dict[str, Any]] = []


def _claim_is_confirmed(claim: KnowledgeClaim) -> bool:
    return claim.curation_state == ClaimCurationState.curated or claim.provenance_kind == ProvenanceKind.human


def _invert_clear(before: dict | None, after: dict | None, ctx: ActionContext):
    if not before or not (before.get("claims") or before.get("entities")):
        return None
    return (
        "kg.clear.restore",
        {
            "entities": before.get("entities", []),
            "claims": before.get("claims", []),
            "deleted_links": before.get("deleted_links", []),
        },
    )


@action("kg.clear", KgClearParams, domains=["kg"], undoable=True, invert=_invert_clear)
def _action_clear(db: Database, params: KgClearParams, ctx: ActionContext):
    """Clear the stored graph; confirmed rows stay unless `include_edits`."""
    claims = db.all(KnowledgeClaim)
    kept_claims = [] if params.include_edits else [c for c in claims if _claim_is_confirmed(c)]
    kept_claim_ids = {c.id for c in kept_claims}
    kept_entity_ids = {row[0] for c in kept_claims for row in claim_mention_rows(c)}

    deleted_claims: list[dict[str, Any]] = []
    deleted_links: list[dict[str, Any]] = []
    for claim in claims:
        if claim.id in kept_claim_ids:
            continue
        before_state, links, _ = delete_claim_impl(db, claim.id)
        deleted_claims.append(before_state)
        deleted_links.extend(links)

    deleted_entities: list[dict[str, Any]] = []
    for entity in db.all(KnowledgeEntity):
        keep = not params.include_edits and (
            entity.curation_state == EntityCurationState.verified or entity.id in kept_entity_ids
        )
        if keep:
            continue
        deleted_entities.append(entity.model_dump(mode="json"))
        db.delete(entity)

    spec = ChangeSpec(
        domains=["kg"],
        target_ids=[row["id"] for row in deleted_claims + deleted_entities],
        before={"entities": deleted_entities, "claims": deleted_claims, "deleted_links": deleted_links},
        after={"deleted_claims": len(deleted_claims), "deleted_entities": len(deleted_entities)},
        emit_type="kg.cleared",
        claim_ids=[row["id"] for row in deleted_claims],
        entity_ids=[row["id"] for row in deleted_entities],
    )
    return {
        "deleted_claims": len(deleted_claims),
        "deleted_entities": len(deleted_entities),
        "kept_claims": len(kept_claim_ids),
    }, spec


@action("kg.clear.restore", KgClearRestoreParams, domains=["kg"], undoable=False)
def _action_restore_clear(db: Database, params: KgClearRestoreParams, ctx: ActionContext):
    """Write back the rows `kg.clear` removed: entities first, then claims and their links."""
    for snapshot in params.entities:
        db.save(KnowledgeEntity.model_validate(snapshot))
    for snapshot in params.claims:
        restore_claim_impl(db, snapshot=snapshot)
    for link in params.deleted_links:
        db.save(KnowledgeClaimLink.model_validate(link))
    spec = ChangeSpec(
        domains=["kg"],
        target_ids=[row["id"] for row in params.claims + params.entities],
        before=None,
        after={"restored_claims": len(params.claims), "restored_entities": len(params.entities)},
        emit_type="kg.restored",
        claim_ids=[row["id"] for row in params.claims],
        entity_ids=[row["id"] for row in params.entities],
    )
    return {"restored_claims": len(params.claims), "restored_entities": len(params.entities)}, spec
