"""data.lance.filters-are-escaped (#8093, Step 2.7): a caller's value reaches a Lance filter only with its quotes doubled,
so a hostile id matches the row it names and no other. Without the doubling, `' OR '1'='1` deletes every vector."""
from __future__ import annotations

import pytest

from fichero_server.db import embeddings
from fichero_server.db.embeddings import EMBEDDINGS_TABLE, DatabaseEmbeddingMixin
from fichero_server.models import Document

HOSTILE = [
    "' OR '1'='1",
    "x' OR document_id != 'zz",
    "a'b",
    "''",
    "\\' OR 1=1 --",
]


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


def _vector_rows(db):
    return db.lance.open_table(EMBEDDINGS_TABLE).to_arrow()


@pytest.mark.parametrize("value", HOSTILE)
def test_a_hostile_document_id_matches_nothing_and_deletes_nothing(library, value):
    db = library
    before = _vector_rows(db)
    assert before.num_rows > 0
    ids_before = set(before.column("document_id").to_pylist())

    assert db.has_embedding(value) is False
    db.delete_embedding(value)

    after = _vector_rows(db)
    assert after.num_rows == before.num_rows
    assert set(after.column("document_id").to_pylist()) == ids_before


def test_the_escaped_form_still_deletes_the_document_it_names(library):
    """The control: the same delete path does remove a real document's vectors, so the no-op above is the escaping."""
    db = library
    real = sorted(set(_vector_rows(db).column("document_id").to_pylist()))[0]
    assert db.has_embedding(real) is True
    db.delete_embedding(real)
    assert real not in set(_vector_rows(db).column("document_id").to_pylist())
