"""Tests for artifact routes.

Artifacts are versioned outputs from AI/ML processing steps (transcription, entities,
summaries, etc.). They are always linked to a Document. SwiftUI uses these routes to
display processed results alongside source documents.
"""

import pytest
from datetime import datetime

from fichero_server.models import ActionAudit, Artifact, Document, DocType, FileType, Status


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_doc(db, name: str = "test.jpg") -> Document:
    doc = Document(
        name=name,
        doc_type=DocType.file,
        file_type=FileType.image,
        path=f"/path/{name}",
        status=Status.completed,
    )
    db.save(doc)
    return doc


def _make_artifact(db, doc_id: str, artifact_type: str = "transcription", content: str = "text") -> Artifact:
    a = Artifact(
        document_id=doc_id,
        artifact_type=artifact_type,
        content=content,
        version=1,
        created_at=datetime.now(),
    )
    db.save(a)
    return a


# ---------------------------------------------------------------------------
# POST /api/artifacts/
# ---------------------------------------------------------------------------


class TestCreateArtifact:
    def test_create_artifact_persists_for_document(self, client, db):
        doc = _make_doc(db)

        r = client.post(
            "/api/artifacts/",
            json={
                "document_id": doc.id,
                "artifact_type": "transcription",
                "content": "imported transcript",
                "data": {"source": "manifest-import"},
                "provider": "manifest-importer",
                "model": "fichero-corpus-import-v1",
                "step_name": "import_manifest",
                "confidence": 1.0,
            },
        )

        assert r.status_code == 200
        body = r.json()
        assert body["document_id"] == doc.id
        assert body["artifact_type"] == "transcription"
        assert body["content"] == "imported transcript"
        assert body["data"]["source"] == "manifest-import"
        assert body["provider"] == "manifest-importer"
        assert body["model"] == "fichero-corpus-import-v1"
        assert body["confidence"] == 1.0

        listed = client.get(
            f"/api/artifacts/document/{doc.id}?include_descendants=false"
        ).json()
        assert listed["count"] == 1
        assert listed["items"][0]["id"] == body["id"]

    def test_create_artifact_rejects_missing_document(self, client):
        r = client.post(
            "/api/artifacts/",
            json={"document_id": "missing", "artifact_type": "transcription"},
        )
        assert r.status_code == 404

    def test_create_artifact_writes_action_audit_and_emits(self, client, db, monkeypatch):
        doc = _make_doc(db)
        calls: list[tuple] = []
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change",
            lambda *a, **k: calls.append((a, k)),
        )

        r = client.post(
            "/api/artifacts/",
            json={"document_id": doc.id, "artifact_type": "transcription"},
        )

        assert r.status_code == 200
        artifact_id = r.json()["id"]
        audits = [row for row in db.all(ActionAudit) if row.action_name == "artifact.create"]
        assert len(audits) == 1
        assert audits[0].target_ids == [artifact_id]
        assert calls[-1][1]["type"] == "artifact.created"
        assert calls[-1][1]["artifact_ids"] == [artifact_id]


# ---------------------------------------------------------------------------
# GET /api/artifacts/document/{doc_id}
# ---------------------------------------------------------------------------


