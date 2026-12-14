"""#6792 (`search.embedding.estimate-is-measured`): the time estimate for embedding a project uses the rate measured on this
machine at its last run; before any run it uses the rate measured on the M1 (about 1 passage a second for bge-m3)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fichero_server.db import embeddings
from fichero_server.db.embeddings import DatabaseEmbeddingMixin
from fichero_server.models import Document

BGE = "BAAI/bge-m3"
E5 = "intfloat/multilingual-e5-large"


@pytest.fixture
def library(db, monkeypatch):
    monkeypatch.delenv(embeddings.EMBED_MODEL_ENV, raising=False)
    monkeypatch.setattr(DatabaseEmbeddingMixin, "_embed_texts", lambda self, texts, *, role="passage": [[1.0, 0.0] for _ in texts])
    monkeypatch.setattr(DatabaseEmbeddingMixin, "_ensure_embedder", lambda self: None)
    for i in range(3):
        db.save(Document(name=f"p{i}", page_content=" ".join(f"Line {j} of page {i} is about the harbour." for j in range(60))))
    return db


def test_default_rate_is_the_measured_m1_rate_not_six_a_second(library):
    plan = library.embedding_change_plan(E5)  # the project is on bge-m3
    work = plan["passages"] + plan["entities"] + plan["claims"]
    assert embeddings.EMBED_PASSAGES_PER_SECOND[BGE] <= 1.6
    assert plan["seconds_estimate"] >= work / 1.6


def test_estimate_uses_the_rate_kept_from_the_last_run(library):
    package = Path(str(library.path)).parent
    before = library.embedding_change_plan(BGE)["seconds_estimate"]
    library._record_embed_rate(BGE, 100, 10.0)  # 10 passages a second on this machine
    assert json.loads((package / "embed_rate.json").read_text())[BGE] == 10.0
    after = library.embedding_change_plan(BGE)
    assert after["seconds_estimate"] == int((after["passages"] + after["entities"] + after["claims"]) / 10.0) + 1
    assert after["seconds_estimate"] < before


def test_a_small_batch_does_not_replace_the_kept_rate(library):
    package = Path(str(library.path)).parent
    library._record_embed_rate(BGE, 100, 10.0)
    library._record_embed_rate(BGE, 1, 0.001)  # one query-sized call says nothing about bulk speed
    assert json.loads((package / "embed_rate.json").read_text())[BGE] == 10.0


def test_an_unwritable_rate_file_does_not_fail_the_embedding(library, monkeypatch):
    def refuse(*_a, **_k):
        raise OSError("read-only package")

    monkeypatch.setattr("fichero_server.core.atomic_json.write_json_atomic", refuse)
    assert library._record_embed_rate(BGE, 100, 10.0) is None  # does not raise: the rate is only a statistic
    assert library._kept_embed_rate(BGE) is None, "nothing was kept"
