"""`kg.one.mention-is-the-link` (#5488): a claim's `entity_ids` are the names whose mention lies in its span."""
from __future__ import annotations

import pytest

from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity
from fichero_server.workflows.tools import extractors

pytestmark = pytest.mark.usefixtures("hashed_text_embedder")

PAGE = "Pedro wrote to Ana in May. Later Carla arrived at the port."
SECTION = {"name": "people", "entity_type": EntityType.person}


def _claims(db, items):
    _, claim_ids = extractors._write_kg_rows(db, SECTION, items, "d", page_label="1", source_excerpt=PAGE,
                                             grounding_text=PAGE)
    return [db.get(KnowledgeClaim, i) for i in claim_ids]


def _name(db, entity_id):
    return db.get(KnowledgeEntity, entity_id).canonical_name


def test_a_name_whose_mention_lies_in_the_claims_span_is_on_the_claim(db):
    claims = _claims(db, [
        {"name": "Pedro", "verb": "wrote to", "object": "Ana", "source_text": "Pedro wrote to Ana in May."},
        {"name": "Ana", "verb": "was written to", "object": "by Pedro", "source_text": "Pedro wrote to Ana in May."},
    ])
    first = next(c for c in claims if c.subject_canonical == "Pedro")
    assert {_name(db, i) for i in first.entity_ids} == {"Pedro", "Ana"}


def test_a_name_written_in_the_claims_words_but_outside_its_span_is_not_on_the_claim(db):
    # "Carla" is in the claim's object, so the alias scan put it on the claim; the span (the first sentence) has no mention of her.
    db.save(KnowledgeEntity(canonical_name="Carla", entity_type=EntityType.person))  # known before the page is read
    claims = _claims(db, [
        {"name": "Pedro", "verb": "wrote about", "object": "Carla", "source_text": "Pedro wrote to Ana in May."},
    ])
    pedro = next(c for c in claims if c.subject_canonical == "Pedro")
    assert "Carla" not in {_name(db, i) for i in pedro.entity_ids}
