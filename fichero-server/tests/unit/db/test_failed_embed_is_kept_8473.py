"""An embed batch refused or failed is kept for the lane job, never logged and dropped (#8473)."""

from __future__ import annotations

import time

import pytest

from fichero_server.db import Database
from fichero_server.execution.throttle import MemoryShortError
from fichero_server.importers import derivatives
from fichero_server.models.knowledge import EntityType, KnowledgeEntity


@pytest.fixture
def db(tmp_path):
    database = Database(tmp_path / "test.duckdb")
    yield database
    database.close()


def _queued(monkeypatch):
    queued: list[str] = []
    monkeypatch.setattr(derivatives, "queue_knowledge_backfill", lambda database, what: queued.append(what))
    return queued


def _wait(predicate):
    deadline = time.monotonic() + 5
    while not predicate() and time.monotonic() < deadline:
        time.sleep(0.02)


def test_a_deferred_flush_refused_while_the_reader_is_busy_is_queued_to_embed_again(db, monkeypatch):
    queued = _queued(monkeypatch)

    def busy(self, entities, **k):
        raise MemoryShortError("Kraken is reading a page; the search model waits for it to finish.")

    monkeypatch.setattr(Database, "embed_entities", busy)
    with db.defer_embeddings():
        db.save(KnowledgeEntity(canonical_name="Ada", entity_type=EntityType.person))
    db.flush_deferred_embeddings()
    _wait(lambda: queued)
    assert queued == ["entities"]


def test_the_queued_job_embeds_the_records_once_the_reader_frees(db, monkeypatch):
    embedded: list[str] = []
    monkeypatch.setattr(Database, "embed_entities", lambda self, entities, **k: embedded.extend(
        e.canonical_name for e in entities) or len(entities))
    db.save(KnowledgeEntity(canonical_name="Grace", entity_type=EntityType.person))
    embedded.clear()
    derivatives._embed_knowledge_job(db, "entities")
    assert "Grace" in embedded


def test_a_failed_background_embed_is_queued_with_its_kind(db, monkeypatch):
    queued = _queued(monkeypatch)
    monkeypatch.setattr(Database, "embed_claims", lambda self, claims, **k: (_ for _ in ()).throw(RuntimeError("disk full")))
    from fichero_server.models.knowledge import KnowledgeClaim

    claim = KnowledgeClaim.model_construct(id="c1", text="x")
    db._schedule_embedding_task([claim], label="claim")
    assert queued == ["claims"]
