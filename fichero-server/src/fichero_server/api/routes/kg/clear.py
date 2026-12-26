"""`kg.clear` (#8582): clears a library's, or one folder's, stored knowledge graph in one audited, undoable action.

It removes every stored claim (statement), entity and their mention rows (`kg_mentions` is cleared by `db.delete`).
A folder scope takes the folder and every subfolder under it: a claim goes when its source page is in that tree, and
an entity goes only when every one of its source documents is. A merge candidate is computed on read, so it goes with
the rows it was read from; nothing is cleared for it. Rows a person confirmed stay: a claim `curated` or
`provenance_kind=human`, an entity `verified`, and any entity a remaining claim names. `include_edits` clears those too.
No storage snapshot is taken: the action records each removed row in its `before`, and `kg.clear.restore` writes them
back on undo. `preview_clear` runs the same plan without writing anything, so its counts are what a clear would remove.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import request_actor
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.api.routes.claim.claims import _descendant_doc_ids, delete_claim_impl, restore_claim_impl
from fichero_server.db import Database
from fichero_server.db.kg_mentions import claim_mention_rows
from fichero_server.knowledge import entity_vectors
from fichero_server.knowledge.rebuild import rebuild_kg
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
    folder_id: str | None = None


class KgClearRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    include_edits: bool = False
    folder_id: str | None = None


class KgClearRestoreParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entities: list[dict[str, Any]] = []
    claims: list[dict[str, Any]] = []
    deleted_links: list[dict[str, Any]] = []


def _claim_is_confirmed(claim: KnowledgeClaim) -> bool:
    return claim.curation_state == ClaimCurationState.curated or claim.provenance_kind == ProvenanceKind.human


def _plan(db: Database, folder_id: str | None, include_edits: bool):
    """Decide what a clear removes, without writing. Returns (claims to remove, entities to remove, claims kept)."""
    scope = None if folder_id is None else _descendant_doc_ids(db, folder_id)
    all_claims = db.all(KnowledgeClaim)
    scoped = [c for c in all_claims if scope is None or c.source_document_id in scope]
    doomed_claims = [c for c in scoped if include_edits or not _claim_is_confirmed(c)]
    doomed_claim_ids = {c.id for c in doomed_claims}

    # An entity is kept when a claim that stays still names it, whether that claim is in scope or not.
    remaining = [c for c in all_claims if c.id not in doomed_claim_ids]
    named = {row[0] for c in remaining for row in claim_mention_rows(c)}

    doomed_entities: list[KnowledgeEntity] = []
    for entity in db.all(KnowledgeEntity):
        if scope is not None and not (entity.source_document_ids and set(entity.source_document_ids) <= scope):
            continue
        if not include_edits and (entity.curation_state == EntityCurationState.verified or entity.id in named):
            continue
        doomed_entities.append(entity)
    return doomed_claims, doomed_entities, len(scoped) - len(doomed_claims)


def preview_clear(db: Database, folder_id: str | None = None, include_edits: bool = False) -> dict[str, int]:
    """How many claims and entities `kg.clear` would remove for this scope. Read-only: no audit row."""
    doomed_claims, doomed_entities, _ = _plan(db, folder_id, include_edits)
    return {"claims": len(doomed_claims), "entities": len(doomed_entities)}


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
    """Clear the stored graph (or one folder's tree); confirmed rows stay unless `include_edits`."""
    doomed_claims, doomed_entities, kept_claims = _plan(db, params.folder_id, params.include_edits)

    deleted_claims: list[dict[str, Any]] = []
    deleted_links: list[dict[str, Any]] = []
    for claim in doomed_claims:
        before_state, links, _ = delete_claim_impl(db, claim.id)
        deleted_claims.append(before_state)
        deleted_links.extend(links)

    deleted_entities: list[dict[str, Any]] = []
    for entity in doomed_entities:
        deleted_entities.append(entity.model_dump(mode="json"))
        db.delete(entity)
        entity_vectors.remove(db=db, entity_id=entity.id)
    rebuild_kg(db, vectors=False, triples=True)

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
        "kept_claims": kept_claims,
    }, spec


@action("kg.clear.restore", KgClearRestoreParams, domains=["kg"], undoable=False)
def _action_restore_clear(db: Database, params: KgClearRestoreParams, ctx: ActionContext):
    """Write back the rows `kg.clear` removed: entities, claims, links; then re-embed entities and rebuild kg.nt."""
    entities = [KnowledgeEntity.model_validate(snapshot) for snapshot in params.entities]
    for entity in entities:
        db.save(entity)
    if entities:
        db.embed_entities(entities)
    for snapshot in params.claims:
        restore_claim_impl(db, snapshot=snapshot)
    for link in params.deleted_links:
        db.save(KnowledgeClaimLink.model_validate(link))
    rebuild_kg(db, vectors=False, triples=True)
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


router = APIRouter(prefix="/kg/clear")


@router.get("/preview")
def clear_preview(
    folder_id: str | None = Query(default=None),
    include_edits: bool = Query(default=False),
    db: Database = Depends(get_library_database),
) -> dict[str, int]:
    """What a `kg.clear` with this scope would remove. Read-only."""
    return preview_clear(db, folder_id=folder_id, include_edits=include_edits)


@router.post("")
def clear_graph(
    request: KgClearRequest,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> dict[str, Any]:
    """Clear the stored graph (or one folder's tree) in one audited, undoable action; `audit_id` undoes it."""
    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    result = registry.invoke(db, "kg.clear", request.model_dump(mode="json"), ctx)
    return {**result.result, "audit_id": result.audit_id}
