"""proto.taxonomy.category-is-proposed-and-a-person-accepts."""

import pytest

from fichero_server.models import entity_taxonomy as tx
from tests.unit.models import _taxonomy_fixtures
from tests.unit.models._taxonomy_fixtures import cat, ent

temp_db = _taxonomy_fixtures.temp_db


def test_a_proposal_is_in_no_count_until_a_person_accepts(temp_db):
    cat(temp_db, "candlesticks")
    e = ent("a brass pair", "object", word="candeleros")
    m = tx.propose_membership(temp_db, e, "candlesticks", maker="model", method="model-x")
    assert m.state == "proposed" and m.source_word == "candeleros"
    assert tx.members_of([e], temp_db, "candlesticks") == []
    assert tx.counts([e], temp_db, tx.THING_TREE)["candlesticks"] == {"own": 0, "beneath": 0, "proposed": 1}
    tx.decide_membership(e, "candlesticks", accept=True, by="the historian")
    assert tx.members_of([e], temp_db, "candlesticks") == [e]


def test_a_model_cannot_decide_and_a_rejection_counts_nowhere(temp_db):
    cat(temp_db, "candlesticks")
    e = ent("x", "object")
    tx.propose_membership(temp_db, e, "candlesticks", maker="rule", method="word map")
    with pytest.raises(tx.TaxonomyError):
        tx.decide_membership(e, "candlesticks", accept=True, by="model")
    tx.decide_membership(e, "candlesticks", accept=False, by="the historian")
    assert tx.members_of([e], temp_db, "candlesticks", include_proposed=True) == []


def test_a_category_nobody_made_is_refused(temp_db):
    with pytest.raises(tx.TaxonomyError, match="proposes no category"):
        tx.propose_membership(temp_db, ent("x", "object"), "Thing > Devotional object > Image", maker="model")


def test_a_person_category_names_its_basis(temp_db):
    from fichero_server.models.knowledge import ClassificationDimension as D
    cat(temp_db, "weavers", dim=D.person_category)
    with pytest.raises(tx.TaxonomyError, match="basis"):
        tx.propose_membership(temp_db, ent("Ana", "person"), "weavers", maker="person")
    m = tx.propose_membership(temp_db, ent("Ana", "person"), "weavers", maker="person", basis="source")
    assert m.basis == "source"


def test_a_library_made_before_the_taxonomy_opens_and_its_entities_hydrate(temp_db):
    from pathlib import Path

    from fichero_server.db import Database
    from fichero_server.models.knowledge import KnowledgeEntity

    e = ent("an old entry")
    temp_db.save(e)
    table = temp_db._table_name(KnowledgeEntity)
    path = temp_db.path
    for column in ("kinds", "source_word", "memberships"):
        temp_db.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    temp_db.close()
    reopened = Database(Path(path))
    try:
        got = reopened.get(KnowledgeEntity, e.id)
        assert got.kinds == [] and got.source_word is None and got.memberships == []
    finally:
        reopened.close()
