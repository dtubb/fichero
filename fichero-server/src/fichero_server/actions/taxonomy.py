"""Audited actions of the entity taxonomy (`api/routes/entity/taxonomy.py` is their HTTP surface)."""

from __future__ import annotations

from collections.abc import Iterable

from fastapi import HTTPException
from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.db import Database
from fichero_server.models import entity_taxonomy as tx
from fichero_server.models.category_membership import Basis, CategoryMembership, Kind
from fichero_server.models.knowledge import KnowledgeEntity


def _entity(db: Database, entity_id: str) -> KnowledgeEntity:
    entity = db.get(KnowledgeEntity, entity_id)
    if entity is None:
        raise HTTPException(404, f"Entity not found: {entity_id}")
    return entity


class KindsBody(BaseModel):
    kinds: list[Kind] = Field(max_length=16)


class KindsParams(KindsBody):
    entity_id: str = Field(max_length=200)


class MembershipBody(BaseModel):
    category_key: str = Field(max_length=500)
    basis: Basis | None = None
    source_word: str | None = Field(default=None, max_length=500)


class MembershipParams(MembershipBody):
    entity_id: str = Field(max_length=200)


class DecisionBody(BaseModel):
    category_key: str = Field(max_length=500)
    accept: bool


class DecisionParams(DecisionBody):
    entity_id: str = Field(max_length=200)


def _is_model(ctx: ActionContext) -> bool:
    """A run's account and the agent's MCP surface are a model's: it proposes, and a person decides."""
    return bool(ctx.run_id or ctx.via_mcp)


def _refuse(exc: tx.TaxonomyError) -> HTTPException:
    return HTTPException(422, str(exc))


def _snap(entity: KnowledgeEntity) -> dict:
    return {"entity_id": entity.id, "kinds": list(entity.kinds), "memberships": [m.model_dump(mode="json") for m in entity.memberships]}


def _spec(entity: KnowledgeEntity, before: dict, emit: str) -> ChangeSpec:
    return ChangeSpec(domains=["entity"], target_ids=[entity.id], entity_ids=[entity.id], before=before,
                      after=_snap(entity), emit_type=emit)


def _invert(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    """Undo any of these by putting back the kinds and memberships the entity had."""
    if not before or not after:
        return None
    return ("taxonomy.restore", {"entity_id": after["entity_id"], "kinds": before["kinds"],
                                 "memberships": before["memberships"]})


class RestoreParams(BaseModel):
    entity_id: str = Field(max_length=200)
    kinds: list[str] = Field(max_length=16)
    memberships: list[dict] = Field(max_length=1000)


@action("taxonomy.restore", RestoreParams, domains=["entity"], undoable=True, invert=_invert)
def _restore(db: Database, params: RestoreParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    if not ctx.is_undo:
        raise HTTPException(403, "taxonomy.restore only puts back what an earlier step held; it is reached by undo alone")
    entity = _entity(db, params.entity_id)
    before = _snap(entity)
    try:
        entity.kinds = tx.check_kinds(params.kinds)
    except tx.TaxonomyError as exc:
        raise _refuse(exc) from exc
    entity.memberships = [CategoryMembership.model_validate(m) for m in params.memberships]
    db.save(entity)
    return _snap(entity), _spec(entity, before, "entity.updated")


@action("taxonomy.set_kinds", KindsParams, domains=["entity"], undoable=True, invert=_invert)
def _set_kinds(db: Database, params: KindsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    entity = _entity(db, params.entity_id)
    before = _snap(entity)
    try:
        tx.set_kinds(entity, params.kinds)
    except tx.TaxonomyError as exc:
        raise _refuse(exc) from exc
    db.save(entity)
    return _snap(entity), _spec(entity, before, "entity.updated")


@action("taxonomy.propose_membership", MembershipParams, domains=["entity"], undoable=True, invert=_invert)
def _propose(db: Database, params: MembershipParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    entity = _entity(db, params.entity_id)
    before = _snap(entity)
    maker = "model" if _is_model(ctx) else "person"
    try:
        tx.propose_membership(db, entity, params.category_key, maker=maker, basis=params.basis,
                              source_word=params.source_word)
    except tx.TaxonomyError as exc:
        raise _refuse(exc) from exc
    db.save(entity)
    return _snap(entity), _spec(entity, before, "entity.updated")


@action("taxonomy.decide_membership", DecisionParams, domains=["entity"], undoable=True, invert=_invert)
def _decide(db: Database, params: DecisionParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    if _is_model(ctx):
        raise HTTPException(403, "a person decides a membership; a model only proposes")
    entity = _entity(db, params.entity_id)
    before = _snap(entity)
    try:
        tx.decide_membership(entity, params.category_key, accept=params.accept, by=ctx.actor)
    except tx.TaxonomyError as exc:
        raise _refuse(exc) from exc
    db.save(entity)
    return _snap(entity), _spec(entity, before, "entity.updated")


def decide_category(db: Database, category_key: str, accept: bool, entities: Iterable[KnowledgeEntity], ctx: ActionContext) -> dict:
    """Accept or reject every proposal in a category and beneath it, each one an audited decision; the tree is read once."""
    tx.category_or_refuse(db, category_key)
    keys = tx.under(db, category_key)
    decided: list[str] = []
    audit_ids: list[str] = []
    for entity in entities:
        proposals = [m.category_key for m in entity.memberships if m.state == "proposed" and m.category_key in keys]
        for key in proposals:
            audit_ids.append(registry.invoke(
                db, "taxonomy.decide_membership", {"entity_id": entity.id, "category_key": key, "accept": accept}, ctx).audit_id)
        if proposals:
            decided.append(entity.id)
    return {"decided": decided, "audit_ids": audit_ids}
