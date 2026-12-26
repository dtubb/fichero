"""proto.taxonomy.edits-keep-what-rests-on-them: a value whose field is no longer declared on its prototype is kept
and read as "no longer asked"; a value whose field is still declared is not."""

import pytest

from fichero_server.db import Database
from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import ClassificationDimension, ClassificationValue
from fichero_server.models.node_prototypes import effective_node_attributes


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "t.duckdb")
    d.save(ClassificationValue(
        dimension=ClassificationDimension.document_prototype, key="tfolder", label="folder",
        attributes={"title": {"type": "text"}}))
    yield d
    d.close()


def test_a_value_whose_field_is_no_longer_declared_is_kept_and_shown_as_no_longer_asked(db):
    db.save(Document(id="f1", name="f1", path="/f1", doc_type=DocType.folder, prototype_key="tfolder",
                     attributes={"title": "kept", "material": "silk"}))
    out = effective_node_attributes(db, db.get(Document, "f1"))
    assert out["material"]["value"] == "silk"
    assert out["material"]["origin"] == "here"
    assert out["material"]["no_longer_asked"] is True
    assert out["title"]["no_longer_asked"] is False
    assert db.get(Document, "f1").attributes == {"title": "kept", "material": "silk"}


# proto.taxonomy.edits-keep-what-rests-on-them, the merge (#5365): one audited action repoints the members and the
# children of a category into another and removes it; one undo puts every touched entity and child back exactly.
# The old key is not answered here (a later slice).

from fastapi import HTTPException  # noqa: E402

import fichero_server.actions.taxonomy  # noqa: E402,F401  (registers the actions)
from fichero_server.actions.registry import ActionContext, registry  # noqa: E402
from fichero_server.models.category_membership import CategoryMembership  # noqa: E402
from fichero_server.models import ActionAudit  # noqa: E402
from fichero_server.models.knowledge import KnowledgeEntity  # noqa: E402

LIB = "/lib/test.fichero"


def _merge_setup(db):
    def cat(key, parent=None):
        db.save(ClassificationValue(dimension=ClassificationDimension.thing_category, key=key, label=key,
                                    parent_key=parent))
    cat("tools")
    cat("implements", parent="tools")  # a child of the source
    cat("spades")                       # the target
    cat("kept")                         # an unrelated category, untouched

    def member(name, *keys):
        e = KnowledgeEntity(canonical_name=name, kinds=["object"],
                            memberships=[CategoryMembership(category_key=k, state="accepted", maker="person")
                                         for k in keys])
        db.save(e)
        return e
    return member


def test_a_merge_repoints_members_and_children_and_removes_the_source(db):
    member = _merge_setup(db)
    a = member("a spade", "tools")
    b = member("a spade and a rake", "tools", "spades")  # already in the target: one membership, not two
    other = member("a bell", "kept")
    ui = ActionContext(actor="ui", library_path=LIB)

    registry.invoke(db, "classification.merge", {"source_key": "tools", "target_key": "spades"}, ui)

    assert [m.category_key for m in db.get(KnowledgeEntity, a.id).memberships] == ["spades"]
    assert sorted(m.category_key for m in db.get(KnowledgeEntity, b.id).memberships) == ["spades"]
    assert [m.category_key for m in db.get(KnowledgeEntity, other.id).memberships] == ["kept"]
    assert db.query(ClassificationValue, dimension=ClassificationDimension.thing_category, key="tools") == []
    child = db.query(ClassificationValue, dimension=ClassificationDimension.thing_category, key="implements")[0]
    assert child.parent_key == "spades"


def test_one_undo_puts_back_every_touched_entity_and_child_exactly(db):
    member = _merge_setup(db)
    a = member("a spade", "tools")
    b = member("a rake", "tools", "spades")
    before_a = [m.model_dump(mode="json") for m in db.get(KnowledgeEntity, a.id).memberships]
    before_b = [m.model_dump(mode="json") for m in db.get(KnowledgeEntity, b.id).memberships]
    ui = ActionContext(actor="ui", library_path=LIB)
    merged = registry.invoke(db, "classification.merge", {"source_key": "tools", "target_key": "spades"}, ui)
    audit = db.get(ActionAudit, merged.audit_id)

    registry.invoke(db, "classification.merge_restore", {"snapshot": audit.before},
                    ActionContext(actor="ui", library_path=LIB), inverse_of="classification.merge")

    assert [m.model_dump(mode="json") for m in db.get(KnowledgeEntity, a.id).memberships] == before_a
    assert [m.model_dump(mode="json") for m in db.get(KnowledgeEntity, b.id).memberships] == before_b
    assert db.query(ClassificationValue, dimension=ClassificationDimension.thing_category, key="tools")
    assert db.query(ClassificationValue, dimension=ClassificationDimension.thing_category,
                    key="implements")[0].parent_key == "tools"


def test_a_model_never_merges_a_category(db):
    _merge_setup(db)
    run = ActionContext(actor="model", library_path=LIB, run_id="r1")
    with pytest.raises(HTTPException) as err:
        registry.invoke(db, "classification.merge", {"source_key": "tools", "target_key": "spades"}, run)
    assert err.value.status_code == 403


def test_a_category_cannot_merge_into_its_own_child(db):
    _merge_setup(db)
    ui = ActionContext(actor="ui", library_path=LIB)
    with pytest.raises(HTTPException) as err:
        registry.invoke(db, "classification.merge", {"source_key": "tools", "target_key": "implements"}, ui)
    assert err.value.status_code == 422
