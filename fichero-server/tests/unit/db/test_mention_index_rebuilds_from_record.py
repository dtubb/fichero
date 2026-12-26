"""`kg_mentions` is the graph's index from an entity to the pages that name it, rebuilt from the record
(`etp.statement.mention-index-is-not-the-evidence`, #8183).

Ruled 2026-12-24 (kg-build-11, option A): the index also holds one row per page an entity's name forms and
evidential dates name, with `claim_id` NULL and role `name` or `date`; a name or date with no page gets no
row; saving an entity writes and deletes its own rows; the statement counts read from the index stay as they
were. Acceptance: dropping and rebuilding `kg_mentions` from the record gives the same rows, and the page
export of a page is unchanged by the rebuild.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.db import Database
from fichero_server.knowledge.rebuild import rebuild_kg
from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.models.knowledge import (
    EntityName,
    EvidenceBasis,
    EvidentialDateRange,
    KnowledgeClaim,
    KnowledgeEntity,
)
from fichero_server.page_export import export_page

PAGE = Path(__file__).parents[1] / "formats" / "fixtures" / "corpus" / "transkribus_spanish-notarial_0074.page.xml"
PERSON = ActionContext(actor="historian", library_path=None, is_bootstrap=True)


def _rows(db: Database) -> set[tuple]:
    return set(db.conn.execute("SELECT entity_id, claim_id, page, role FROM kg_mentions").fetchall())


def _date(page: str | None, doc: str = "d1") -> EvidentialDateRange:
    return EvidentialDateRange(start="1650", basis=EvidenceBasis.source_anchored, source_document_id=doc,
                               source_page_label=page)


def _entity() -> KnowledgeEntity:
    return KnowledgeEntity(
        canonical_name="Anna Maria",
        names=[EntityName(text="Anna Maria", when=_date("4")), EntityName(text="Ana María")],
        date_values=[_date("5"), _date(None)],
    )


def test_an_entitys_name_forms_and_dates_index_the_pages_they_name(tmp_path):
    db = Database(tmp_path / "t.duckdb")
    entity = _entity()
    db.save(entity)

    assert _rows(db) == {(entity.id, None, "4", "name"), (entity.id, None, "5", "date")}
    db.close()


def test_resaving_an_entity_replaces_its_rows_and_deleting_it_removes_them(tmp_path):
    db = Database(tmp_path / "t.duckdb")
    entity = _entity()
    db.save(entity)
    claim = KnowledgeClaim(text="1", entity_ids=[entity.id], subject_entity_id=entity.id, source_page_label="5")
    db.save(claim)

    db.save(entity.model_copy(update={"date_values": [_date("6")]}))
    assert _rows(db) == {(entity.id, None, "4", "name"), (entity.id, None, "6", "date"),
                         (entity.id, claim.id, "5", "subject")}

    db.save_many([entity.model_copy(update={"names": [], "date_values": []})])
    assert _rows(db) == {(entity.id, claim.id, "5", "subject")}

    db.save(entity)
    db.delete(entity)
    assert _rows(db) == {(entity.id, claim.id, "5", "subject")}
    db.close()


def test_the_statement_counts_read_from_the_index_stay_as_they_were(tmp_path):
    db = Database(tmp_path / "t.duckdb")
    counted, uncounted = _entity(), _entity()
    db.save_many([counted, uncounted], new=True)
    db.save(KnowledgeClaim(text="1", entity_ids=[counted.id], source_page_label="5"))

    assert db.entity_claim_counts() == [(counted.id, 1)]
    assert db.entity_claim_counts(limit=10) == [(counted.id, 1)]
    assert db.entity_mention_counts([counted.id, uncounted.id]) == {counted.id: 1}
    db.close()


@pytest.mark.source_model
def test_dropping_and_rebuilding_gives_the_same_rows_and_the_page_export_is_unchanged(tmp_path):
    db = Database(tmp_path / "t.duckdb")  # its own library: the whole table is compared
    doc = Document(name="0074.jpg", doc_type=DocType.file, file_type=FileType.image,
                   path=str(tmp_path / "0074.jpg"), status=Status.completed)
    db.save(doc)
    registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(PAGE)}, PERSON)
    entity = KnowledgeEntity(
        canonical_name="Anna Maria",
        names=[EntityName(text="Anna Maria", source=doc.id, when=_date("1", doc.id))],
        date_values=[_date("1", doc.id)],
    )
    db.save(entity)
    db.save(KnowledgeClaim(text="Anna Maria", entity_ids=[entity.id], subject_entity_id=entity.id,
                           source_document_id=doc.id, source_page_label="1"))
    written = _rows(db)
    assert {r[3] for r in written} == {"name", "date", "subject"}
    before = export_page(db, doc.id, "pagexml").data

    db.conn.execute("DELETE FROM kg_mentions")
    db.conn.execute("INSERT INTO kg_mentions VALUES ('stray', 'nope', NULL, 'named')")
    stats = rebuild_kg(db, vectors=False, triples=False)

    assert _rows(db) == written
    assert stats["kg_mentions"] == len(written)
    assert export_page(db, doc.id, "pagexml").data == before
    db.close()
