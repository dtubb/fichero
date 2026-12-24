"""#8583: the document view opens a document under nested folders and reads its descendants under the library lock."""

from __future__ import annotations

from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.models.knowledge import KnowledgeClaim


class _Spy:
    def __init__(self, conn, db):
        self._conn, self._db, self.unlocked = conn, db, []

    def execute(self, sql, *args, **kwargs):
        if "FROM documents WHERE parent_id IN" in sql and not self._db._lock._is_owned():
            self.unlocked.append(sql)
        return self._conn.execute(sql, *args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._conn, name)


def _doc(doc_id, parent_id=None, doc_type=DocType.file):
    return Document(id=doc_id, name=doc_id, doc_type=doc_type, file_type=FileType.pdf, parent_id=parent_id,
                    status=Status.completed)


def test_document_view_of_a_file_under_nested_folders_is_200_and_carries_a_descendant_claim(client, db):
    db.save(_doc("top8583", doc_type=DocType.folder))
    db.save(_doc("book8583", parent_id="top8583"))
    db.save(Document(id="page8583", name="p1", doc_type=DocType.page, parent_id="book8583", sequence=1,
                     page_content="Alfa signed.", status=Status.completed))
    db.save(KnowledgeClaim(id="claim8583", text="Alfa signed.", source_document_id="page8583",
                           source_page_label="1", subject_canonical="Alfa", predicate_verb="signed"))
    spy = _Spy(db.conn, db)
    db.conn = spy
    try:
        response = client.get("/view/document/book8583")
    finally:
        db.conn = spy._conn
    assert response.status_code == 200
    assert '"id": "claim8583"' in response.text
    assert spy.unlocked == []
