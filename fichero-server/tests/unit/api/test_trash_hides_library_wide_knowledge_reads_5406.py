"""`safety.trash.every-read-leaves-it-out` (#5406): the library-wide knowledge reads leave a trashed page's knowledge out.

Each read is asked three times: with both pages live, with one in the Trash, and after Put Back. The statement and the
entity resting only on the trashed page leave the answer and its count, and come back.
"""

from __future__ import annotations

import pytest

import fichero_server.api.routes.document.documents  # noqa: F401  (registers the actions)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import Annotation, AnnotationKind, KnowledgeClaim, KnowledgeEntity, Note

CTX = ActionContext(actor="tester", library_path="/tmp/library.fichero")


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    monkeypatch.setattr(
        "fichero_server.api.routes.document.documents.auto_snapshot_before_risky_operation", lambda *_a, **_k: None
    )


class _Knowledge:
    """Two pages, each with its own entities and statements, in one language."""

    def __init__(self, db):
        self.db = db
        self.trashed = Document(name="trashed.jpg", doc_type=DocType.file)
        self.live = Document(name="live.jpg", doc_type=DocType.file)
        for doc in (self.trashed, self.live):
            db.save(doc)
        self.zebra = KnowledgeEntity(canonical_name="Zebra", language="fr", source_document_ids=[self.trashed.id])
        self.okapi = KnowledgeEntity(canonical_name="Okapi", language="fr", source_document_ids=[self.trashed.id])
        self.giraffe = KnowledgeEntity(canonical_name="Giraffe", language="fr", source_document_ids=[self.live.id])
        self.gnu = KnowledgeEntity(canonical_name="Gnu", language="fr", source_document_ids=[self.live.id])
        for entity in (self.zebra, self.okapi, self.giraffe, self.gnu):
            db.save(entity)
        self.gone = KnowledgeClaim(text="zebra meets okapi", language="fr", source_document_id=self.trashed.id,
                                   entity_ids=[self.zebra.id, self.okapi.id])
        self.kept = KnowledgeClaim(text="giraffe meets gnu", language="fr", source_document_id=self.live.id,
                                   entity_ids=[self.giraffe.id, self.gnu.id])
        for claim in (self.gone, self.kept):
            db.save(claim)

    def each_state(self):
        """Yield True while the page is live, False while it is in the Trash, True again after Put Back."""
        yield True
        registry.invoke(self.db, "document.delete", {"doc_id": self.trashed.id}, CTX)
        yield False
        registry.invoke(self.db, "document.restore", {"doc_id": self.trashed.id}, CTX)
        yield True


def test_the_graph_metrics_count_no_knowledge_resting_only_on_the_trash(db, client):
    k = _Knowledge(db)
    db.save(Annotation(document_id=k.trashed.id, kind=AnnotationKind.bookmark))
    db.save(Annotation(document_id=k.live.id, kind=AnnotationKind.bookmark))
    db.save(Note(body="gone", linked_document_ids=[k.trashed.id]))
    db.save(Note(body="kept", linked_document_ids=[k.live.id]))
    for live in k.each_state():
        body = client.get("/api/kg/graph/metrics").json()
        counts = (body["entity_count"], body["claim_count"], body["annotation_count"], body["note_count"])
        assert counts == ((4, 2, 2, 2) if live else (2, 1, 1, 1))
        assert body["avg_claims_per_entity"] == 1.0


def test_statements_by_language_leave_a_trashed_pages_statement_out(db, client):
    k = _Knowledge(db)
    for live in k.each_state():
        body = client.get("/api/multilingual/claims", params={"source_language": "fr"}).json()
        assert {c["id"] for c in body["claims"]} == ({k.gone.id, k.kept.id} if live else {k.kept.id})
        assert body["total"] == (2 if live else 1)


def test_entities_by_language_leave_a_trashed_pages_entities_out(db, client):
    k = _Knowledge(db)
    everyone = {k.zebra.id, k.okapi.id, k.giraffe.id, k.gnu.id}
    for live in k.each_state():
        body = client.get("/api/multilingual/entities", params={"language": "fr"}).json()
        assert {e["id"] for e in body["entities"]} == (everyone if live else {k.giraffe.id, k.gnu.id})
        assert body["total"] == (4 if live else 2)


def test_similar_statements_leave_a_trashed_pages_statement_out(db, client, monkeypatch):
    k = _Knowledge(db)
    probe = KnowledgeClaim(text="giraffe again", language="fr", source_document_id=k.live.id, entity_ids=[k.giraffe.id])
    db.save(probe)
    monkeypatch.setattr(db, "stored_vector", lambda _table, _id: [0.1, 0.2])
    monkeypatch.setattr(
        db, "search_vectors",
        lambda _table, _vector, limit=20: [{"id": i, "_distance": 0.1} for i in (probe.id, k.gone.id, k.kept.id)],
    )
    for live in k.each_state():
        body = client.get(f"/api/kg/claim-search/{probe.id}/similar").json()
        assert [c["id"] for c in body["items"]] == ([k.gone.id, k.kept.id] if live else [k.kept.id])
        assert body["count"] == (2 if live else 1)