class TestListDocumentArtifacts:
    def test_returns_empty_for_doc_with_no_artifacts(self, client, db):
        doc = _make_doc(db)
        r = client.get(f"/api/artifacts/document/{doc.id}")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 0
        assert data["items"] == []

    def test_returns_artifact_for_document(self, client, db):
        doc = _make_doc(db)
        _make_artifact(db, doc.id, "transcription", "hello world")
        r = client.get(f"/api/artifacts/document/{doc.id}")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 1
        assert data["items"][0]["artifact_type"] == "transcription"

    def test_404_for_missing_document(self, client):
        r = client.get("/api/artifacts/document/nonexistent-id")
        assert r.status_code == 404

    def test_page_doc_returns_parent_artifacts(self, client, db):
        # Transcribe workflows save artifacts on the parent PDF, not per page.
        # Querying a page document must surface the parent's artifacts.
        parent = _make_doc(db, "report.pdf")
        page = Document(
            name="report.pdf - Page 1",
            doc_type=DocType.page,
            parent_id=parent.id,
            status=Status.completed,
        )
        db.save(page)
        _make_artifact(db, parent.id, "transcription", "full text")
        r = client.get(f"/api/artifacts/document/{page.id}")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 1
        assert data["items"][0]["artifact_type"] == "transcription"

    def test_strict_scope_excludes_parent_and_sibling_artifacts(self, client, db):
        """V2 strict per-document scope (#721): with
        ``include_descendants=false``, querying a page must return ONLY
        artifacts whose ``document_id`` matches the page's id — not the
        parent folder's container artifacts (Catalogue, Dates, Events,
        etc.) and not sibling pages' artifacts. This was the bug: the
        Artifacts tab in the inspector was using the legacy
        ``include_descendants=true`` default and bleeding folder-level
        artifacts onto every child page.
        """
        folder = Document(
            name="case-folder",
            doc_type=DocType.folder,
            status=Status.completed,
        )
        db.save(folder)
        page_a = Document(
            name="page_a.jpg",
            doc_type=DocType.file,
            file_type=FileType.image,
            parent_id=folder.id,
            status=Status.completed,
        )
        page_b = Document(
            name="page_b.jpg",
            doc_type=DocType.file,
            file_type=FileType.image,
            parent_id=folder.id,
            status=Status.completed,
        )
        db.save(page_a)
        db.save(page_b)

        # Folder-level container artifacts (what a Catalogue workflow writes).
        _make_artifact(db, folder.id, "catalogue", "folder catalogue")
        _make_artifact(db, folder.id, "dates", "folder dates")
        _make_artifact(db, folder.id, "people", "folder people")
        # A page-level artifact on page_a.
        _make_artifact(db, page_a.id, "transcription", "page A text")
        # A sibling page-level artifact on page_b.
        _make_artifact(db, page_b.id, "transcription", "page B text")

        # Strict scope: page_a sees ONLY its own transcription.
        r = client.get(
            f"/api/artifacts/document/{page_a.id}?include_descendants=false"
        )
        assert r.status_code == 200
        data = r.json()
        artifact_types = sorted(a["artifact_type"] for a in data["items"])
        assert artifact_types == ["transcription"], (
            f"strict scope leaked artifacts: {artifact_types}"
        )
        assert all(
            a["document_id"] == page_a.id for a in data["items"]
        ), "strict scope returned an artifact whose document_id != requested doc"

    def test_legacy_scope_still_aggregates_for_v1_callers(self, client, db):
        """Backwards-compat check: the legacy ``include_descendants=true``
        mode (and the API default) MUST keep aggregating doc + parent +
        children. V1 inspector callers depend on this. The fix for #721
        is in the V2 callers (Inspector, Artifacts tab) — the endpoint
        contract for both modes stays.
        """
        folder = Document(
            name="case-folder",
            doc_type=DocType.folder,
            status=Status.completed,
        )
        db.save(folder)
        page = Document(
            name="page.jpg",
            doc_type=DocType.file,
            file_type=FileType.image,
            parent_id=folder.id,
            status=Status.completed,
        )
        db.save(page)
        _make_artifact(db, folder.id, "catalogue", "folder catalogue")
        _make_artifact(db, page.id, "transcription", "page text")

        # Legacy mode: page sees its own + parent's artifacts.
        r = client.get(
            f"/api/artifacts/document/{page.id}?include_descendants=true"
        )
        assert r.status_code == 200
        data = r.json()
        artifact_types = sorted(a["artifact_type"] for a in data["items"])
        assert artifact_types == ["catalogue", "transcription"], (
            f"legacy mode broke aggregation: {artifact_types}"
        )

    def test_filter_by_artifact_type(self, client, db):
        doc = _make_doc(db)
        _make_artifact(db, doc.id, "transcription")
        _make_artifact(db, doc.id, "summary")
        r = client.get(f"/api/artifacts/document/{doc.id}?artifact_type=summary")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 1
        assert data["items"][0]["artifact_type"] == "summary"

    def test_pagination_limit(self, client, db):
        doc = _make_doc(db)
        for i in range(5):
            _make_artifact(db, doc.id, "transcription", f"page {i}")
        r = client.get(f"/api/artifacts/document/{doc.id}?limit=2")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 5
        assert len(data["items"]) == 2

    def test_pagination_offset(self, client, db):
        doc = _make_doc(db)
        for i in range(3):
            _make_artifact(db, doc.id, "transcription", f"page {i}")
        r = client.get(f"/api/artifacts/document/{doc.id}?offset=2")
        assert r.status_code == 200
        data = r.json()
        assert len(data["items"]) == 1

    def test_page_child_artifacts_ordered_by_sequence(self, client, db):
        """Page-child artifacts must come back in page-sequence order (ascending),
        not creation-time order (#1271).  Create artifacts in reverse creation
        order so that any created_at-descending sort would return them wrong."""
        from datetime import timedelta

        parent = Document(
            name="report.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
            path="/path/report.pdf",
            status=Status.completed,
        )
        db.save(parent)

        page1 = Document(name="report.pdf - Page 1", doc_type=DocType.page, parent_id=parent.id, sequence=1, status=Status.completed)
        page2 = Document(name="report.pdf - Page 2", doc_type=DocType.page, parent_id=parent.id, sequence=2, status=Status.completed)
        page3 = Document(name="report.pdf - Page 3", doc_type=DocType.page, parent_id=parent.id, sequence=3, status=Status.completed)
        db.save(page1)
        db.save(page2)
        db.save(page3)

        # Artifacts created in reverse page order so created_at DESC would give [3,2,1].
        base = datetime(2024, 1, 1, 12, 0, 0)
        a3 = Artifact(document_id=page3.id, artifact_type="transcription", content="page 3 text", version=1, created_at=base)
        a2 = Artifact(document_id=page2.id, artifact_type="transcription", content="page 2 text", version=1, created_at=base + timedelta(seconds=1))
        a1 = Artifact(document_id=page1.id, artifact_type="transcription", content="page 1 text", version=1, created_at=base + timedelta(seconds=2))
        db.save(a3)
        db.save(a2)
        db.save(a1)

        r = client.get(f"/api/artifacts/document/{parent.id}")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 3
        contents = [a["content"] for a in data["items"]]
        assert contents == ["page 1 text", "page 2 text", "page 3 text"], (
            f"Expected ascending page order but got: {contents}"
        )

    def test_response_fields_present(self, client, db):
        doc = _make_doc(db)
        a = _make_artifact(db, doc.id, "transcription", "content here")
        r = client.get(f"/api/artifacts/document/{doc.id}")
        assert r.status_code == 200
        artifact = r.json()["items"][0]
        assert artifact["id"] == a.id
        assert artifact["document_id"] == doc.id
        assert artifact["content"] == "content here"
        assert "created_at" in artifact


