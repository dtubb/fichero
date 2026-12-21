"""Audited actions of the entity taxonomy (`api/routes/entity/taxonomy.py` is their HTTP surface)."""

from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.models import entity_taxonomy as tx
from fichero_server.models.knowledge import KnowledgeEntity


def _entity(db: Database, entity_id: str) -> KnowledgeEntity:
    entity = db.get(KnowledgeEntity, entity_id)
    if entity is None:
        raise HTTPException(404, f"Entity not found: {entity_id}")
    return entity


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
