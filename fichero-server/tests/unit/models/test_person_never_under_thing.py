"""kg.card.person-is-never-under-thing: a person is in no tree of things, whatever the source's list says."""

import pytest

from fichero_server.models import entity_taxonomy as tx
from fichero_server.models.knowledge import ClassificationDimension as D
from tests.unit.models import _taxonomy_fixtures
from tests.unit.models._taxonomy_fixtures import cat, ent

temp_db = _taxonomy_fixtures.temp_db


def test_a_person_is_refused_a_category_of_things(temp_db):
    cat(temp_db, "tools")
    with pytest.raises(tx.TaxonomyError, match="thing_category"):
        tx.propose_membership(temp_db, ent("Ana", "person"), "tools", maker="person")


def test_a_thing_is_refused_a_category_of_people(temp_db):
    cat(temp_db, "trades", dim=D.person_category)
    with pytest.raises(tx.TaxonomyError, match="person_category"):
        tx.propose_membership(temp_db, ent("a spade", "object"), "trades", maker="person", basis="researcher")


def test_a_category_of_people_cannot_sit_under_a_category_of_things(temp_db):
    cat(temp_db, "tools")
    with pytest.raises(tx.TaxonomyError, match="other kind"):
        tx.check_parent(temp_db, D.person_category, "tools")


def test_a_hybrid_with_person_is_still_a_person(temp_db):
    cat(temp_db, "tools")
    with pytest.raises(tx.TaxonomyError):
        tx.propose_membership(temp_db, ent("Saint Ana", "person", "spiritual being"), "tools", maker="person")