# ---------------------------------------------------------------------------
# GET /api/artifacts/{artifact_id}
# ---------------------------------------------------------------------------


class TestGetArtifact:
    def test_returns_lineage_fields(self, client, db):
        doc = Document(name="source")
        db.save(doc)
        artifact = Artifact(
            document_id=doc.id,
            artifact_type="summary",
            source_artifact_id="upstream",
            source_document_id="original",
            run_id="run-1",
            step_name="summarize",
        )
        db.save(artifact)

        response = client.get(f"/api/artifacts/{artifact.id}")
        assert response.status_code == 200
        assert response.json()["step_name"] == "summarize"
        assert response.json()["source_artifact_id"] == "upstream"

    def test_returns_artifact_by_id(self, client, db):
        doc = _make_doc(db)
        a = _make_artifact(db, doc.id)
        r = client.get(f"/api/artifacts/{a.id}")
        assert r.status_code == 200
        assert r.json()["id"] == a.id

    def test_404_for_unknown_id(self, client):
        r = client.get("/api/artifacts/no-such-id")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/artifacts/ (list all)
# ---------------------------------------------------------------------------


class TestListAllArtifacts:
    def test_empty_library_returns_empty(self, client):
        r = client.get("/api/artifacts/")
        assert r.status_code == 200
        assert r.json()["count"] == 0

    def test_returns_all_artifacts(self, client, db):
        doc = _make_doc(db)
        _make_artifact(db, doc.id, "transcription")
        _make_artifact(db, doc.id, "summary")
        r = client.get("/api/artifacts/")
        assert r.status_code == 200
        assert r.json()["count"] == 2

    def test_filter_by_type(self, client, db):
        doc = _make_doc(db)
        _make_artifact(db, doc.id, "transcription")
        _make_artifact(db, doc.id, "entities")
        r = client.get("/api/artifacts/?artifact_type=entities")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 1
        assert data["items"][0]["artifact_type"] == "entities"

    def test_pagination(self, client, db):
        doc = _make_doc(db)
        for i in range(10):
            _make_artifact(db, doc.id, "transcription", f"p{i}")
        r = client.get("/api/artifacts/?limit=3&offset=7")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 10
        assert len(data["items"]) == 3

    def test_default_order_is_newest_first_across_pages(self, client, db):
        """DB-side ORDER BY created_at DESC must hold across page boundaries (#4319)."""
        from datetime import timedelta

        doc = _make_doc(db)
        base = datetime(2026, 7, 1, 12, 0, 0)
        ids_oldest_first = []
        for i in range(6):
            a = Artifact(
                document_id=doc.id,
                artifact_type="transcription",
                content=f"c{i}",
                created_at=base + timedelta(minutes=i),
            )
            db.save(a)
            ids_oldest_first.append(a.id)

        page1 = client.get("/api/artifacts/?limit=4&offset=0").json()
        page2 = client.get("/api/artifacts/?limit=4&offset=4").json()
        got = [item["id"] for item in page1["items"] + page2["items"]]
        assert got == list(reversed(ids_oldest_first))
        assert page1["count"] == 6
        assert page2["count"] == 6

    def test_offset_past_total_returns_empty_page_with_total(self, client, db):
        doc = _make_doc(db)
        _make_artifact(db, doc.id)
        r = client.get("/api/artifacts/?limit=5&offset=50")
        assert r.status_code == 200
        data = r.json()
        assert data["items"] == []
        assert data["count"] == 1

    def test_run_scoped_listing_orders_by_sequence(self, client, db):
        """A run's artifacts come back in pipeline order, not save order (#4319)."""
        from datetime import timedelta

        doc = _make_doc(db)
        base = datetime(2026, 7, 1, 12, 0, 0)
        # Saved out of pipeline order on purpose; a legacy row has no sequence.
        specs = [(3, "pass-c"), (1, "pass-a"), (None, "legacy"), (2, "pass-b")]
        ids_by_content = {}
        for i, (sequence, content) in enumerate(specs):
            a = Artifact(
                document_id=doc.id,
                artifact_type="transcription",
                content=content,
                run_id="run-1",
                sequence=sequence,
                created_at=base + timedelta(minutes=i),
            )
            db.save(a)
            ids_by_content[content] = a.id
        # Another run's artifact must not leak into the filter.
        _other = Artifact(
            document_id=doc.id,
            artifact_type="transcription",
            content="other-run",
            run_id="run-2",
            sequence=1,
        )
        db.save(_other)

        r = client.get("/api/artifacts/?run_id=run-1")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 4
        got = [item["content"] for item in data["items"]]
        # sequence ascending, NULLs (legacy) last
        assert got == ["pass-a", "pass-b", "pass-c", "legacy"]

    def test_step_name_filter(self, client, db):
        doc = _make_doc(db)
        for step in ("node-1", "node-1", "node-2"):
            a = Artifact(
                document_id=doc.id,
                artifact_type="transcription",
                run_id="run-1",
                step_name=step,
            )
            db.save(a)
        r = client.get("/api/artifacts/?run_id=run-1&step_name=node-2")
        assert r.status_code == 200
        data = r.json()
        assert data["count"] == 1
        assert data["items"][0]["step_name"] == "node-2"

    def test_ids_filter_returns_only_the_named_rows(self, client, db):
        doc = _make_doc(db)
        rows = [Artifact(document_id=doc.id, artifact_type="transcription") for _ in range(3)]
        for a in rows:
            db.save(a)
        r = client.get(f"/api/artifacts/?ids={rows[0].id}&ids={rows[2].id}")
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["count"] == 2
        assert {i["id"] for i in data["items"]} == {rows[0].id, rows[2].id}

    def test_artifacts_page_ids_filter(self, db):
        doc = _make_doc(db)
        rows = [Artifact(document_id=doc.id, artifact_type="transcription") for _ in range(3)]
        for a in rows:
            db.save(a)
        items, total = db.artifacts_page(ids=[rows[1].id, "no-such-id"], limit=10)
        assert total == 1
        assert [i.id for i in items] == [rows[1].id]
        assert db.artifacts_page(ids=[], limit=10)[1] == 0

    def test_artifacts_page_rejects_bad_bounds(self, db):
        import pytest

        with pytest.raises(ValueError):
            db.artifacts_page(limit=0)
        with pytest.raises(ValueError):
            db.artifacts_page(limit=1, offset=-1)


