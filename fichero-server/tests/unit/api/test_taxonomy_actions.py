"""The taxonomy actions: kinds, a proposal, a decision; a run's account only proposes."""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import fichero_server.actions.taxonomy  # noqa: F401  (registers the actions)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue, KnowledgeEntity

LIB = "/lib/test.fichero"


def _setup(db):
    db.save(ClassificationValue(dimension=ClassificationDimension.thing_category, key="tools", label="Tools"))
    e = KnowledgeEntity(canonical_name="a spade")
    db.save(e)
    return e.id


def test_kinds_proposal_and_decision(db):
    eid = _setup(db)
    ui = ActionContext(actor="ui", library_path=LIB)
    registry.invoke(db, "taxonomy.set_kinds", {"entity_id": eid, "kinds": ["object"]}, ui)
    out = registry.invoke(db, "taxonomy.propose_membership", {"entity_id": eid, "category_key": "tools"}, ui).result
    assert out["memberships"][0]["state"] == "proposed"
    out = registry.invoke(db, "taxonomy.decide_membership",
                          {"entity_id": eid, "category_key": "tools", "accept": True}, ui).result
    assert out["memberships"][0]["state"] == "accepted"


def test_a_run_proposes_but_never_decides_and_invents_nothing(db):
    eid = _setup(db)
    run = ActionContext(actor="model", library_path=LIB, run_id="r1")
    out = registry.invoke(db, "taxonomy.propose_membership", {"entity_id": eid, "category_key": "tools"}, run).result
    assert out["memberships"][0]["maker"] == "model"
    with pytest.raises(HTTPException) as e:
        registry.invoke(db, "taxonomy.decide_membership",
                        {"entity_id": eid, "category_key": "tools", "accept": True}, run)
    assert e.value.status_code == 403
    with pytest.raises(HTTPException) as e:
        registry.invoke(db, "taxonomy.propose_membership", {"entity_id": eid, "category_key": "Thing > Tool"}, run)
    assert e.value.status_code == 422


def test_an_unknown_kind_is_refused(db):
    eid = _setup(db)
    with pytest.raises(ValidationError):
        registry.invoke(db, "taxonomy.set_kinds", {"entity_id": eid, "kinds": ["thing"]},
                        ActionContext(actor="ui", library_path=LIB))
    assert db.get(KnowledgeEntity, eid).kinds == []


def test_restore_is_reached_by_undo_alone(db):
    eid = _setup(db)
    run = ActionContext(actor="model", library_path=LIB, run_id="r1")
    forged = {"entity_id": eid, "kinds": [], "memberships": [
        {"category_key": "tools", "state": "accepted", "maker": "person", "decided_by": "the historian"}]}
    for ctx in (run, ActionContext(actor="ui", library_path=LIB), ActionContext(actor="agent", library_path=LIB, via_mcp=True)):
        with pytest.raises(HTTPException) as e:
            registry.invoke(db, "taxonomy.restore", forged, ctx)
        assert e.value.status_code == 403
    assert db.get(KnowledgeEntity, eid).memberships == []


def test_undo_puts_back_the_kinds_and_memberships(db):
    eid = _setup(db)
    ui = ActionContext(actor="ui", library_path=LIB)
    done = registry.invoke(db, "taxonomy.propose_membership", {"entity_id": eid, "category_key": "tools"}, ui)
    from fichero_server.actions.undo import undo_set

    undo_set(db, [done.audit_id], ui)
    assert db.get(KnowledgeEntity, eid).memberships == []


def test_the_agent_account_over_mcp_proposes_but_never_decides(db):
    eid = _setup(db)
    agent = ActionContext(actor="agent", library_path=LIB, via_mcp=True)
    out = registry.invoke(db, "taxonomy.propose_membership", {"entity_id": eid, "category_key": "tools"}, agent).result
    assert out["memberships"][0]["maker"] == "model"
    with pytest.raises(HTTPException) as e:
        registry.invoke(db, "taxonomy.decide_membership", {"entity_id": eid, "category_key": "tools", "accept": True}, agent)
    assert e.value.status_code == 403


