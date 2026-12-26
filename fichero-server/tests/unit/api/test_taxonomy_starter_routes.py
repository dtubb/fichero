"""etp.taxonomy: a starter tree is imported through the audited create action, once; the route's decision path works."""

import fichero_server.actions.taxonomy  # noqa: F401  (registers the actions)
import fichero_server.api.routes.document.classifications  # noqa: F401  (registers classification.create)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.knowledge import starter_trees
from fichero_server.models.knowledge import ClassificationValue, KnowledgeEntity

ui = ActionContext(actor="ui", library_path="/lib/test.fichero")


def test_import_goes_through_the_audited_create_action_once(db):
    create = lambda req: registry.invoke(db, "classification.create", req, ui)  # noqa: E731
    made = starter_trees.import_tree(db, "aat_objects", "es", create=create)
    assert "aat_objects.statues" in made
    assert starter_trees.import_tree(db, "aat_objects", create=create) == []
    albs = [v for v in db.query(ClassificationValue) if v.key == "aat_objects.albs"][0]
    assert albs.label == "Albas" and albs.parent_key == "aat_objects.vestments"


def test_a_proposal_into_an_imported_branch_is_decided_by_a_person(db):
    starter_trees.import_tree(db, "aat_objects", create=lambda req: registry.invoke(db, "classification.create", req, ui))
    e = KnowledgeEntity(canonical_name="a chasuble")
    db.save(e)
    registry.invoke(db, "taxonomy.set_kinds", {"entity_id": e.id, "kinds": ["object"]}, ui)
    registry.invoke(db, "taxonomy.propose_membership", {"entity_id": e.id, "category_key": "aat_objects.chasubles"}, ui)
    out = registry.invoke(db, "taxonomy.decide_membership",
                          {"entity_id": e.id, "category_key": "aat_objects.chasubles", "accept": True}, ui).result
    assert out["memberships"][0]["state"] == "accepted"


def test_import_marks_the_getty_equivalent_where_there_is_one(db):
    starter_trees.import_tree(db, "aat_objects", create=lambda req: registry.invoke(db, "classification.create", req, ui))
    by_key = {v.key: v for v in db.query(ClassificationValue)}
    statues = by_key["aat_objects.statues"]
    assert statues.attributes["la:equivalent"].endswith("/300047600") and statues.attributes["starter"] == "aat_objects"
    assert "la:equivalent" not in by_key["aat_objects.albs"].attributes


def test_a_category_decision_covers_the_proposals_beneath_it_and_nothing_else(db):
    from fichero_server.actions.taxonomy import decide_category

    for key, parent in (("tools", None), ("spades", "tools"), ("books", None)):
        db.save(ClassificationValue(dimension="thing_category", key=key, label=key, parent_key=parent))
    es = [KnowledgeEntity(canonical_name=n) for n in ("a", "b", "c")]
    for e, key in zip(es, ("tools", "spades", "books")):
        db.save(e)
        registry.invoke(db, "taxonomy.set_kinds", {"entity_id": e.id, "kinds": ["object"]}, ui)
        registry.invoke(db, "taxonomy.propose_membership", {"entity_id": e.id, "category_key": key}, ui)
    out = decide_category(db, "tools", [db.get(KnowledgeEntity, e.id) for e in es],
                          lambda eid, key: registry.invoke(db, "taxonomy.decide_membership", {"entity_id": eid, "category_key": key, "accept": True}, ui).audit_id)
    assert out["decided"] == [es[0].id, es[1].id] and len(out["audit_ids"]) == 2
    assert [db.get(KnowledgeEntity, e.id).memberships[0].state for e in es] == ["accepted", "accepted", "proposed"]


def test_a_model_or_agent_never_imports_a_starter_tree(db):
    import asyncio

    import pytest
    from fastapi import HTTPException

    from fichero_server.api.routes.entity.taxonomy import import_starter_tree

    for ctx in (ActionContext(actor="model", library_path="/lib/test.fichero", run_id="r1"),
                ActionContext(actor="agent", library_path="/lib/test.fichero", via_mcp=True)):
        with pytest.raises(HTTPException) as e:
            asyncio.run(import_starter_tree("aat_objects", "en", db, ctx))
        assert e.value.status_code == 403
    assert [v for v in db.query(ClassificationValue) if v.key.startswith("aat_objects.")] == []