# ---------------------------------------------------------------------------
# GET /api/artifacts/types
# ---------------------------------------------------------------------------


class TestListArtifactTypes:
    def test_empty_returns_empty_list(self, client):
        r = client.get("/api/artifacts/types")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_returns_unique_types_sorted(self, client, db):
        doc = _make_doc(db)
        _make_artifact(db, doc.id, "transcription")
        _make_artifact(db, doc.id, "summary")
        _make_artifact(db, doc.id, "transcription")  # duplicate type
        r = client.get("/api/artifacts/types")
        assert r.status_code == 200
        types = r.json()["items"]
        assert types == sorted(set(types))
        assert "transcription" in types
        assert "summary" in types
        assert types.count("transcription") == 1


# ---------------------------------------------------------------------------
# DELETE /api/artifacts/{artifact_id}
# ---------------------------------------------------------------------------


class TestDeleteArtifact:
    def test_delete_translation_removes_scoped_embeddings(self, db, monkeypatch):
        from fichero_server.api.routes.document.artifacts import _delete_artifact_impl

        artifact = Artifact(document_id="doc-1", artifact_type="translation", content="hola")
        db.save(artifact)
        calls = []
        monkeypatch.setattr(
            db,
            "delete_artifact_embeddings",
            lambda artifact_id, embedding_scope: calls.append((artifact_id, embedding_scope)),
        )

        _delete_artifact_impl(db, artifact.id)

        assert calls == [(artifact.id, "translation")]
        assert db.get(Artifact, artifact.id) is None

    def test_delete_existing_artifact(self, client, db):
        doc = _make_doc(db)
        a = _make_artifact(db, doc.id)
        r = client.delete(f"/api/artifacts/{a.id}")
        assert r.status_code == 204

    def test_delete_removes_from_listing(self, client, db):
        doc = _make_doc(db)
        a = _make_artifact(db, doc.id)
        client.delete(f"/api/artifacts/{a.id}")
        r = client.get("/api/artifacts/")
        assert r.json()["count"] == 0

    def test_delete_nonexistent_returns_404(self, client):
        r = client.delete("/api/artifacts/no-such-id")
        assert r.status_code == 404

    def test_delete_writes_action_audit_and_emits(self, client, db, monkeypatch):
        doc = _make_doc(db)
        artifact = _make_artifact(db, doc.id)
        calls: list[tuple] = []
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change",
            lambda *a, **k: calls.append((a, k)),
        )

        r = client.delete(f"/api/artifacts/{artifact.id}")

        assert r.status_code == 204
        audits = [row for row in db.all(ActionAudit) if row.action_name == "artifact.delete"]
        assert len(audits) == 1
        assert audits[0].target_ids == [artifact.id]
        assert calls[-1][1]["type"] == "artifact.deleted"
        assert calls[-1][1]["artifact_ids"] == [artifact.id]


