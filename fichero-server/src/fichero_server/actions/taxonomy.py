"""Audited actions of the entity taxonomy (`api/routes/entity/taxonomy.py` is their HTTP surface)."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from fastapi import HTTPException
from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.models import entity_taxonomy as tx
from fichero_server.models.category_membership import Basis, CategoryMembership, Kind
from fichero_server.models.knowledge import ClassificationValue, KnowledgeEntity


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


def decide_category(db: Database, category_key: str, entities: Iterable[KnowledgeEntity], decide: Callable[[str, str], str]) -> dict:
    """Accept or reject every proposal in a category and beneath it; `decide(entity_id, key)` makes one audited decision and returns its audit id."""
    tx.category_or_refuse(db, category_key)
    keys = tx.under(db, category_key)
    decided: list[str] = []
    audit_ids: list[str] = []
    for entity in entities:
        proposals = [m.category_key for m in entity.memberships if m.state == "proposed" and m.category_key in keys]
        for key in proposals:
            audit_ids.append(decide(entity.id, key))
        if proposals:
            decided.append(entity.id)
    return {"decided": decided, "audit_ids": audit_ids}


class MergeParams(BaseModel):
    source_key: str = Field(max_length=500)
    target_key: str = Field(max_length=500)


class _EntitySnap(BaseModel):
    entity_id: str = Field(max_length=200)
    kinds: list[str] = Field(max_length=16)
    memberships: list[dict] = Field(max_length=1000)


class _MergeSnapshot(BaseModel):
    source: dict
    children: list[dict] = Field(max_length=5000)
    entities: list[_EntitySnap] = Field(max_length=100000)


class MergeRestoreParams(BaseModel):
    snapshot: _MergeSnapshot


def _value_snap(value: ClassificationValue) -> dict:
    return value.model_dump(mode="json")


@action("classification.merge", MergeParams, domains=["entity", "classification"], undoable=True, person_confirms=True,
        invert=lambda before, after, ctx: ("classification.merge_restore", {"snapshot": before}) if before else None)
def _merge(db: Database, params: MergeParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Repoint a category's members and children into another, remove it; one undo puts every touched row back."""
    if _is_model(ctx):
        raise HTTPException(403, "a person merges a category; a model proposes into them and never merges one")
    try:
        source = tx.category_or_refuse(db, params.source_key)
        target = tx.category_or_refuse(db, params.target_key)
        if source.dimension != target.dimension:
            raise tx.TaxonomyError("a category merges only into a category of the same tree")
        if params.target_key in tx.under(db, params.source_key):
            raise tx.TaxonomyError(f"{params.target_key!r} is beneath {params.source_key!r}; it cannot take its parent's members")
    except tx.TaxonomyError as exc:
        raise _refuse(exc) from exc
    # ponytail: every entity is read to find the members; an index on memberships is the upgrade path past a few thousand.
    touched = [e for e in db.query(KnowledgeEntity) if any(m.category_key == source.key for m in e.memberships)]
    children = [v for v in db.query(ClassificationValue, dimension=source.dimension) if v.parent_key == source.key]
    before = {"source": _value_snap(source), "children": [_value_snap(c) for c in children],
              "entities": [_snap(e) for e in touched]}
    for entity in touched:
        held = {m.category_key for m in entity.memberships}
        kept = []
        for m in entity.memberships:
            if m.category_key != source.key:
                kept.append(m)
            elif target.key not in held:
                kept.append(m.model_copy(update={"category_key": target.key}))
                held.add(target.key)
        entity.memberships = kept
        db.save(entity)
    for child in children:
        child.parent_key = target.key
        db.save(child)
    db.delete(source)
    after = {"target": target.key, "entity_ids": [e.id for e in touched]}
    return after, ChangeSpec(domains=["entity", "classification"], target_ids=[target.id],
                             entity_ids=[e.id for e in touched], before=before, after=after,
                             emit_type="classification.updated")


@action("classification.merge_restore", MergeRestoreParams, domains=["entity", "classification"])
def _merge_restore(db: Database, params: MergeRestoreParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Put a merged category, its children and every touched entity back exactly; reached by undo alone."""
    if not ctx.is_undo:
        raise HTTPException(403, "classification.merge_restore only puts back what a merge changed; it is reached by undo alone")
    snap = params.snapshot
    db.save(ClassificationValue(**snap.source))
    for child in snap.children:
        db.save(ClassificationValue(**child))
    for entity_snap in snap.entities:
        entity = _entity(db, entity_snap.entity_id)
        entity.kinds = tx.check_kinds(entity_snap.kinds)
        entity.memberships = [CategoryMembership.model_validate(m) for m in entity_snap.memberships]
        db.save(entity)
    restored = snap.source["id"]
    return {"restored": restored}, ChangeSpec(domains=["entity", "classification"], target_ids=[restored],
                                              entity_ids=[e.entity_id for e in snap.entities],
                                              before=None, after={"restored": restored},
                                              emit_type="classification.created")
