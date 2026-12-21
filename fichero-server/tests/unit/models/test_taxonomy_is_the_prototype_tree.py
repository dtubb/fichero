"""proto.taxonomy.is-the-prototype-tree: a project has no category until a person makes one; a count on a
category includes every category beneath it; the kinds are a closed list."""

import pytest

from fichero_server.models import entity_taxonomy as tx
from fichero_server.models.knowledge import ClassificationValue
from fichero_server.models.knowledge import ClassificationDimension as D
from tests.unit.models import _taxonomy_fixtures
from tests.unit.models._taxonomy_fixtures import cat, ent

temp_db = _taxonomy_fixtures.temp_db


def test_a_new_project_has_no_category(temp_db):
    assert [v for v in temp_db.query(ClassificationValue) if v.dimension in tx.TREES] == []


def test_the_kinds_are_a_closed_list():
    assert tx.check_kinds(["object", "spiritual being", "object"]) == ["object", "spiritual being"]
    with pytest.raises(tx.TaxonomyError, match="not a kind"):
        tx.check_kinds(["object", "thing"])
    assert tx.check_kinds([]) == []  # no kind: known by the sources' word


def test_a_count_on_a_category_includes_every_category_beneath_it(temp_db):
    cat(temp_db, "vestments")
    cat(temp_db, "chasubles", "vestments")
    cat(temp_db, "albs", "vestments")
    a, b, c = ent("one", "object"), ent("two", "object"), ent("three", "object")
    for e, k in ((a, "chasubles"), (b, "albs"), (c, "vestments")):
        tx.propose_membership(temp_db, e, k, maker="person")
        tx.decide_membership(e, k, accept=True, by="u")
    assert {e.canonical_name for e in tx.members_of([a, b, c], temp_db, "vestments")} == {"one", "two", "three"}
    assert [e.canonical_name for e in tx.members_of([a, b, c], temp_db, "chasubles")] == ["one"]
    n = tx.counts([a, b, c], temp_db, D.thing_category)
    assert n["vestments"] == {"own": 1, "beneath": 3, "proposed": 0}


def test_a_cycle_is_refused(temp_db):
    cat(temp_db, "a", "b")
    cat(temp_db, "b", "a")
    with pytest.raises(tx.TaxonomyError):
        tx.ancestry(temp_db, "a")