# ---------------------------------------------------------------------------
# include_descendants query (V2 inspector — strict per-document scope)
# ---------------------------------------------------------------------------


class TestIncludeDescendantsScope:
    """V2 inspector passes include_descendants=false to avoid
    'delete pops back' confusion where the parent artifact reappeared
    after deleting a sibling on the child.
    """

    def test_default_includes_parent_artifacts_for_page_doc(self, client, db):
        # Parent PDF holds the transcription; page child has none of its own.
        parent = _make_doc(db, name="parent.pdf")
        page = Document(
            name="page-1",
            doc_type=DocType.file,
            file_type=FileType.image,
            parent_id=parent.id,
            status=Status.completed,
        )
        db.save(page)
        _make_artifact(db, parent.id, "transcription", "from-parent")

        # Default behavior (V1): aggregate parent + children.
        r = client.get(f"/api/artifacts/document/{page.id}")
        assert r.status_code == 200
        contents = [a["content"] for a in r.json()["items"]]
        assert "from-parent" in contents

    def test_strict_scope_excludes_parent_artifacts(self, client, db):
        parent = _make_doc(db, name="parent.pdf")
        page = Document(
            name="page-1",
            doc_type=DocType.file,
            file_type=FileType.image,
            parent_id=parent.id,
            status=Status.completed,
        )
        db.save(page)
        _make_artifact(db, parent.id, "transcription", "from-parent")

        r = client.get(
            f"/api/artifacts/document/{page.id}",
            params={"include_descendants": "false"},
        )
        assert r.status_code == 200
        assert r.json()["count"] == 0

    def test_strict_scope_returns_own_artifact(self, client, db):
        doc = _make_doc(db)
        _make_artifact(db, doc.id, "transcription", "own")

        r = client.get(
            f"/api/artifacts/document/{doc.id}",
            params={"include_descendants": "false"},
        )
        assert r.status_code == 200
        assert r.json()["count"] == 1
        assert r.json()["items"][0]["content"] == "own"


