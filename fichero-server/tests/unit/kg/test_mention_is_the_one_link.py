"""`kg.one.mention-is-the-link` (#5488): `source_document_ids` is filled from the mentions, never kept apart from them."""
from __future__ import annotations

import pytest

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models.knowledge import EntityType, KnowledgeEntity
from fichero_server.workflows.tools.extractors import write_mentions

pytestmark = pytest.mark.usefixtures("hashed_text_embedder")

CTX = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
TEXT = "Pedro Ruiz wrote to Ana Mena."


def _entity(db, name: str, **kw) -> KnowledgeEntity:
    entity = KnowledgeEntity(canonical_name=name, entity_type=EntityType.person, **kw)
    db.save(entity)
    return entity


def test_writing_a_mention_puts_its_page_in_source_document_ids(db):
    pedro = _entity(db, "Pedro Ruiz")
    write_mentions(db, pedro.id, "page-1", TEXT, [(0, 10)], [], name="Pedro Ruiz")
    assert db.get(KnowledgeEntity, pedro.id).source_document_ids == ["page-1"]


def test_a_repointed_mention_takes_its_page_off_the_name_it_left_and_onto_the_other(db):
    pedro, ana = _entity(db, "Pedro Ruiz", source_document_ids=["page-1"]), _entity(db, "Ana Mena")
    write_mentions(db, pedro.id, "page-1", TEXT, [(0, 10)], [], name="Pedro Ruiz")
    registry.invoke(db, "mention.repoint", {"entity_id": pedro.id, "document_id": "page-1", "char_start": 0,
                                            "char_end": 10, "to_entity_id": ana.id}, CTX)
    assert db.get(KnowledgeEntity, pedro.id).source_document_ids == []
    assert db.get(KnowledgeEntity, ana.id).source_document_ids == ["page-1"]


def test_a_repointed_mention_leaves_the_page_where_another_mention_remains(db):
    pedro, ana = _entity(db, "Pedro Ruiz"), _entity(db, "Ana Mena")
    write_mentions(db, pedro.id, "page-1", "Pedro Ruiz and Pedro Ruiz", [(0, 10), (15, 25)], [], name="Pedro Ruiz")
    registry.invoke(db, "mention.repoint", {"entity_id": pedro.id, "document_id": "page-1", "char_start": 0,
                                            "char_end": 10, "to_entity_id": ana.id}, CTX)
    assert db.get(KnowledgeEntity, pedro.id).source_document_ids == ["page-1"]
