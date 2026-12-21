"""etp.taxonomy: a model's kinds and categories go through the project's own trees; nothing is invented."""

from fichero_server.knowledge import starter_trees, taxonomy_gate as gate
from fichero_server.knowledge.taxonomy_groups import group_line, membership_rows
from fichero_server.models import entity_taxonomy as tx
from tests.unit.models import _taxonomy_fixtures
from tests.unit.models._taxonomy_fixtures import cat, ent

temp_db = _taxonomy_fixtures.temp_db


def test_an_invented_path_is_refused_and_the_sources_word_stands(temp_db):
    cat(temp_db, "vestments")
    r = gate.gate(temp_db, kind="object", category="Thing > Devotional object > Image", source_word="imagen")
    assert r.category_key is None and r.source_word == "imagen" and r.kind == "object"
    assert gate.gate(temp_db, kind="gadget", category=None, source_word=None).kind is None


def test_an_existing_category_resolves_by_key_label_or_path(temp_db):
    cat(temp_db, "vestments")
    cat(temp_db, "albs", parent="vestments")
    assert gate.resolve_category(temp_db, "Albs") == "albs"
    assert gate.resolve_category(temp_db, "vestments > albs") == "albs"
    assert "- Vestments > Albs" in gate.prompt_fragment(temp_db)


def test_a_proposal_into_an_accepted_starter_branch(temp_db):
    starter_trees.import_tree(temp_db, "aat_objects", "es")
    key = gate.resolve_category(temp_db, "Estatuas")
    assert key == "aat_objects.statues"
    e = ent("a saint", "object")
    assert tx.propose_membership(temp_db, e, key, maker="model", method="m").state == "proposed"
    assert tx.members_of([e], temp_db, "aat_objects.objects") == []


def test_import_is_idempotent_and_marks_the_equivalent(temp_db):
    first = starter_trees.import_tree(temp_db, "aat_objects")
    assert first and starter_trees.import_tree(temp_db, "aat_objects") == []
    from fichero_server.models.knowledge import ClassificationValue
    by_key = {v.key: v for v in temp_db.query(ClassificationValue)}
    statues = by_key["aat_objects.statues"]
    assert statues.attributes["la:equivalent"].endswith("/300047600") and statues.attributes["starter"] == "aat_objects"
    assert "la:equivalent" not in by_key["aat_objects.albs"].attributes


def test_grouping_by_a_parent_category_and_training_rows(temp_db):
    starter_trees.import_tree(temp_db, "aat_objects")
    es = [ent(f"c{i}", "object") for i in range(3)] + [ent(f"a{i}", "object") for i in range(4)]
    for e in es[:3]:
        tx.propose_membership(temp_db, e, "aat_objects.chasubles", maker="model")
    for e in es[3:]:
        tx.propose_membership(temp_db, e, "aat_objects.albs", maker="model")
    assert group_line(es, temp_db, "aat_objects.vestments") == "Liturgical vestments"
    for e in es:
        tx.decide_membership(e, e.memberships[0].category_key, accept=True, by="the historian")
    assert group_line(es, temp_db, "aat_objects.vestments") == "4 Albs, 3 Chasubles - Liturgical vestments"
    rows = membership_rows(es)
    assert len(rows) == 7 and {r["label"] for r in rows} == {"positive"}