# ---------------------------------------------------------------------------
# PUT /api/artifacts/{artifact_id} (V2 inspector edit)
# ---------------------------------------------------------------------------


class TestUpdateArtifact:
    def test_update_content_persists(self, client, db):
        doc = _make_doc(db)
        a = _make_artifact(db, doc.id, content="original")

        r = client.put(
            f"/api/artifacts/{a.id}",
            json={"content": "edited"},
        )
        assert r.status_code == 200
        assert r.json()["content"] == "edited"

        # Reload to confirm persistence.
        r2 = client.get(f"/api/artifacts/{a.id}")
        assert r2.json()["content"] == "edited"

    def test_update_preserves_provenance(self, client, db):
        doc = _make_doc(db)
        a = Artifact(
            document_id=doc.id,
            artifact_type="transcription",
            content="x",
            version=3,
            provider="dashscope",
            model="qwen3-vl-32b-instruct",
            created_at=datetime.now(),
        )
        db.save(a)

        client.put(f"/api/artifacts/{a.id}", json={"content": "y"})

        r = client.get(f"/api/artifacts/{a.id}")
        body = r.json()
        # Editing the content keeps the tool that made it on record.
        assert body["provider"] == "dashscope"
        assert body["model"] == "qwen3-vl-32b-instruct"
        assert body["version"] == 3

    def test_update_reviewed_flag(self, client, db):
        doc = _make_doc(db)
        a = _make_artifact(db, doc.id)

        r = client.put(f"/api/artifacts/{a.id}", json={"reviewed": True})
        assert r.status_code == 200
        assert r.json()["reviewed"] is True

    def test_update_nonexistent_returns_404(self, client):
        r = client.put("/api/artifacts/no-such-id", json={"content": "x"})
        assert r.status_code == 404

    def test_update_writes_action_audit_and_emits(self, client, db, monkeypatch):
        doc = _make_doc(db)
        artifact = _make_artifact(db, doc.id, content="before")
        calls: list[tuple] = []
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change",
            lambda *a, **k: calls.append((a, k)),
        )

        r = client.put(f"/api/artifacts/{artifact.id}", json={"content": "after"})

        assert r.status_code == 200
        audits = [row for row in db.all(ActionAudit) if row.action_name == "artifact.update"]
        assert len(audits) == 1
        assert audits[0].target_ids == [artifact.id]
        assert calls[-1][1]["type"] == "artifact.updated"
        assert calls[-1][1]["artifact_ids"] == [artifact.id]


# ---------------------------------------------------------------------------
# GET /api/artifacts/{id}/region — a line resolves to the ink it came from
# ---------------------------------------------------------------------------


