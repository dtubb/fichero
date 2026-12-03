"""`_denied` (the organize listings' page-deny filter) reads claims and entities in batches, not one id at a time."""
from __future__ import annotations

from fichero_server.api.routes.document import organize
from fichero_server.models import DocType
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity, Note
from ._organize_fixtures import _node


def test_denied_reads_claims_entities_and_notes_in_batches(db, monkeypatch):
    secret, shown = _node(db, DocType.page, "secret"), _node(db, DocType.page, "shown")
    monkeypatch.setattr(organize, "document_reader", lambda request, library_path: lambda doc_id: doc_id != secret.id)
    monkeypatch.setattr(organize, "readable_documents",
                        lambda request, library_path, ids: [i for i in ids if i != secret.id])
    claims = [KnowledgeClaim(text=f"c{n}", source_document_id=secret.id if n % 2 else shown.id) for n in range(30)]
    entities = [KnowledgeEntity(canonical_name=f"e{n}", source_document_ids=[secret.id] if n % 2 else [shown.id])
                for n in range(30)]
    notes = [Note(title=f"n{n}", page_id=secret.id if n % 2 else shown.id) for n in range(30)]
    for row in (*claims, *entities, *notes):
        db.save(row)
    reads = []
    real_get = db.get
    monkeypatch.setattr(db, "get", lambda *a, **k: reads.append(a) or real_get(*a, **k))

    denied = organize._denied(db, None, None, {row.id for row in (*claims, *entities, *notes)})

    for name, rows in (("claims", claims), ("entities", entities), ("notes", notes)):
        assert {r.id for r in rows} & denied == {r.id for r in rows[1::2]}, name
    assert len(reads) <= 3, f"{len(reads)} single-row reads for 90 ids"
