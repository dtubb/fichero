"""Pins `manifest_import.entity_payload`: the body an imported entity is posted with. The canonical external id
is kept in metadata, the language falls back to the node's, the source document ids are de-duplicated and sorted,
and an unknown entity type becomes "other".

Pure dict in, dict out: no database and no network.
"""

from __future__ import annotations

import pytest

from fichero_server.importers.manifest_import import entity_payload


def test_an_entity_keeps_its_fields_and_its_canonical_id_in_metadata():
    """Normal input: a person entity keeps its name, type, aliases and sources; its external id is recorded in
    metadata under canonical_entity_external_id, and the source document id is added to the list."""
    entity = {
        "id": "ent-1",
        "external_id": "person:ada",
        "canonical_name": "Ada Lovelace",
        "entity_type": "person",
        "aliases": ["Ada"],
        "description": "Mathematician",
        "metadata": {"born": "1815"},
        "source_document_ids": ["doc-b"],
    }

    payload = entity_payload(entity, {"language": "en"}, source_document_id="doc-a")

    assert payload == {
        "id": "ent-1",
        "canonical_name": "Ada Lovelace",
        "entity_type": "person",
        "aliases": ["Ada"],
        "description": "Mathematician",
        "language": "en",
        "metadata": {"born": "1815", "canonical_entity_external_id": "person:ada"},
        "source_document_ids": ["doc-a", "doc-b"],
    }


def test_missing_fields_fall_back_and_an_unknown_type_becomes_other():
    """Edge: a type outside the valid set becomes "other"; the entity's own language is missing so the node's is
    used; a repeated source id appears once, sorted; no aliases or metadata gives empty values."""
    entity = {
        "canonical_name": "Thing",
        "entity_type": "spaceship",
        "source_document_ids": ["doc-z", "doc-a", "doc-a"],
    }

    payload = entity_payload(entity, {"language": "fr"}, source_document_id="doc-a")

    assert payload["entity_type"] == "other"
    assert payload["language"] == "fr"
    assert payload["aliases"] == []
    assert payload["metadata"] == {}
    assert payload["source_document_ids"] == ["doc-a", "doc-z"]


def test_an_entity_without_a_canonical_name_is_refused():
    """Error: canonical_name is required; its absence raises KeyError rather than posting a nameless entity."""
    with pytest.raises(KeyError, match="canonical_name"):
        entity_payload({"entity_type": "person"}, {})
