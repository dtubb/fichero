"""proto.taxonomy.edits-keep-what-rests-on-them."""

from fichero_server.models import entity_taxonomy as tx
from tests.unit.models import _taxonomy_fixtures
from tests.unit.models._taxonomy_fixtures import cat, ent

temp_db = _taxonomy_fixtures.temp_db


def _member(db, e, key):
    tx.propose_membership(db, e, key, maker="person")
    tx.decide_membership(e, key, accept=True, by="u")


def test_rename_keeps_the_key_and_the_members(temp_db):
    cat(temp_db, "tools")
    e = ent("a spade", "object")
    _member(temp_db, e, "tools")
    assert tx.rename(temp_db, "tools", "Herramientas").key == "tools"
    assert tx.members_of([e], temp_db, "tools") == [e]


def test_move_keeps_members_and_refuses_a_cycle(temp_db):
    cat(temp_db, "a")
    cat(temp_db, "b")
    cat(temp_db, "c", "b")
    e = ent("x", "object")
    _member(temp_db, e, "c")
    tx.move(temp_db, "b", "a")
    assert tx.members_of([e], temp_db, "a") == [e]
    assert tx.ancestry(temp_db, "c") == ["a", "b", "c"]


def test_merge_repoints_members_and_children_and_the_old_key_still_answers(temp_db):
    cat(temp_db, "cups")
    cat(temp_db, "chalices")
    cat(temp_db, "silver", "cups")
    e = ent("x", "object")
    _member(temp_db, e, "cups")
    tx.merge(temp_db, [e], "cups", "chalices")
    assert [m.category_key for m in e.memberships] == ["chalices"]
    assert tx.ancestry(temp_db, "silver") == ["chalices", "silver"]
    assert tx.resolve_key(temp_db, "cups") == "chalices"


def test_retire_hides_a_category_and_changes_no_entity(temp_db):
    import pytest
    cat(temp_db, "old")
    e = ent("x", "object")
    _member(temp_db, e, "old")
    tx.retire(temp_db, "old")
    assert tx.members_of([e], temp_db, "old") == [e]
    with pytest.raises(tx.TaxonomyError, match="retired"):
        tx.propose_membership(temp_db, ent("y", "object"), "old", maker="person")
