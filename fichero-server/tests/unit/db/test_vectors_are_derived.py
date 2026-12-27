"""data.store.duckdb-is-truth and data.store.lance-is-derived (#8093, Step 2.7): every document row is in DuckDB, so losing
the vectors folder loses no document, and a rebuild writes back a vector for every document from those rows."""
from __future__ import annotations

import shutil

import pytest

from fichero_server.db import embeddings
from fichero_server.db.embeddings import EMBEDDINGS_TABLE, DatabaseEmbeddingMixin
from fichero_server.models import Document


@pytest.fixture
def library(db, monkeypatch):
    monkeypatch.delenv(embeddings.EMBED_MODEL_ENV, raising=False)

    def embed_texts(self, texts, *, role="passage"):
        return [[float(len(t) % 7), 1.0, 0.0, 0.5] for t in texts]

    monkeypatch.setattr(DatabaseEmbeddingMixin, "_embed_texts", embed_texts)
    monkeypatch.setattr(DatabaseEmbeddingMixin, "_ensure_embedder", lambda self: None)
    for i in range(3):
        db.save(Document(name=f"p{i}", page_content=" ".join(f"Line {j} of page {i} is about the harbour." for j in range(40))))
    db.reindex_all()
    return db


def _documents(db):
    return db.conn.execute("SELECT id, name, page_content FROM documents ORDER BY id").fetchall()


def _vector_document_ids(db):
    db._lance_db = None  # a fresh open of the vectors folder
    return set(db.lance.open_table(EMBEDDINGS_TABLE).to_arrow().column("document_id").to_pylist())


def test_deleting_the_vectors_folder_loses_no_document_and_a_rebuild_restores_every_vector(library):
    db = library
    documents = _documents(db)
    assert len(documents) == 3
    expected = {row[0] for row in documents}
    assert _vector_document_ids(db) == expected

    shutil.rmtree(db._lance_path)
    db._lance_db = None
    assert _documents(db) == documents, "a document row changed when the vectors folder went"

    db.reindex_all()
    assert _documents(db) == documents
    assert _vector_document_ids(db) == expected
