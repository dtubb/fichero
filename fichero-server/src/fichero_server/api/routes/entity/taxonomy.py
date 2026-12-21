"""The entity taxonomy over the API: the closed kinds, the trees with counts, and an entity's memberships.

`source/structured-data.md` Step 2.2; the rules live in `models/entity_taxonomy.py`. The trees themselves are
made, renamed, moved and retired through `/classifications` (dimensions `thing_category` and `person_category`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.actions.taxonomy import MembershipParams, DecisionParams
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.db import Database
from fichero_server.knowledge import starter_trees
from fichero_server.knowledge.trash_visibility import visible_entities
from fichero_server.models import entity_taxonomy as tx
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue, KnowledgeEntity

router = APIRouter(prefix="/taxonomy", tags=["taxonomy"])


@router.get("/kinds", summary="The closed list of kinds")
async def list_kinds() -> dict:
    return {"kinds": [{"kind": k, "stored_as": tx.KIND_STORED_AS[k]} for k in tx.KINDS]}


@router.get("/trees/{tree}", summary="A tree of categories with its counts (accepted, beneath, proposed)")
async def tree_with_counts(tree: ClassificationDimension, db: Database = Depends(get_library_database)) -> dict:
    if tree not in tx.TREES:
        raise HTTPException(422, f"{tree.value} is not a tree of categories")
    counts = tx.counts(visible_entities(db, db.query(KnowledgeEntity)), db, tree)
    rows = sorted((v for v in db.query(ClassificationValue) if v.dimension == tree), key=lambda v: (v.sort_order, v.label))
    return {"tree": tree.value, "categories": [
        {"key": v.key, "label": v.label, "parent_key": v.parent_key, "retired": bool(v.attributes.get("retired")),
         **counts[v.key]} for v in rows]}


@router.put("/entities/{entity_id}/kinds", summary="Set an entity's kinds (a subset of the closed list)")
async def put_kinds(entity_id: str, kinds: list[str], db: Database = Depends(get_library_database_for_write),
                    ctx: ActionContext = Depends(action_context)) -> dict:
    r = registry.invoke(db, "taxonomy.set_kinds", {"entity_id": entity_id, "kinds": kinds}, ctx)
    return {**r.result, "audit_id": r.audit_id}


@router.post("/entities/{entity_id}/memberships", summary="Propose an entity into a category")
async def post_membership(entity_id: str, body: MembershipParams, db: Database = Depends(get_library_database_for_write),
                          ctx: ActionContext = Depends(action_context)) -> dict:
    r = registry.invoke(db, "taxonomy.propose_membership", {**body.model_dump(), "entity_id": entity_id}, ctx)
    return {**r.result, "audit_id": r.audit_id}


@router.post("/entities/{entity_id}/memberships/decision", summary="Accept or reject a proposed membership")
async def post_decision(entity_id: str, body: DecisionParams, db: Database = Depends(get_library_database_for_write),
                        ctx: ActionContext = Depends(action_context)) -> dict:
    r = registry.invoke(db, "taxonomy.decide_membership", {**body.model_dump(), "entity_id": entity_id}, ctx)
    return {**r.result, "audit_id": r.audit_id}


@router.get("/starter-trees", summary="The starter trees the app carries (offered, never imposed)")
async def list_starter_trees() -> dict:
    return {"trees": [{"id": t["id"], "tree": t["tree"], "title": t["title"], "categories": len(t["categories"])}
                      for t in starter_trees.available()]}


@router.post("/starter-trees/{tree_id}/import", summary="Copy a starter tree into the project's own tree")
async def import_starter_tree(tree_id: str, lang: str = "en", db: Database = Depends(get_library_database_for_write),
                              ctx: ActionContext = Depends(action_context)) -> dict:
    audit_ids: list[str] = []
    try:
        made = starter_trees.import_tree(
            db, tree_id, lang, create=lambda req: audit_ids.append(registry.invoke(db, "classification.create", req, ctx).audit_id))
    except tx.TaxonomyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"created": made, "audit_ids": audit_ids}


@router.post("/categories/{category_key}/decision", summary="Accept or reject every proposal in a category and beneath it")
async def decide_category(category_key: str, accept: bool, db: Database = Depends(get_library_database_for_write),
                          ctx: ActionContext = Depends(action_context)) -> dict:
    tx.category_or_refuse(db, category_key)
    decided, audit_ids = [], []
    for entity in visible_entities(db, db.query(KnowledgeEntity)):
        keys = tx.under(db, category_key)
        if any(m.state == "proposed" and m.category_key in keys for m in entity.memberships):
            for m in [m for m in entity.memberships if m.state == "proposed" and m.category_key in keys]:
                audit_ids.append(registry.invoke(
                    db, "taxonomy.decide_membership",
                    {"entity_id": entity.id, "category_key": m.category_key, "accept": accept}, ctx).audit_id)
            decided.append(entity.id)
    return {"decided": decided, "audit_ids": audit_ids}