def _zebra_and_giraffe_both_meet_kudu(db, k):
    """Zebra (trashed page) and Giraffe (live page) share the neighbour Kudu and are never named together."""
    kudu = KnowledgeEntity(canonical_name="Kudu", language="fr", source_document_ids=[k.live.id])
    db.save(kudu)
    db.save(KnowledgeClaim(text="giraffe meets kudu", source_document_id=k.live.id, entity_ids=[k.giraffe.id, kudu.id]))
    db.save(KnowledgeClaim(text="zebra meets kudu", source_document_id=k.trashed.id, entity_ids=[k.zebra.id, kudu.id]))


@pytest.mark.parametrize("path", ["pagerank", "communities", "clustering", "similar/{giraffe}"])
def test_the_graph_rankings_leave_a_trashed_pages_entities_out(db, client, path):
    k = _Knowledge(db)
    _zebra_and_giraffe_both_meet_kudu(db, k)
    for live in k.each_state():
        body = client.get("/api/kg/graph/" + path.format(giraffe=k.giraffe.id)).json()
        listed = {row["entity_id"] for row in body["items"]}
        assert (k.zebra.id in listed) is live
        assert listed - {k.zebra.id, k.okapi.id}, "the live page's entities are still ranked"


def test_the_merge_candidates_from_the_graph_propose_no_entity_resting_only_on_the_trash(db, client):
    k = _Knowledge(db)
    _zebra_and_giraffe_both_meet_kudu(db, k)
    for live in k.each_state():
        body = client.get("/api/kg/review/graph-candidates", params={"threshold": 0, "min_shared": 1}).json()
        proposed = {row["entity_a_id"] for row in body["items"]} | {row["entity_b_id"] for row in body["items"]}
        assert (k.zebra.id in proposed) is live


def test_the_alias_map_names_no_entity_resting_only_on_the_trash(db, client):
    k = _Knowledge(db)
    everyone = {k.zebra.id, k.okapi.id, k.giraffe.id, k.gnu.id}
    for live in k.each_state():
        body = client.get("/api/entities/alias-map").json()
        assert {e["entity_id"] for e in body["entries"]} == (everyone if live else {k.giraffe.id, k.gnu.id})


@pytest.mark.parametrize("fmt", ["markdown", "text"])
def test_the_entity_digest_exports_no_knowledge_resting_only_on_the_trash(db, client, fmt):
    k = _Knowledge(db)
    for live in k.each_state():
        body = client.get("/api/entities/digest", params={"format": fmt}).text
        assert ("Zebra" in body) is live
        assert ("zebra meets okapi" in body) is live
        assert "Giraffe" in body and "giraffe meets gnu" in body


def test_the_search_metrics_count_no_page_or_statement_in_the_trash(db, client):
    k = _Knowledge(db)
    for live in k.each_state():
        body = client.get("/api/search/metrics").json()
        assert {s["id"] for s in body["top_sources"]} == ({k.trashed.id, k.live.id} if live else {k.live.id})
        assert body["avg_results_returned"] == (2.0 if live else 1.0)


def test_an_entitys_inspector_leaves_out_what_rests_only_on_the_trash(db, client):
    k = _Knowledge(db)
    also = KnowledgeClaim(text="giraffe seen on the gone page", source_document_id=k.trashed.id, entity_ids=[k.giraffe.id])
    db.save(also)
    gone_mark = Annotation(document_id=k.trashed.id, kind=AnnotationKind.bookmark, linked_entity_ids=[k.giraffe.id])
    kept_mark = Annotation(document_id=k.live.id, kind=AnnotationKind.bookmark, linked_entity_ids=[k.giraffe.id])
    gone_note = Note(body="gone", linked_document_ids=[k.trashed.id], linked_entity_ids=[k.giraffe.id])
    kept_note = Note(body="kept", linked_document_ids=[k.live.id], linked_entity_ids=[k.giraffe.id])
    for row in (gone_mark, kept_mark, gone_note, kept_note):
        db.save(row)
    for live in k.each_state():
        body = client.get(f"/api/entities/{k.giraffe.id}/inspector").json()
        assert {c["id"] for c in body["claims"]} == ({k.kept.id, also.id} if live else {k.kept.id})
        assert body["claim_count"] == (2 if live else 1)
        assert {d["id"] for d in body["documents"]} == ({k.live.id, k.trashed.id} if live else {k.live.id})
        assert {a["id"] for a in body["annotations"]} == ({gone_mark.id, kept_mark.id} if live else {kept_mark.id})
        assert {n["id"] for n in body["notes"]} == ({gone_note.id, kept_note.id} if live else {kept_note.id})
