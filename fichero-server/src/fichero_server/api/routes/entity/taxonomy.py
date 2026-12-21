"""The entity taxonomy over the API: the closed kinds, the trees with counts, and an entity's memberships.

`source/structured-data.md` Step 2.2; the rules live in `models/entity_taxonomy.py`. The trees themselves are
made, renamed, moved and retired through `/classifications` (dimensions `thing_category` and `person_category`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.db import Database
from fichero_server.models import entity_taxonomy as tx
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue, KnowledgeEntity

router = APIRouter(prefix="/taxonomy", tags=["taxonomy"])


def _entity(db: Database, entity_id: str) -> KnowledgeEntity:
    entity = db.get(KnowledgeEntity, entity_id)
    if entity is None:
        raise HTTPException(404, f"Entity not found: {entity_id}")
    return entity


@router.get("/kinds", summary="The closed list of kinds")
async def list_kinds() -> dict:
    return {"kinds": [{"kind": k, "stored_as": tx.KIND_STORED_AS[k]} for k in tx.KINDS]}


@router.get("/trees/{tree}", summary="A tree of categories with its counts (accepted, beneath, proposed)")
async def tree_with_counts(tree: ClassificationDimension, db: Database = Depends(get_library_database)) -> dict:
    if tree not in tx.TREES:
        raise HTTPException(422, f"{tree.value} is not a tree of categories")
    counts = tx.counts(db.query(KnowledgeEntity), db, tree)
    rows = sorted((v for v in db.query(ClassificationValue) if v.dimension == tree), key=lambda v: (v.sort_order, v.label))
    return {"tree": tree.value, "categories": [
        {"key": v.key, "label": v.label, "parent_key": v.parent_key, "retired": bool(v.attributes.get("retired")),
         **counts[v.key]} for v in rows]}


class KindsParams(BaseModel):
    entity_id: str
    kinds: list[str]


class MembershipParams(BaseModel):
    entity_id: str
    category_key: str
    basis: str | None = None
    source_word: str | None = None


class DecisionParams(BaseModel):
    entity_id: str
    category_key: str
    accept: bool


def _refuse(exc: tx.TaxonomyError) -> HTTPException:
    return HTTPException(422, str(exc))


def _snap(entity: KnowledgeEntity) -> dict:
    return {"kinds": list(entity.kinds), "memberships": [m.model_dump(mode="json") for m in entity.memberships]}


def _spec(entity: KnowledgeEntity, before: dict, emit: str) -> ChangeSpec:
    return ChangeSpec(domains=["entity"], target_ids=[entity.id], entity_ids=[entity.id], before=before,
                      after=_snap(entity), emit_type=emit)


@action("taxonomy.set_kinds", KindsParams, domains=["entity"])
def _set_kinds(db: Database, params: KindsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    entity = _entity(db, params.entity_id)
    before = _snap(entity)
    try:
        tx.set_kinds(entity, params.kinds)
    except tx.TaxonomyError as exc:
        raise _refuse(exc) from exc
    db.save(entity)
    return _snap(entity), _spec(entity, before, "entity.updated")


@action("taxonomy.propose_membership", MembershipParams, domains=["entity"])
def _propose(db: Database, params: MembershipParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    entity = _entity(db, params.entity_id)
    before = _snap(entity)
    # A run's account is a model's: it proposes, and a person decides.
    maker = "model" if ctx.run_id else "person"
    try:
        tx.propose_membership(db, entity, params.category_key, maker=maker, basis=params.basis,
                              source_word=params.source_word)
    except tx.TaxonomyError as exc:
        raise _refuse(exc) from exc
    db.save(entity)
    return _snap(entity), _spec(entity, before, "entity.updated")


@action("taxonomy.decide_membership", DecisionParams, domains=["entity"])
def _decide(db: Database, params: DecisionParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    if ctx.run_id:
        raise HTTPException(403, "a person decides a membership; a model only proposes")
    entity = _entity(db, params.entity_id)
    before = _snap(entity)
    try:
        tx.decide_membership(entity, params.category_key, accept=params.accept, by=ctx.actor)
    except tx.TaxonomyError as exc:
        raise _refuse(exc) from exc
    db.save(entity)
    return _snap(entity), _spec(entity, before, "entity.updated")


@router.put("/entities/{entity_id}/kinds", summary="Set an entity's kinds (a subset of the closed list)")
async def put_kinds(entity_id: str, kinds: list[str], db: Database = Depends(get_library_database_for_write),
                    ctx: ActionContext = Depends(action_context)) -> dict:
    return registry.invoke(db, "taxonomy.set_kinds", {"entity_id": entity_id, "kinds": kinds}, ctx).result


@router.post("/entities/{entity_id}/memberships", summary="Propose an entity into a category")
async def post_membership(entity_id: str, body: MembershipParams, db: Database = Depends(get_library_database_for_write),
                          ctx: ActionContext = Depends(action_context)) -> dict:
    return registry.invoke(db, "taxonomy.propose_membership", {**body.model_dump(), "entity_id": entity_id}, ctx).result


@router.post("/entities/{entity_id}/memberships/decision", summary="Accept or reject a proposed membership")
async def post_decision(entity_id: str, body: DecisionParams, db: Database = Depends(get_library_database_for_write),
                        ctx: ActionContext = Depends(action_context)) -> dict:
    return registry.invoke(db, "taxonomy.decide_membership", {**body.model_dump(), "entity_id": entity_id}, ctx).result