def _two_levels(db):
    import fichero_server.api.routes.document.classifications  # noqa: F401  (registers classification.*)

    top = ClassificationValue(dimension=ClassificationDimension.thing_category, key="tools", label="Tools")
    low = ClassificationValue(dimension=ClassificationDimension.thing_category, key="spades", label="Spades", parent_key="tools")
    db.save(top)
    db.save(low)
    return top, low


def test_a_model_or_agent_never_edits_a_category(db):
    top, _ = _two_levels(db)
    for ctx in (ActionContext(actor="model", library_path=LIB, run_id="r1"),
                ActionContext(actor="agent", library_path=LIB, via_mcp=True)):
        with pytest.raises(HTTPException) as e:
            registry.invoke(db, "classification.patch", {"value_id": top.id, "label": "Gear"}, ctx)
        assert e.value.status_code == 403
    assert db.get(ClassificationValue, top.id).label == "Tools"
    ui = ActionContext(actor="ui", library_path=LIB)
    assert registry.invoke(db, "classification.patch", {"value_id": top.id, "label": "Gear"}, ui).result["label"] == "Gear"


def test_a_category_cannot_move_under_itself_or_its_descendant(db):
    top, low = _two_levels(db)
    ui = ActionContext(actor="ui", library_path=LIB)
    for value, parent in ((top, "spades"), (top, "tools")):
        with pytest.raises(HTTPException) as e:
            registry.invoke(db, "classification.patch", {"value_id": value.id, "parent_key": parent}, ui)
        assert e.value.status_code == 422
    assert db.get(ClassificationValue, top.id).parent_key is None


def test_a_model_or_agent_never_deletes_a_category(db):
    top, _ = _two_levels(db)
    for ctx in (ActionContext(actor="model", library_path=LIB, run_id="r1"),
                ActionContext(actor="agent", library_path=LIB, via_mcp=True)):
        with pytest.raises(HTTPException) as e:
            registry.invoke(db, "classification.delete", {"value_id": top.id}, ctx)
        assert e.value.status_code == 403
    assert db.get(ClassificationValue, top.id) is not None


def test_a_classification_snapshot_is_put_back_by_undo_alone(db):
    import fichero_server.api.routes.document.classifications  # noqa: F401  (registers classification.*)

    forged = {"id": "forged", "dimension": "thing_category", "key": "forged", "label": "Forged"}
    for ctx in (ActionContext(actor="model", library_path=LIB, run_id="r1"), ActionContext(actor="ui", library_path=LIB),
                ActionContext(actor="agent", library_path=LIB, via_mcp=True)):
        for name, params in (("classification.restore", {"snapshot": forged}),
                             ("classification.reapply_copy", {"values": [forged], "documents": []})):
            with pytest.raises(HTTPException) as e:
                registry.invoke(db, name, params, ctx)
            assert e.value.status_code == 403
    assert db.get(ClassificationValue, "forged") is None


def test_a_model_or_agent_never_creates_a_category(db):
    import fichero_server.api.routes.document.classifications  # noqa: F401  (registers classification.*)

    for ctx in (ActionContext(actor="model", library_path=LIB, run_id="r1"),
                ActionContext(actor="agent", library_path=LIB, via_mcp=True)):
        for dim in ("thing_category", "person_category"):
            with pytest.raises(HTTPException) as e:
                registry.invoke(db, "classification.create", {"dimension": dim, "key": "statues", "label": "Statues"}, ctx)
            assert e.value.status_code == 403
    assert [v for v in db.query(ClassificationValue) if v.key == "statues"] == []
    ui = ActionContext(actor="ui", library_path=LIB)
    assert registry.invoke(db, "classification.create",
                           {"dimension": "thing_category", "key": "statues", "label": "Statues"}, ui).result["key"] == "statues"
