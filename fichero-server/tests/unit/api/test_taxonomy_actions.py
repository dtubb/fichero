"""The taxonomy actions: kinds, a proposal, a decision; a run's account only proposes."""

import pytest
from fastapi import HTTPException

import fichero_server.api.routes.entity.taxonomy  # noqa: F401  (registers the actions)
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
    with pytest.raises(HTTPException) as e:
        registry.invoke(db, "taxonomy.set_kinds", {"entity_id": eid, "kinds": ["thing"]},
                        ActionContext(actor="ui", library_path=LIB))
    assert e.value.status_code == 422
