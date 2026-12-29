"""The entity taxonomy over the API: the closed kinds, the trees with counts, and an entity's memberships.

`source/structured-data.md` Step 2.2; the rules live in `models/entity_taxonomy.py`. The trees themselves are
made, renamed, moved and retired through `/classifications` (dimensions `thing_category` and `person_category`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.actions import taxonomy as taxonomy_actions
from fichero_server.actions.taxonomy import DecisionBody, KindsBody, MembershipBody
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write, whole_library_reader_only
from fichero_server.db import Database
from fichero_server.models import entity_taxonomy as tx
from fichero_server.models.category_membership import CategoryMembership
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue, KnowledgeEntity

router = APIRouter(prefix="/taxonomy", tags=["taxonomy"])

EntityId = Path(max_length=200)


class KindRow(BaseModel):
    kind: str
    stored_as: str | None


class KindList(BaseModel):
    kinds: list[KindRow]


class CategoryRow(BaseModel):
    key: str
    label: str
    parent_key: str | None
    retired: bool
    own: int
    beneath: int
    proposed: int


class TreeWithCounts(BaseModel):
    tree: str
    categories: list[CategoryRow]


class EntityTaxonomy(BaseModel):
    """What an entity carries of the taxonomy after a change, and the audit row that took it."""

    entity_id: str
    kinds: list[str]
    memberships: list[CategoryMembership]
    audit_id: str


class StarterTreeRow(BaseModel):
    id: str
    tree: str
    title: dict[str, str]
    categories: int


class StarterTreeList(BaseModel):
    trees: list[StarterTreeRow]


class ImportedTree(BaseModel):
    created: list[str]
    audit_ids: list[str]


class CategoryDecision(BaseModel):
    decided: list[str]
    audit_ids: list[str]


class CategoryDecisionBody(DecisionBody):
    """A decision over a whole category: `accept` applies to every proposal in it and beneath it."""


@router.get("/kinds", summary="The closed list of kinds", response_model=KindList)
async def list_kinds() -> dict:
    return {"kinds": [{"kind": k, "stored_as": tx.KIND_STORED_AS[k]} for k in tx.KINDS]}


@router.get("/trees/{tree}", dependencies=[Depends(whole_library_reader_only)], summary="A tree of categories with its counts (accepted, beneath, proposed)",
            response_model=TreeWithCounts)
async def tree_with_counts(tree: ClassificationDimension, db: Database = Depends(get_library_database)) -> dict:
    from fichero_server.knowledge.trash_visibility import visible_entities  # on first use: off the app import (#7225)
    if tree not in tx.TREES:
        raise HTTPException(422, f"{tree.value} is not a tree of categories")
    counts = tx.counts(visible_entities(db, db.query(KnowledgeEntity)), db, tree)
    rows = sorted(db.query(ClassificationValue, dimension=tree), key=lambda v: (v.sort_order, v.label))
    return {"tree": tree.value, "categories": [
        {"key": v.key, "label": v.label, "parent_key": v.parent_key, "retired": bool(v.attributes.get("retired")),
         **counts[v.key]} for v in rows]}


def _changed(r) -> dict:
    return {**r.result, "audit_id": r.audit_id}


@router.put("/entities/{entity_id}/kinds", summary="Set an entity's kinds (a subset of the closed list)",
            response_model=EntityTaxonomy)
async def put_kinds(body: KindsBody, entity_id: str = EntityId, db: Database = Depends(get_library_database_for_write),
                    ctx: ActionContext = Depends(action_context)) -> dict:
    return _changed(registry.invoke(db, "taxonomy.set_kinds", {"entity_id": entity_id, **body.model_dump()}, ctx))


@router.post("/entities/{entity_id}/memberships", summary="Propose an entity into a category", response_model=EntityTaxonomy)
async def post_membership(body: MembershipBody, entity_id: str = EntityId,
                          db: Database = Depends(get_library_database_for_write),
                          ctx: ActionContext = Depends(action_context)) -> dict:
    return _changed(registry.invoke(db, "taxonomy.propose_membership", {**body.model_dump(), "entity_id": entity_id}, ctx))


@router.post("/entities/{entity_id}/memberships/decision", summary="Accept or reject a proposed membership",
             response_model=EntityTaxonomy)
async def post_decision(body: DecisionBody, entity_id: str = EntityId,
                        db: Database = Depends(get_library_database_for_write),
                        ctx: ActionContext = Depends(action_context)) -> dict:
    return _changed(registry.invoke(db, "taxonomy.decide_membership", {**body.model_dump(), "entity_id": entity_id}, ctx))


@router.get("/starter-trees", summary="The starter trees the app carries (offered, never imposed)",
            response_model=StarterTreeList)
async def list_starter_trees() -> dict:
    from fichero_server.knowledge import starter_trees  # on first use: off the app import (#7225)
    return {"trees": [{"id": t["id"], "tree": t["tree"], "title": t["title"], "categories": len(t["categories"])}
                      for t in starter_trees.available()]}


@router.post("/starter-trees/{tree_id}/import", summary="Copy a starter tree into the project's own tree",
             response_model=ImportedTree)
async def import_starter_tree(tree_id: str = Path(max_length=200), lang: str = Query("en", max_length=16),
                              db: Database = Depends(get_library_database_for_write),
                              ctx: ActionContext = Depends(action_context)) -> dict:
    from fichero_server.knowledge import starter_trees  # on first use: off the app import (#7225)

    if tree_id not in {t["id"] for t in starter_trees.available()}:
        raise HTTPException(404, f"no starter tree {tree_id!r}")
    audit_ids: list[str] = []
    try:
        made = starter_trees.import_tree(
            db, tree_id, lang, create=lambda req: audit_ids.append(registry.invoke(db, "classification.create", req, ctx).audit_id))
    except tx.TaxonomyError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"created": made, "audit_ids": audit_ids}


@router.post("/category-decision", dependencies=[Depends(whole_library_reader_only)], summary="Accept or reject every proposal in a category and beneath it",
             response_model=CategoryDecision)
async def decide_category(body: CategoryDecisionBody, db: Database = Depends(get_library_database_for_write),
                          ctx: ActionContext = Depends(action_context)) -> dict:
    from fichero_server.knowledge.trash_visibility import visible_entities  # on first use: off the app import (#7225)
    try:
        return taxonomy_actions.decide_category(
            db, body.category_key, visible_entities(db, db.query(KnowledgeEntity)),
            lambda entity_id, key: registry.invoke(
                db, "taxonomy.decide_membership", {"entity_id": entity_id, "category_key": key, "accept": body.accept}, ctx).audit_id)
    except tx.TaxonomyError as exc:
        raise HTTPException(404, str(exc)) from exc