class TestArtifactRegion:
    """#4309/#4418 — the one addressing scheme, served from one place.

    A historian who cannot point at the region a line came from has to TRUST
    the transcription. With regions she can CHECK it. Resolution lives on the
    server so there is a single answer to "where did this line come from" —
    two answers would be worse than none for archival material.
    """

    @staticmethod
    def _geometry_artifact(db, doc_id: str):
        from fichero_server.media.ocr_geometry import (
            OCRGeometryBox,
            OCRGeometryLevel,
            OCRGeometryResult,
        )

        geometry = OCRGeometryResult(
            text="alpha beta\ngamma delta",
            provider="apple_vision",
            model="VNRecognizeTextRequest",
            source="apple_vision_ocr",
            boxes=[
                OCRGeometryBox(
                    text=text,
                    bbox=bbox,
                    level=OCRGeometryLevel.WORD,
                    char_start=start,
                    char_end=end,
                    source="apple_vision_ocr",
                )
                for text, bbox, start, end in (
                    ("alpha", [0.1, 0.1, 0.2, 0.05], 0, 5),
                    ("beta", [0.35, 0.1, 0.15, 0.05], 6, 10),
                    ("gamma", [0.1, 0.3, 0.2, 0.05], 11, 16),
                    ("delta", [0.35, 0.3, 0.2, 0.05], 17, 22),
                )
            ],
        )
        artifact = Artifact(
            document_id=doc_id,
            artifact_type="transcription",
            content="alpha beta\ngamma delta",
            ocr_geometry=geometry,
            version=1,
            created_at=datetime.now(),
        )
        db.save(artifact)
        return artifact

    def test_line_resolves_to_its_region(self, client, db):
        doc = _make_doc(db)
        artifact = self._geometry_artifact(db, doc.id)

        r = client.get(f"/api/artifacts/{artifact.id}/region", params={"line": 1})

        assert r.status_code == 200
        body = r.json()
        assert body["geometry_status"] == "captured"
        assert [b["text"] for b in body["region"]["boxes"]] == ["gamma", "delta"]
        assert body["region"]["bbox"] == pytest.approx([0.1, 0.3, 0.45, 0.05])

    def test_char_span_resolves_to_a_tight_region(self, client, db):
        doc = _make_doc(db)
        artifact = self._geometry_artifact(db, doc.id)

        r = client.get(
            f"/api/artifacts/{artifact.id}/region",
            params={"char_start": 6, "char_end": 10},
        )

        assert r.status_code == 200
        assert [b["text"] for b in r.json()["region"]["boxes"]] == ["beta"]

    def test_an_artifact_without_geometry_says_why_rather_than_nothing(self, client, db):
        """Degrade honestly: no region, and the reason there is none.

        A null region alone cannot be told apart from "this page is blank",
        which is a claim about the page rather than about the engine.
        """
        from fichero_server.media.ocr_geometry import (
            OCRGeometryStatus,
            geometry_unavailable,
        )

        doc = _make_doc(db)
        artifact = Artifact(
            document_id=doc.id,
            artifact_type="transcription",
            content="alpha beta",
            ocr_geometry=geometry_unavailable(
                status=OCRGeometryStatus.NOT_SUPPORTED,
                provider="ollama",
                model="qwen2.5vl",
                reason="ollama/qwen2.5vl does not localize the text it reads",
            ),
            version=1,
            created_at=datetime.now(),
        )
        db.save(artifact)

        r = client.get(f"/api/artifacts/{artifact.id}/region", params={"line": 0})

        assert r.status_code == 200
        body = r.json()
        assert body["geometry_status"] == "not_supported"
        assert "does not localize" in body["geometry_reason"]
        assert body["region"] is None

    def test_geometry_never_recorded_reads_as_not_run(self, client, db):
        doc = _make_doc(db)
        artifact = _make_artifact(db, doc.id, content="alpha beta")

        r = client.get(f"/api/artifacts/{artifact.id}/region", params={"line": 0})

        assert r.status_code == 200
        assert r.json()["geometry_status"] == "not_run"
        assert r.json()["region"] is None

    def test_a_line_that_cannot_be_placed_returns_no_region(self, client, db):
        doc = _make_doc(db)
        artifact = self._geometry_artifact(db, doc.id)

        r = client.get(f"/api/artifacts/{artifact.id}/region", params={"line": 9})

        assert r.status_code == 200
        assert r.json()["geometry_status"] == "captured"
        assert r.json()["region"] is None

    def test_ambiguous_or_missing_addressing_is_rejected(self, client, db):
        doc = _make_doc(db)
        artifact = self._geometry_artifact(db, doc.id)
        base = f"/api/artifacts/{artifact.id}/region"

        assert client.get(base).status_code == 422
        assert client.get(base, params={"line": 0, "char_start": 0, "char_end": 5}).status_code == 422
        assert client.get(base, params={"char_start": 0}).status_code == 422
        assert client.get(base, params={"char_start": 5, "char_end": 5}).status_code == 422

    def test_region_for_a_missing_artifact_is_404(self, client):
        assert client.get("/api/artifacts/no-such-id/region", params={"line": 0}).status_code == 404


