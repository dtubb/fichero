"""structured-data Step 2.1, slice 1 (`proto.entity.card-is-the-prototype-on-an-entity`).

An entity carries a `prototype_key` that survives a save and reload, and the one resolver
(`resolve_prototype_attributes`) reads its card from that prototype.
"""

import shutil
import tempfile
from pathlib import Path

import pytest

from fichero_server.db import Database
from fichero_server.models.knowledge import (
    ClassificationDimension,
    ClassificationValue,
    EntityType,
    KnowledgeEntity,
)
from fichero_server.models.node_prototypes import resolve_prototype_attributes


@pytest.fixture
def temp_db():
    tmpdir = tempfile.mkdtemp()
    db = Database(Path(tmpdir) / "test.duckdb")
    yield db
    db.close()
    shutil.rmtree(tmpdir)


def _prototype(db, key, attributes):
    db.save(
        ClassificationValue(
            dimension=ClassificationDimension.document_prototype,
            key=key,
            label=key.title(),
            attributes=attributes,
        )
    )


def test_entity_carries_its_prototype_key_across_a_reload(temp_db):
    _prototype(
        temp_db,
        "sacred_object",
        {"icon": "cube", "card_fields": ["material", "weight"]},
    )
    entity = KnowledgeEntity(
        canonical_name="Caliz de plata sobredorada",
        entity_type=EntityType.other,
        prototype_key="sacred_object",
    )
    temp_db.save(entity)

    loaded = temp_db.get(KnowledgeEntity, entity.id)
    assert loaded is not None
    assert loaded.prototype_key == "sacred_object"


def test_resolver_reads_the_card_of_the_entitys_prototype(temp_db):
    _prototype(
        temp_db,
        "sacred_object",
        {"icon": "cube", "card_fields": ["material", "weight"]},
    )
    entity = KnowledgeEntity(canonical_name="Caliz", prototype_key="sacred_object")
    temp_db.save(entity)

    loaded = temp_db.get(KnowledgeEntity, entity.id)
    effective = resolve_prototype_attributes(temp_db, loaded.prototype_key)
    assert effective["card_fields"] == ["material", "weight"]


def test_entity_without_a_prototype_has_none(temp_db):
    entity = KnowledgeEntity(canonical_name="Ada Mock")
    temp_db.save(entity)

    assert temp_db.get(KnowledgeEntity, entity.id).prototype_key is None
