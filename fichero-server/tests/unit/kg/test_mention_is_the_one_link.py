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


def test_a_respanned_mention_puts_its_page_in_source_document_ids(db):
    from fichero_server.models import DocType, Document

    doc = Document(name="p.txt", doc_type=DocType.file, page_content=TEXT)
    db.save(doc)
    pedro = _entity(db, "Pedro Ruiz")
    write_mentions(db, pedro.id, doc.id, TEXT, [(0, 10)], [], name="Pedro Ruiz")
    pedro = db.get(KnowledgeEntity, pedro.id)
    pedro.source_document_ids = []  # a cache that lost the page
    db.save(pedro)
    registry.invoke(db, "mention.respan", {"entity_id": pedro.id, "document_id": doc.id, "char_start": 0,
                                           "char_end": 10, "new_char_start": 0, "new_char_end": 5}, CTX)
    assert db.get(KnowledgeEntity, pedro.id).source_document_ids == [doc.id]


def test_a_merged_away_names_mention_on_a_page_belongs_to_the_live_entity(db):
    """#5079: a mention of a merged-away spelling resolves to the LIVE entity, however many merges deep."""
    from fichero_server.knowledge.mentions import page_mentions

    live = _entity(db, "Gamma Soto")
    middle = _entity(db, "Beta Ruiz", merged_into_id=live.id)
    gone = _entity(db, "Alpha Vega", merged_into_id=middle.id)
    write_mentions(db, gone.id, "page-1", TEXT, [(0, 10)], [], name="Alpha Vega")
    assert page_mentions(db, "page-1") == [(0, 10, live.id)]