class TestDocumentTextRegions:
    """#4604 Phase 2: many spans -> page regions in ONE document-scoped call —
    the search heat map's shape. Resolves the newest CAPTURED geometry
    artifact itself; degrades honestly when there is none."""

    def _geometry_artifact(self, db, doc_id):
        # Reuse the single-span suite's fixture (a @staticmethod builder).
        return TestArtifactRegion._geometry_artifact(db, doc_id)

    def test_batch_spans_resolve_with_weights(self, client, db):
        doc = _make_doc(db)
        self._geometry_artifact(db, doc.id)

        r = client.post(
            f"/api/artifacts/document/{doc.id}/text-regions",
            json={"spans": [
                {"char_start": 6, "char_end": 10, "weight": 0.9},
                {"char_start": 0, "char_end": 5, "weight": 0.4},
            ]},
        )

        assert r.status_code == 200
        body = r.json()
        assert body["geometry_status"] == "captured"
        assert len(body["regions"]) == 2
        first, second = body["regions"]
        assert first["weight"] == 0.9
        assert [b["text"] for b in first["region"]["boxes"]] == ["beta"]
        assert second["weight"] == 0.4
        assert second["region"] is not None

    def test_document_without_geometry_says_why(self, client, db):
        doc = _make_doc(db)
        r = client.post(
            f"/api/artifacts/document/{doc.id}/text-regions",
            json={"spans": [{"char_start": 0, "char_end": 4}]},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["geometry_status"] == "not_run"
        assert body["regions"] == []
        assert body["geometry_reason"]

    def test_missing_document_is_404(self, client):
        r = client.post(
            "/api/artifacts/document/nope/text-regions",
            json={"spans": [{"char_start": 0, "char_end": 4}]},
        )
        assert r.status_code == 404


class TestTheAuditChainCarriesNoArtifactBody:
    """#5057: an artifact's body is in the artifact row once; the audit row holds its digest."""

    def test_create_audits_digests_not_the_body(self, client, db):
        doc = _make_doc(db)
        secret = "a page of transcription nobody should find in the audit chain"
        r = client.post(
            "/api/artifacts/",
            json={"document_id": doc.id, "artifact_type": "transcription",
                  "content": secret, "data": {"lines": [secret]}},
        )
        assert r.status_code == 200, r.text
        audit = next(a for a in db.all(ActionAudit) if a.action_name == "artifact.create")
        blob = audit.model_dump_json()
        assert secret not in blob, "the persisted ActionAudit row, not the ChangeSpec, is what leaked"
        assert "content_sha256" in blob and "data_sha256" in blob
        assert audit.params["document_id"] == doc.id, "ids and decisions stay in the row"

    def test_redo_of_an_undone_create_brings_the_same_artifact_back_whole(self, client, db):
        """Redo used to replay the create's audited params. With digests in place of the body
        that would make an EMPTY artifact (content is optional), so redo restores the deleted
        row's own snapshot instead: the same id, the same body."""
        doc = _make_doc(db)
        r = client.post(
            "/api/artifacts/",
            json={"document_id": doc.id, "artifact_type": "transcription", "content": "the page"},
        )
        artifact_id = r.json()["id"]
        forward = next(a for a in db.all(ActionAudit) if a.action_name == "artifact.create")

        assert client.post(f"/api/actions/audit/{forward.id}/undo").status_code == 200
        assert db.get(Artifact, artifact_id) is None
        inverse = next(a for a in db.all(ActionAudit) if a.inverse_of == forward.id)
        redo = client.post(f"/api/actions/audit/{inverse.id}/undo")
        assert redo.status_code == 200, redo.text

        restored = db.get(Artifact, artifact_id)
        assert restored is not None, "redo brings back the SAME artifact id"
        assert restored.content == "the page"
        assert [a for a in db.all(Artifact) if a.document_id == doc.id] == [restored]
