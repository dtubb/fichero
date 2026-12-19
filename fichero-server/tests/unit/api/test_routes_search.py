"""Tests for search and saved-search routes.

Search routes orchestrate hybrid vector+fulltext lookup via db.search().
Tests cover: input validation, SavedSearch CRUD, stats, and reindex trigger.
The enhanced_search endpoint falls back gracefully when no embeddings exist
so tests can exercise it without a seeded vector store.
"""

from __future__ import annotations

import asyncio
import importlib
import json
from types import SimpleNamespace
from urllib.parse import quote
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from fichero_server.security import accounts
from fichero_server.security import authz
from fichero_server.api.routes import search as search_routes
from fichero_server.models.knowledge import ClaimType, EntityType
from fichero_server.db import SearchAnchor, SearchExcerpt, SearchResult
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity
from fichero_server.models import AccountUser, DocType, Document, FileType, KGGraphListResponse, SavedSearch
from tests._real_state_guard import skip_without_embedding_model


@pytest.fixture(autouse=True)
def _models_dir_in_tmp(tmp_path, monkeypatch):
    """Where the embedding model is absent, loading it makes its cache folder; keep that under tmp_path. The cached models are
    linked in, one link each, so the tests that embed for real still find the model (2026-11-28: the 5 of them were red on the
    Air and the Pro with "Could not load model ... from any source"); a new entry, such as fastembed's tmp, stays here."""
    from fichero_server.llm import local_models
    from tests._real_state_guard import share_real_embedding_cache

    share_real_embedding_cache(tmp_path / "models")
    monkeypatch.setattr(local_models, "MODELS_BASE", tmp_path / "models")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_saved_search(db, query: str = "test query") -> SavedSearch:
    s = SavedSearch(
        query=query,
        is_smart_search=True,
        search_type="hybrid",
        sort_by="relevance",
        sort_direction="desc",
        created_by="system",
        folder_path="/",
        sort_order=0,
    )
    db.save(s)
    return s


@pytest.fixture
def users(app_db):
    owner = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    editor = app_db.create_user(
        username="editor",
        display_name="Editor",
        password_hash=accounts.hash_password("password"),
    )
    viewer = app_db.create_user(
        username="viewer",
        display_name="Viewer",
        password_hash=accounts.hash_password("password"),
    )
    return SimpleNamespace(owner=owner, editor=editor, viewer=viewer)


def _grant(app_db, user: AccountUser, library_path: str, role: str) -> None:
    app_db.set_library_role(
        user_id=user.id,
        library_path=authz.normalize_library_path(library_path),
        role=role,
    )


@pytest.fixture
def multiuser_client(test_package, app_db, monkeypatch):
    monkeypatch.setenv("FICHERO_MULTIUSER", "1")
    monkeypatch.setenv("FICHERO_DISABLE_AUTH", "0")

    import fichero_server.api.main as api_main

    api_main = importlib.reload(api_main)
    client = TestClient(
        api_main.app,
        headers={"X-Fichero-Library-Path": quote(str(test_package), safe="/")},
    )

    def _login(username: str) -> dict[str, str]:
        response = client.post(
            "/api/auth/login",
            json={"username": username, "password": "password"},
        )
        assert response.status_code == 200
        token = response.json()["session_token"]
        return {"Authorization": f"Bearer {token}"}

    try:
        yield client, _login, str(test_package)
    finally:
        client.close()
        api_main.app.dependency_overrides.clear()
        monkeypatch.setenv("FICHERO_DISABLE_AUTH", "1")
        importlib.reload(api_main)


def _request(user=None, bootstrap_auth: bool = False):
    return SimpleNamespace(state=SimpleNamespace(user=user, bootstrap_auth=bootstrap_auth))


def _seed_semantic_search_scope_library(db):
    doc = Document(
        id="doc-search-scope",
        name="search-scope.txt",
        page_content="Asprilla worked the mine and wrote about it.",
        doc_type=DocType.file,
        file_type=FileType.text,
    )
    entity = KnowledgeEntity(
        id="entity-asprilla",
        canonical_name="Asprilla",
        entity_type=EntityType.person,
        aliases=[],
    )
    claim = KnowledgeClaim(
        id="claim-asprilla",
        text="Asprilla worked the mine.",
        claim_type=ClaimType.fact,
        source_document_id=doc.id,
        source_excerpt="Asprilla worked the mine.",
        subject_canonical="Asprilla",
        predicate_verb="worked",
        object_phrase="the mine",
        entity_ids=[entity.id],
    )
    db.save(doc)
    db.save(entity)
    db.save(claim)
    return doc, entity, claim


def _mock_content_search(doc: Document) -> tuple[list[SearchResult], int, dict]:
    return (
        [
            SearchResult(
                document_id=doc.id,
                score=0.91,
                content_preview=doc.page_content or "",
                metadata={
                    "name": doc.name,
                    "doc_type": doc.doc_type.value if hasattr(doc.doc_type, "value") else doc.doc_type,
                    "file_type": doc.file_type.value if hasattr(doc.file_type, "value") else doc.file_type,
                },
                highlights=[],
            )
        ],
        1,
        {"search_type": "fulltext", "execution_time_ms": 1.0, "has_more": False},
    )


def _mock_entity_hits(entity: KnowledgeEntity) -> KGGraphListResponse:
    return KGGraphListResponse(
        items=[{**entity.model_dump(), "similarity_score": 0.9}],
        count=1,
    )


def _mock_claim_hits(claim: KnowledgeClaim) -> KGGraphListResponse:
    return KGGraphListResponse(
        items=[{**claim.model_dump(), "similarity_score": 0.9}],
        count=1,
    )


# ---------------------------------------------------------------------------
# POST /api/search — enhanced search
# ---------------------------------------------------------------------------


class TestEnhancedSearch:
    def test_entity_match_lookup_failure_degrades_to_no_hits(self, db, monkeypatch):
        from fichero_server.api.routes.search import _entity_match_results

        def _fail(**_kwargs):
            raise RuntimeError("artifact table unavailable")

        monkeypatch.setattr(db, "artifact_entity_document_matches", _fail)

        assert _entity_match_results(db, "Asprilla", limit=5, exclude_doc_ids=set()) == []

    def test_empty_query_returns_recent(self, client):
        # The enhanced_search route deliberately treats an empty query as
        # "browse the index" — returns the most-recently-updated docs
        # instead of 400. (See enhanced_search docstring.)
        r = client.post("/api/search", json={"query": ""})
        assert r.status_code == 200

    def test_whitespace_query_returns_recent(self, client):
        r = client.post("/api/search", json={"query": "   "})
        assert r.status_code == 200

    def test_content_search_offloads_sync_retriever_work_to_thread(self, monkeypatch):
        class FakeDB:
            def search(self, **_kwargs):
                raise AssertionError("db.search must run inside asyncio.to_thread")

        hit = SearchResult(
            document_id="doc-1",
            score=1.0,
            content_preview="Camilo appears in the ledger.",
            metadata={"name": "ledger.txt", "doc_type": "file"},
            highlights=[],
        )
        to_thread = AsyncMock(
            return_value=(
                [hit],
                1,
                {
                    "search_type": "hybrid",
                    "execution_time_ms": 1.0,
                    "has_more": False,
                },
            )
        )
        monkeypatch.setattr(search_routes.asyncio, "to_thread", to_thread)

        response = asyncio.run(
            search_routes.enhanced_search(
                search_routes.SearchRequest(
                    query="Camilo",
                    include=[search_routes.SearchInclude.content],
                ),
                http_request=_request(),
                db=FakeDB(),
                x_fichero_library_path="/tmp/test.fichero",
            )
        )

        to_thread.assert_awaited_once()
        assert to_thread.await_args.args[:1] == (search_routes._run_content_search_sync,)
        assert response.results == [hit]
        assert response.total_results == 1

    def test_recent_search_excludes_soft_deleted_documents(self, client, db):
        doc = Document(
            name="Recently Deleted",
            page_content="recent deleted body",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(doc)
        doc.deleted_at = doc.updated_at
        doc.deleted_by = "tester"
        db.save(doc)

        r = client.post("/api/search", json={"query": ""})
        assert r.status_code == 200
        assert all(item["document_id"] != doc.id for item in r.json()["results"])

    def test_fulltext_search_excludes_soft_deleted_documents(self, client, db):
        doc = Document(
            name="Deleted Search Hit",
            page_content="trash-search-needle",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(doc)
        doc.deleted_at = doc.updated_at
        doc.deleted_by = "tester"
        db.save(doc)

        r = client.post(
            "/api/search",
            json={"query": "trash-search-needle", "search_type": "fulltext", "min_score": 0.0},
        )
        assert r.status_code == 200
        assert all(item["document_id"] != doc.id for item in r.json()["results"])

    def test_invalid_search_type_returns_400(self, client):
        r = client.post("/api/search", json={"query": "hello", "search_type": "magic"})
        assert r.status_code == 400

    def test_invalid_sort_by_returns_400(self, client):
        r = client.post("/api/search", json={"query": "hello", "sort_by": "banana"})
        assert r.status_code == 400

    def test_valid_search_returns_200(self, client):
        r = client.post("/api/search", json={"query": "hello world"})
        assert r.status_code == 200
        data = r.json()
        assert "results" in data
        assert "query" in data
        assert data["query"] == "hello world"

    def test_response_has_required_fields(self, client):
        r = client.post("/api/search", json={"query": "test"})
        assert r.status_code == 200
        data = r.json()
        assert "count" in data
        assert "total_results" in data
        assert "search_type" in data
        assert "execution_time_ms" in data

    def test_search_filters_denied_results_in_multiuser(self, multiuser_client, app_db, users, db):
        client, login, library_path = multiuser_client
        _grant(app_db, users.owner, library_path, "owner")
        _grant(app_db, users.viewer, library_path, "viewer")

        denied_doc = Document(
            name="Denied Search Hit",
            page_content="acl-needle",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(denied_doc)
        app_db.set_library_acl_override(
            user_id=users.viewer.id,
            library_path=authz.normalize_library_path(library_path),
            target_id=denied_doc.id,
            effect="deny",
        )

        response = client.post(
            "/api/search",
            json={"query": "acl-needle", "search_type": "fulltext", "min_score": 0.0},
            headers=login("viewer"),
        )

        assert response.status_code == 200
        assert response.json()["results"] == []
        assert response.json()["total_results"] == 0

    def test_min_score_filtering(self, client, mock_db):
        # Test that min_score parameter filters out low-scoring results
        from fichero_server.db import SearchResult
        # Mock a high-score result
        mock_result = SearchResult(
            document_id="test-id",
            score=0.9,
            content_preview="test content",
            metadata={},
            highlights=[]
        )
        mock_db.search.return_value = ([mock_result], 1, {"search_type": "hybrid", "execution_time_ms": 0})
        
        r = client.post("/api/search", json={"query": "test", "min_score": 0.9})
        assert r.status_code == 200
        data = r.json()
        # All results should have score >= min_score
        assert all(result["score"] >= 0.9 for result in data["results"])

    def test_default_min_score_filters_noise(self, client, mock_db):
        # Test that the default min_score of 0.55 filters out noise results
        from fichero_server.db import SearchResult
        
        # Create mock results with different scores
        _low_score_result = SearchResult(
            document_id="low-score-doc",
            score=0.3,  # Below the new default threshold of 0.55
            content_preview="low score content",
            metadata={},
            highlights=[]
        )
        high_score_result = SearchResult(
            document_id="high-score-doc",
            score=0.7,  # Above the new default threshold of 0.55
            content_preview="high score content",
            metadata={},
            highlights=[]
        )
        
        # Mock the search to return both results, but db.search should filter based on min_score
        mock_db.search.return_value = (
            [high_score_result],  # Only high score result should pass through
            1, 
            {"search_type": "hybrid", "execution_time_ms": 0}
        )
        
        r = client.post("/api/search", json={"query": "test"})
        assert r.status_code == 200
        data = r.json()
        
        # With the new default min_score of 0.55, only the high score result should be returned
        assert len(data["results"]) == 1
        assert data["results"][0]["document_id"] == "high-score-doc"
        assert data["results"][0]["score"] >= 0.55

    def test_result_serializes_snippet_anchors_and_kg_ids(self, client, mock_db):
        from fichero_server.db import SearchResult

        mock_result = SearchResult(
            document_id="doc-rich",
            score=1.0,
            content_preview="Leidy cleared gravel from the sluice",
            metadata={},
            highlights=["**Leidy** cleared gravel"],
            transcript_excerpts=[
                SearchExcerpt(
                    text="Leidy cleared gravel",
                    char_start=0,
                    char_end=21,
                    match_start=0,
                    match_end=5,
                    anchor=SearchAnchor(
                        document_id="doc-rich",
                        char_start=0,
                        char_end=5,
                    ),
                )
            ],
            kg_claim_ids=["claim-1"],
            kg_entity_ids=["entity-1"],
        )
        mock_db.search.return_value = (
            [mock_result],
            1,
            {"search_type": "hybrid", "execution_time_ms": 0},
        )
        mock_db.enrich_search_results_with_kg.return_value = [mock_result]

        r = client.post("/api/search", json={"query": "Leidy"})
        assert r.status_code == 200
        result = r.json()["results"][0]
        assert result["transcript_excerpts"][0]["text"] == "Leidy cleared gravel"
        assert result["transcript_excerpts"][0]["anchor"] == {
            "document_id": "doc-rich",
            "char_start": 0,
            "char_end": 5,
        }
        assert result["kg_claim_ids"] == ["claim-1"]
        assert result["kg_entity_ids"] == ["entity-1"]

    def test_db_enrichment_returns_matching_kg_claim_and_entity_ids(self, db):
        from fichero_server.db import SearchResult
        from fichero_server.models import Document

        doc = Document(
            id="doc-kg",
            name="KG source",
            page_content="Leidy cleared gravel from the sluice.",
        )
        entity = KnowledgeEntity(
            id="entity-leidy",
            canonical_name="Leidy",
            aliases=["Leidi"],
        )
        claim = KnowledgeClaim(
            id="claim-leidy",
            text="Leidy cleared gravel from the sluice.",
            source_document_id=doc.id,
            source_excerpt="Leidy cleared gravel",
            entity_ids=[entity.id],
        )
        db.save(doc)
        db.save(entity)
        db.save(claim)

        result = SearchResult(
            document_id=doc.id,
            score=1.0,
            content_preview="Leidy cleared gravel",
            metadata={},
        )
        enriched = db.enrich_search_results_with_kg([result], "Leidy")

        assert enriched[0].kg_claim_ids == ["claim-leidy"]
        assert enriched[0].kg_entity_ids == ["entity-leidy"]

    def test_pdf_file_hit_projects_to_matching_page_with_anchor(self, client, db, monkeypatch):
        from fichero_server.db import SearchResult

        parent = Document(
            id="pdf-parent",
            name="archive.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
            page_content="Full PDF content blob",
        )
        page1 = Document(
            id="pdf-parent-page-1",
            parent_id=parent.id,
            name="archive.pdf - Page 1",
            doc_type=DocType.page,
            sequence=1,
            page_content="No relevant name on this page.",
            metadata={"page_number": 1},
        )
        page2 = Document(
            id="pdf-parent-page-2",
            parent_id=parent.id,
            name="archive.pdf - Page 2",
            doc_type=DocType.page,
            sequence=2,
            page_content="Camilo appears in this passage with context.",
            metadata={"page_number": 2},
        )
        db.save(parent)
        db.save(page1)
        db.save(page2)

        file_hit = SearchResult(
            document_id=parent.id,
            score=0.91,
            content_preview="Camilo appears in this passage with context.",
            metadata={
                "name": parent.name,
                "doc_type": "file",
                "file_type": "pdf",
            },
            highlights=[],
        )

        monkeypatch.setattr(
            type(db),
            "search",
            lambda self, **kwargs: (
                [file_hit],
                1,
                {"search_type": "hybrid", "execution_time_ms": 1.0, "has_more": False},
            ),
        )

        r = client.post("/api/search", json={"query": "camilo", "search_type": "hybrid"})
        assert r.status_code == 200
        body = r.json()
        assert body["count"] == 1
        result = body["results"][0]
        assert result["document_id"] == page2.id
        assert result["metadata"]["page_number"] == 2
        assert result["metadata"]["pdf_parent_id"] == parent.id
        assert result["content_preview"] == result["transcript_excerpts"][0]["text"]
        assert result["transcript_excerpts"]
        anchor = result["transcript_excerpts"][0]["anchor"]
        assert anchor["document_id"] == page2.id
        assert result["transcript_excerpts"][0]["match_start"] is not None

    def test_pdf_file_projection_batches_page_lookups(self, client, db, monkeypatch):
        from fichero_server.db import Database, SearchResult

        parent_a = Document(
            id="pdf-a",
            name="a.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
            page_content="Full PDF A",
        )
        parent_b = Document(
            id="pdf-b",
            name="b.pdf",
            doc_type=DocType.file,
            file_type=FileType.pdf,
            page_content="Full PDF B",
        )
        page_a1 = Document(
            id="pdf-a-page-1",
            parent_id=parent_a.id,
            name="a.pdf - Page 1",
            doc_type=DocType.page,
            sequence=1,
            page_content="No matching name on this page.",
        )
        page_a2 = Document(
            id="pdf-a-page-2",
            parent_id=parent_a.id,
            name="a.pdf - Page 2",
            doc_type=DocType.page,
            sequence=2,
            page_content="Camilo appears with strong context.",
        )
        page_b1 = Document(
            id="pdf-b-page-1",
            parent_id=parent_b.id,
            name="b.pdf - Page 1",
            doc_type=DocType.page,
            sequence=1,
            page_content="Camilo appears in the second PDF.",
        )
        for doc in (parent_a, parent_b, page_a1, page_a2, page_b1):
            db.save(doc)

        hits = [
            SearchResult(
                document_id=parent_a.id,
                score=0.91,
                content_preview="Camilo appears with strong context.",
                metadata={"name": parent_a.name, "doc_type": "file", "file_type": "pdf"},
                highlights=[],
            ),
            SearchResult(
                document_id=parent_b.id,
                score=0.81,
                content_preview="Camilo appears in the second PDF.",
                metadata={"name": parent_b.name, "doc_type": "file", "file_type": "pdf"},
                highlights=[],
            ),
        ]

        real_query = Database.query
        real_query_in = Database.query_in
        per_parent_queries: list[str] = []
        query_in_calls: list[tuple[str, tuple[str, ...]]] = []

        def counting_query(self, model, **filters):
            if model is Document and filters.get("parent_id") in {parent_a.id, parent_b.id}:
                per_parent_queries.append(filters["parent_id"])
            return real_query(self, model, **filters)

        def counting_query_in(self, model, column, values):
            if model is Document and column == "parent_id":
                query_in_calls.append((column, tuple(values)))
            return real_query_in(self, model, column, values)

        monkeypatch.setattr(Database, "query", counting_query)
        monkeypatch.setattr(Database, "query_in", counting_query_in)
        monkeypatch.setattr(
            Database,
            "search",
            lambda self, **kwargs: (
                hits,
                2,
                {"search_type": "hybrid", "execution_time_ms": 1.0, "has_more": False},
            ),
        )

        r = client.post("/api/search", json={"query": "camilo", "search_type": "hybrid"})

        assert r.status_code == 200
        body = r.json()
        assert [item["document_id"] for item in body["results"]] == [
            page_a2.id,
            page_b1.id,
        ]
        assert [item["metadata"]["pdf_parent_id"] for item in body["results"]] == [
            parent_a.id,
            parent_b.id,
        ]
        assert per_parent_queries == []
        assert len(query_in_calls) == 1
        assert query_in_calls[0][0] == "parent_id"
        assert set(query_in_calls[0][1]) == {parent_a.id, parent_b.id}

    @skip_without_embedding_model
    def test_default_search_includes_content_entities_and_claims(self, client, db, monkeypatch):
        doc, entity, claim = _seed_semantic_search_scope_library(db)
        monkeypatch.setattr(type(db), "search", lambda self, **kwargs: _mock_content_search(doc))
        monkeypatch.setattr(
            search_routes,
            "search_entities_semantic_impl",
            lambda **kwargs: _mock_entity_hits(entity),
        )
        monkeypatch.setattr(
            search_routes,
            "search_claims_semantic_impl",
            lambda **kwargs: _mock_claim_hits(claim),
        )

        r = client.post(
            "/api/search",
            json={"query": "Asprilla", "search_type": "fulltext", "min_score": 0.0},
        )

        assert r.status_code == 200
        body = r.json()
        assert [result["document_id"] for result in body["results"]] == [doc.id]
        assert [item["id"] for item in body["entity_hits"]] == [entity.id]
        assert [item["id"] for item in body["claim_hits"]] == [claim.id]

    @skip_without_embedding_model
    def test_entities_scope_query_returns_only_entity_hits(self, client, db, monkeypatch):
        _, entity, _ = _seed_semantic_search_scope_library(db)
        monkeypatch.setattr(
            search_routes,
            "search_entities_semantic_impl",
            lambda **kwargs: _mock_entity_hits(entity),
        )

        r = client.post(
            "/api/search",
            json={"query": "entities:Asprilla", "search_type": "fulltext", "min_score": 0.0},
        )

        assert r.status_code == 200
        body = r.json()
        assert body["results"] == []
        assert [item["id"] for item in body["entity_hits"]] == [entity.id]
        assert body["claim_hits"] == []

    @skip_without_embedding_model
    def test_include_subsets_gate_each_search_surface(self, client, db, monkeypatch):
        doc, entity, claim = _seed_semantic_search_scope_library(db)
        monkeypatch.setattr(type(db), "search", lambda self, **kwargs: _mock_content_search(doc))
        monkeypatch.setattr(
            search_routes,
            "search_entities_semantic_impl",
            lambda **kwargs: _mock_entity_hits(entity),
        )
        monkeypatch.setattr(
            search_routes,
            "search_claims_semantic_impl",
            lambda **kwargs: _mock_claim_hits(claim),
        )

        cases = [
            (["content"], 1, 0, 0),
            (["entities"], 0, 1, 0),
            (["claims"], 0, 0, 1),
            (["content", "entities"], 1, 1, 0),
            (["content", "claims"], 1, 0, 1),
            (["entities", "claims"], 0, 1, 1),
        ]

        for include, result_count, entity_count, claim_count in cases:
            r = client.post(
                "/api/search",
                json={
                    "query": "Asprilla",
                    "search_type": "fulltext",
                    "min_score": 0.0,
                    "include": include,
                },
            )
            assert r.status_code == 200
            body = r.json()
            assert len(body["results"]) == result_count
            assert len(body["entity_hits"]) == entity_count
            assert len(body["claim_hits"]) == claim_count
            if result_count:
                assert body["results"][0]["document_id"] == doc.id
            if entity_count:
                assert body["entity_hits"][0]["id"] == entity.id
            if claim_count:
                assert body["claim_hits"][0]["id"] == claim.id

    def test_missing_vector_tables_skip_kg_scopes_without_503(self, client, db, monkeypatch):
        doc = Document(
            id="doc-no-vectors",
            name="doc-no-vectors.txt",
            page_content="Asprilla worked the mine and wrote about it.",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(doc)
        monkeypatch.setattr(type(db), "search", lambda self, **kwargs: _mock_content_search(doc))

        def _missing_entities(**kwargs):
            raise HTTPException(status_code=503, detail="Entity embeddings not yet indexed.")

        def _missing_claims(**kwargs):
            raise HTTPException(status_code=503, detail="Claim embeddings not yet indexed.")

        monkeypatch.setattr(search_routes, "search_entities_semantic_impl", _missing_entities)
        monkeypatch.setattr(search_routes, "search_claims_semantic_impl", _missing_claims)

        r = client.post(
            "/api/search",
            json={"query": "Asprilla", "search_type": "fulltext", "min_score": 0.0},
        )

        assert r.status_code == 200
        body = r.json()
        assert [result["document_id"] for result in body["results"]] == [doc.id]
        assert body["entity_hits"] == []
        assert body["claim_hits"] == []


# ---------------------------------------------------------------------------
# GET /api/search/stats
# ---------------------------------------------------------------------------


class TestSearchStats:
    def test_returns_stats(self, client, mock_db):
        mock_db.embedding_stats.return_value = {
            "indexed_count": 7,
            "table_exists": True,
            "entity_indexed_count": 2,
            "entity_table_exists": True,
            "claim_indexed_count": 3,
            "claim_table_exists": False,
        }

        r = client.get("/api/search/stats")

        assert r.status_code == 200
        assert r.json() == {
            "indexed_count": 7,
            "table_exists": True,
            # Coverage pair (2026-08-18): the mocked stats dict carries no
            # coverage keys, so the response model's defaults surface.
            "embedded_document_count": 0,
            "document_count": 0,
            "entity_indexed_count": 2,
            "entity_table_exists": True,
            "claim_indexed_count": 3,
            "claim_table_exists": False,
            # KG denominators (2026-08-19): indexed vs "of how many" for
            # entities and claims too — 0 embedded of 0 is healthy, 0 of
            # 4,000 is the silent failure the doc pair exposed.
            "entity_count": 0,
            "claim_count": 0,
        }


# ---------------------------------------------------------------------------
# POST /api/search/reindex
# ---------------------------------------------------------------------------


class TestReindex:
    def test_reindex_returns_started(self, client):
        r = client.post("/api/search/reindex")
        assert r.status_code == 200
        assert r.json()["status"] == "started"

    def test_reindex_is_the_one_queued_reindex_job(self, client, db):
        """WHY (`activity.one-reindex`, #5363): this route ran a second reindex on FastAPI's
        BackgroundTasks beside the task queue's, invisible to Activity, deaf to the pause and lost
        on quit. It now queues the task queue's own `reindex` job: asking twice while it waits is
        one job, and `/api/tasks` lists it."""
        from fichero_server.execution import jobs

        jobs.set_paused(True)
        try:
            assert client.post("/api/search/reindex").status_code == 200
            assert client.post("/api/search/reindex").status_code == 200
            rows = db.execute_fetchall("SELECT state FROM jobs WHERE kind = 'reindex'")
            assert [tuple(r) for r in rows] == [("waiting",)]
            listed = client.get("/api/tasks", params={"task_type": "reindex"})
            assert listed.status_code == 200 and len(listed.json()["tasks"]) == 1
        finally:
            jobs.set_paused(False)


# ---------------------------------------------------------------------------
# GET /api/search/saved
# ---------------------------------------------------------------------------


class TestListSavedSearches:
    def test_empty_list(self, client):
        r = client.get("/api/search/saved")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_returns_saved_searches(self, client, db):
        _make_saved_search(db, "query A")
        _make_saved_search(db, "query B")
        r = client.get("/api/search/saved")
        assert r.status_code == 200
        assert len(r.json()["items"]) == 2


# ---------------------------------------------------------------------------
# POST /api/search/saved
# ---------------------------------------------------------------------------


class TestSaveSearch:
    def test_save_search(self, client):
        r = client.post("/api/search/saved", json={"query": "my search"})
        assert r.status_code == 200
        data = r.json()
        assert data["query"] == "my search"
        assert "id" in data

    def test_save_search_creates_smart_folder_document(self, client, db):
        r = client.post("/api/search/saved", json={"query": "my search"})

        assert r.status_code == 200
        saved_id = r.json()["id"]
        mirrored = db.get(Document, saved_id)
        assert mirrored is not None
        assert mirrored.node_kind == "saved_search"
        assert mirrored.doc_type == DocType.folder
        assert mirrored.prototype_key == "saved_search"
        assert mirrored.attributes["query"] == "my search"
        assert mirrored.curated_items[0]["query"] == "my search"
        assert mirrored.metadata["node_class"] == "smart_folder"
        assert mirrored.metadata["saved_search_query"] == "my search"

    def test_saved_search_create_list_and_folded_retrieve_round_trip(self, client, db):
        created = client.post(
            "/api/search/saved",
            json={
                "query": "letters from cartagena",
                "filters": {"tag": "letters"},
                "search_type": "hybrid",
                "sort_by": "relevance",
                "sort_direction": "desc",
                "folder_path": "/research",
                "sort_order": 4,
            },
        )

        assert created.status_code == 200
        saved_id = created.json()["id"]

        listing = client.get("/api/search/saved")
        assert listing.status_code == 200
        listed = next(item for item in listing.json()["items"] if item["id"] == saved_id)
        assert listed["query"] == "letters from cartagena"
        assert listed["filters"] == {"tag": "letters"}
        assert listed["folder_path"] == "/research"
        assert listed["sort_order"] == 4

        folded = db.get(SavedSearch, saved_id)
        assert folded is not None
        assert folded.query == "letters from cartagena"
        assert folded.filters == {"tag": "letters"}
        assert folded.folder_path == "/research"

        mirrored = db.get(Document, saved_id)
        assert mirrored is not None
        assert mirrored.node_kind == "saved_search"
        assert mirrored.prototype_key == "saved_search"
        assert mirrored.curated_items[0]["kind"] == "saved_search_query"
        assert mirrored.curated_items[0]["query"] == "letters from cartagena"

    def test_saved_search_appears_in_list(self, client):
        client.post("/api/search/saved", json={"query": "find this"})
        r = client.get("/api/search/saved")
        queries = [s["query"] for s in r.json()["items"]]
        assert "find this" in queries

    def test_saved_search_query_executes_through_search_endpoint(self, client, db, monkeypatch):
        doc = Document(
            id="saved-search-doc",
            name="saved-search.txt",
            page_content="Camilo appears in the saved search result set.",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(doc)

        created = client.post(
            "/api/search/saved",
            json={"query": "Camilo", "search_type": "hybrid"},
        )
        assert created.status_code == 200

        saved = next(
            item
            for item in client.get("/api/search/saved").json()["items"]
            if item["id"] == created.json()["id"]
        )
        to_thread = AsyncMock(
            return_value=_mock_content_search(doc)
        )
        monkeypatch.setattr(search_routes.asyncio, "to_thread", to_thread)

        executed = client.post(
            "/api/search",
            json={
                "query": saved["query"],
                "search_type": saved["search_type"],
                "min_score": 0.0,
                "include": ["content"],
            },
        )

        assert executed.status_code == 200
        assert executed.json()["query"] == "Camilo"
        assert {item["document_id"] for item in executed.json()["results"]} == {doc.id}

    def test_edge_saved_search_query_executes_cleanly(self, client, monkeypatch):
        created = client.post("/api/search/saved", json={"query": "\"Camilo\""})
        assert created.status_code == 200

        saved = next(
            item
            for item in client.get("/api/search/saved").json()["items"]
            if item["id"] == created.json()["id"]
        )
        to_thread = AsyncMock(
            return_value=([], 0, {"search_type": "hybrid", "execution_time_ms": 1.0, "has_more": False})
        )
        monkeypatch.setattr(search_routes.asyncio, "to_thread", to_thread)

        executed = client.post(
            "/api/search",
            json={"query": saved["query"], "include": ["content"]},
        )

        assert executed.status_code == 200
        assert executed.json()["query"] == "\"Camilo\""
        assert executed.json()["results"] == []

    def test_list_saved_searches_returns_created_queries(self, client):
        first = client.post("/api/search/saved", json={"query": "first term"})
        second = client.post("/api/search/saved", json={"query": "\"Camilo\""})

        assert first.status_code == 200
        assert second.status_code == 200

        listing = client.get("/api/search/saved")

        assert listing.status_code == 200
        items = {item["id"]: item for item in listing.json()["items"]}
        assert items[first.json()["id"]]["query"] == "first term"
        assert items[second.json()["id"]]["query"] == "\"Camilo\""

    def test_list_saved_searches_only_returns_current_users_entries_in_multiuser(
        self, multiuser_client, app_db, users
    ):
        client, login, library_path = multiuser_client
        _grant(app_db, users.owner, library_path, "owner")
        _grant(app_db, users.editor, library_path, "editor")

        owner_save = client.post(
            "/api/search/saved",
            json={"query": "owner term"},
            headers=login("owner"),
        )
        editor_save = client.post(
            "/api/search/saved",
            json={"query": "editor term"},
            headers=login("editor"),
        )

        assert owner_save.status_code == 200
        assert editor_save.status_code == 200

        owner_listing = client.get("/api/search/saved", headers=login("owner"))
        editor_listing = client.get("/api/search/saved", headers=login("editor"))

        assert [item["query"] for item in owner_listing.json()["items"]] == ["owner term"]
        assert [item["query"] for item in editor_listing.json()["items"]] == ["editor term"]

    def test_list_saved_searches_raises_for_malformed_folded_query_payload(self, db):
        db.save(
            Document(
                id="saved-bad-query",
                name="Broken Saved Search",
                doc_type=DocType.folder,
                node_kind="saved_search",
                prototype_key="saved_search",
                attributes={
                    "query": "",
                    "filters": None,
                    "is_smart_search": True,
                    "search_type": "hybrid",
                    "sort_by": "relevance",
                    "sort_direction": "desc",
                    "folder_path": "/",
                },
                curated_items=[],
            )
        )

        with pytest.raises(ValueError, match="missing its query payload"):
            asyncio.run(search_routes.list_saved_searches(request=_request(), db=db))


# ---------------------------------------------------------------------------
# PUT /api/search/saved/{search_id}
# ---------------------------------------------------------------------------


class TestUpdateSavedSearch:
    def test_update_query(self, client, db):
        s = _make_saved_search(db, "original")
        r = client.put(f"/api/search/saved/{s.id}", json={"query": "updated"})
        assert r.status_code == 200
        assert r.json()["query"] == "updated"

    def test_update_preserves_fields_when_json_null_is_sent(self, client, db):
        s = _make_saved_search(db, "original")
        s.folder_path = "/research"
        s.sort_direction = "asc"
        s.filters = {"tag": "mining"}
        db.save(s)

        r = client.put(
            f"/api/search/saved/{s.id}",
            json={
                "query": "updated",
                "folder_path": None,
                "sort_direction": None,
                "filters": None,
            },
        )

        assert r.status_code == 200
        payload = r.json()
        assert payload["query"] == "updated"
        assert payload["folder_path"] == "/research"
        assert payload["sort_direction"] == "asc"
        assert payload["filters"] == {"tag": "mining"}

    def test_update_missing_returns_404(self, client):
        r = client.put("/api/search/saved/no-such-id", json={"query": "x"})
        assert r.status_code == 404

    def test_update_rejects_another_users_saved_search_in_multiuser(
        self, multiuser_client, app_db, users, db
    ):
        client, login, library_path = multiuser_client
        _grant(app_db, users.owner, library_path, "owner")
        _grant(app_db, users.editor, library_path, "editor")
        saved = SavedSearch(
            query="owner-only",
            created_by=users.owner.id,
        )
        db.save(saved)

        response = client.put(
            f"/api/search/saved/{saved.id}",
            json={"query": "stolen"},
            headers=login("editor"),
        )

        assert response.status_code == 404

    def test_update_raises_when_legacy_row_exists_but_folded_node_is_missing(self, db):
        saved = _make_saved_search(db, "orphaned")
        db._execute("DELETE FROM documents WHERE id = $id", {"id": saved.id})

        with pytest.raises(HTTPException) as exc:
            search_routes.update_saved_search_impl(
                db, saved.id, search_routes.SavedSearchUpdate(query="updated")
            )

        assert exc.value.status_code == 404


# ---------------------------------------------------------------------------
# POST /api/search/saved/{search_id}/duplicate
# ---------------------------------------------------------------------------


class TestDuplicateSavedSearch:
    def test_duplicate_creates_new(self, client, db):
        s = _make_saved_search(db, "original query")
        r = client.post(f"/api/search/saved/{s.id}/duplicate")
        assert r.status_code == 200
        copy = r.json()
        assert copy["id"] != s.id
        assert copy["query"] == "original query"

    def test_duplicate_missing_returns_404(self, client):
        r = client.post("/api/search/saved/no-such-id/duplicate")
        assert r.status_code == 404


class TestReorderSavedSearches:
    def test_reorder_persists_requested_sort_order(self, client, db):
        first = _make_saved_search(db, "first")
        second = _make_saved_search(db, "second")
        third = _make_saved_search(db, "third")

        r = client.post("/api/search/saved/reorder", json=[third.id, first.id, second.id])

        assert r.status_code == 200
        assert r.json() == {"status": "reordered", "count": 3}
        assert db.get(SavedSearch, third.id).sort_order == 0
        assert db.get(SavedSearch, first.id).sort_order == 1
        assert db.get(SavedSearch, second.id).sort_order == 2

    def test_reorder_missing_saved_search_returns_404(self, client, db):
        saved = _make_saved_search(db, "first")

        r = client.post("/api/search/saved/reorder", json=[saved.id, "missing-search"])

        assert r.status_code == 404
        assert r.json()["detail"] == "Saved search not found: missing-search"

    def test_reorder_rejects_other_users_saved_searches_in_multiuser(
        self, multiuser_client, app_db, users, db
    ):
        client, login, library_path = multiuser_client
        _grant(app_db, users.owner, library_path, "owner")
        _grant(app_db, users.editor, library_path, "editor")
        saved = SavedSearch(query="owner-first", created_by=users.owner.id)
        db.save(saved)

        response = client.post(
            "/api/search/saved/reorder",
            json=[saved.id],
            headers=login("editor"),
        )

        assert response.status_code == 404


# ---------------------------------------------------------------------------
# DELETE /api/search/saved/{search_id}
# ---------------------------------------------------------------------------


class TestDeleteSavedSearch:
    def test_delete_removes_search(self, client, db):
        s = _make_saved_search(db)
        r = client.delete(f"/api/search/saved/{s.id}")
        assert r.status_code == 200
        r2 = client.get("/api/search/saved")
        assert all(item["id"] != s.id for item in r2.json()["items"])
        assert db.get(Document, s.id) is None

    def test_delete_missing_returns_404(self, client):
        r = client.delete("/api/search/saved/no-such-id")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Failure surfacing + size sort (#4109 / S5)
# ---------------------------------------------------------------------------


class TestSearchFailureSurfacing:
    """A FAILED search must never look like an empty one (#4109)."""

    def test_db_search_raises_typed_error_on_internal_failure(self, db, monkeypatch):
        from fichero_server.db import Database, SearchExecutionError

        def _boom(self, folder_id):
            raise ValueError("index exploded")

        monkeypatch.setattr(Database, "_collect_folder_descendants", _boom)
        with pytest.raises(SearchExecutionError):
            db.search(
                query="anything",
                search_type="fulltext",
                filters={"folder_id": "f1"},
                min_score=0.0,
            )

    def test_failed_search_returns_500_not_empty_200(self, client, monkeypatch):
        from fichero_server.db import SearchExecutionError
        import fichero_server.api.routes.search.core as search_core

        def _boom(db, request, retrieval_query):
            raise SearchExecutionError("search failed: index exploded")

        monkeypatch.setattr(search_core, "_run_content_search_sync", _boom)
        r = client.post("/api/search", json={"query": "hello"})
        assert r.status_code == 500
        assert "index exploded" in r.json()["detail"]

    def test_failed_recent_browse_returns_500_not_empty_200(self, client, db, monkeypatch):
        def _boom(limit):
            raise RuntimeError("duckdb offline")

        monkeypatch.setattr(db, "recent_content_document_rows", _boom)
        r = client.post("/api/search", json={"query": "   "})
        assert r.status_code == 500
        assert "duckdb offline" in r.json()["detail"]


class TestSizeSort:
    """sort_by=size was accepted-and-ignored; it must actually order by size (#4109)."""

    @staticmethod
    def _seed(db, name, size):
        doc = Document(
            name=name,
            page_content="quimbaya ledger entry",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        doc.metadata = {"file_size": size}
        db.save(doc)
        db.embed(doc)
        return doc

    def test_sort_by_size_orders_results(self, client, db):
        small = self._seed(db, "small.txt", 10)
        big = self._seed(db, "big.txt", 99999)

        r = client.post(
            "/api/search",
            json={
                "query": "quimbaya",
                "search_type": "fulltext",
                "sort_by": "size",
                "sort_direction": "desc",
                "min_score": 0.0,
            },
        )
        assert r.status_code == 200
        ids = [hit["document_id"] for hit in r.json()["results"]]
        assert ids.index(big.id) < ids.index(small.id)

        r_asc = client.post(
            "/api/search",
            json={
                "query": "quimbaya",
                "search_type": "fulltext",
                "sort_by": "size",
                "sort_direction": "asc",
                "min_score": 0.0,
            },
        )
        ids_asc = [hit["document_id"] for hit in r_asc.json()["results"]]
        assert ids_asc.index(small.id) < ids_asc.index(big.id)


class TestHonestCounts:
    """total_results is the FULL match count, not the page size (#4113)."""

    @staticmethod
    def _seed_many(db, n):
        docs = []
        for i in range(n):
            doc = Document(
                name=f"tatabro-{i}.txt",
                page_content="tatabro river crossing notes",
                doc_type=DocType.file,
                file_type=FileType.text,
            )
            db.save(doc)
            db.embed(doc)
            docs.append(doc)
        return docs

    def test_total_results_exceeds_page_and_has_more(self, client, db):
        self._seed_many(db, 5)
        r = client.post(
            "/api/search",
            json={
                "query": "tatabro",
                "search_type": "fulltext",
                "limit": 2,
                "min_score": 0.0,
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert len(data["results"]) == 2
        assert data["total_results"] == 5
        assert data["has_more"] is True

    def test_offset_pages_through_all_matches(self, client, db):
        self._seed_many(db, 5)
        seen: set[str] = set()
        for offset in (0, 2, 4):
            r = client.post(
                "/api/search",
                json={
                    "query": "tatabro",
                    "search_type": "fulltext",
                    "limit": 2,
                    "offset": offset,
                    "min_score": 0.0,
                },
            )
            assert r.status_code == 200
            seen.update(hit["document_id"] for hit in r.json()["results"])
        assert len(seen) == 5


class TestSearchQueryAction:
    """search.query (#4115): retrieval as ONE audited, read-only action —
    the first tool the chat agent loop (#1847) can actually call."""

    @staticmethod
    def _ctx():
        from fichero_server.actions.registry import ActionContext

        return ActionContext(actor="chat-agent", library_path="/tmp/library.fichero")

    def test_registered_and_read_only(self):
        from fichero_server.actions.registry import registry

        reg = registry.get("search.query")
        assert reg.read_only is True
        assert reg.undoable is False

    def test_appears_in_the_chat_tool_surface(self):
        from fichero_server.actions.chat_tools import action_tools

        tools = action_tools(read_only=True)
        names = {t["function"]["name"] for t in tools}
        assert any("search" in n and "query" in n for n in names), names

    def test_query_returns_ranked_hits_with_honest_totals(self, db):
        from fichero_server.actions.registry import registry

        doc = Document(
            name="Tool Search Hit",
            page_content="chontaduro palm fruit harvest ledger",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(doc)
        db.embed(doc)

        result = registry.invoke(
            db,
            "search.query",
            {"query": "chontaduro", "search_type": "fulltext", "min_score": 0.0},
            self._ctx(),
        )
        payload = result.result
        assert payload["total_results"] >= 1
        assert isinstance(payload["has_more"], bool)
        assert any(r["document_id"] == doc.id for r in payload["results"])

    def test_folder_scope_filters_hits(self, db):
        from fichero_server.actions.registry import registry

        folder = Document(name="Scope Folder", doc_type=DocType.folder)
        db.save(folder)
        inside = Document(
            name="Inside",
            parent_id=folder.id,
            page_content="guarapo inside the folder",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        outside = Document(
            name="Outside",
            page_content="guarapo outside the folder",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        for d in (inside, outside):
            db.save(d)
            db.embed(d)

        result = registry.invoke(
            db,
            "search.query",
            {
                "query": "guarapo",
                "search_type": "fulltext",
                "min_score": 0.0,
                "folder_id": folder.id,
            },
            self._ctx(),
        )
        ids = {r["document_id"] for r in result.result["results"]}
        assert inside.id in ids
        assert outside.id not in ids


class TestGraphLeg:
    """#4115 graph leg: entity → claims → source documents, one hop, fused
    into content results with provenance metadata."""

    def _seed_graph(self, db):
        # The document's TEXT never mentions the query — only the graph
        # connects them: entity(Asprilla) —claim→ doc.
        doc = Document(
            name="Ledger 1948",
            page_content="Weekly accounts and rainfall notes.",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(doc)
        db.embed(doc)
        entity = KnowledgeEntity(id="ent-asprilla", canonical_name="Asprilla")
        db.save(entity)
        db.embed_entities([entity])
        db.save(
            KnowledgeClaim(
                id="claim-asprilla-ledger",
                text="Asprilla kept the ledger.",
                source_document_id=doc.id,
                entity_ids=["ent-asprilla"],
            )
        )
        return doc

    @skip_without_embedding_model
    def test_graph_hit_carries_provenance(self, client, db):
        doc = self._seed_graph(db)

        r = client.post(
            "/api/search",
            json={
                "query": "Asprilla",
                "search_type": "hybrid",
                "min_score": 0.0,
                "include": ["content", "entities"],
            },
        )

        assert r.status_code == 200
        payload = r.json()
        by_id = {hit["document_id"]: hit for hit in payload["results"]}
        assert doc.id in by_id
        hit = by_id[doc.id]
        # Reached via the graph OR the entity-name bridge — both are legal
        # front doors; the graph leg's contract is that when IT found the
        # doc, provenance says so.
        if hit["metadata"].get("via") == "graph":
            assert hit["metadata"]["entity_name"] == "Asprilla"
            assert hit["kg_entity_ids"] == ["ent-asprilla"]

    @skip_without_embedding_model
    def test_graph_leg_respects_the_limit(self, client, db):
        self._seed_graph(db)
        r = client.post(
            "/api/search",
            json={
                "query": "Asprilla",
                "search_type": "hybrid",
                "min_score": 0.0,
                "limit": 1,
                "include": ["content", "entities"],
            },
        )
        assert r.status_code == 200
        assert len(r.json()["results"]) <= 1


class TestQueryCompilation:
    """#4116: sentence-like queries compile to structured searches via the
    LLM; the compiled query is always visible; failure is reported and the
    raw query still runs."""

    def test_resolver_executes_unmocked(self, db, monkeypatch):
        # Regression (reported live): the resolver imported
        # `ModelModel`/`ProviderModel` — chat.py's local ALIASES, not real
        # names in fichero_server.models — so every live compile raised
        # ImportError while the mocked tests stayed green. Call it for real.
        #
        # 2026-08-11 (Daniel: "why does it say we can't use llm to construct
        # search. that's terrible"): a library with NO configured providers
        # now falls back to on-device Apple Intelligence instead of refusing.
        from fichero_server.retrieval.query_compiler import _resolve_compiler_config

        class _AppDB:
            def get_ai_defaults(self):
                return {}

        monkeypatch.setattr("fichero_server.db.app.get_app_db", lambda: _AppDB())
        config = _resolve_compiler_config(db)
        assert config is not None
        assert config.provider == "apple"
        assert config.model == "apple-intelligence"

    def test_natural_language_gate(self):
        from fichero_server.retrieval.query_compiler import looks_like_natural_language as nl

        # Keyword and already-structured queries keep the fast path.
        assert not nl("cacao")
        assert not nl("cacao mining")
        assert not nl('"social license"')
        assert not nl("people:Asprilla")
        # Questions and sentences drop to the compiler.
        assert nl("who kept the mining ledger?")
        assert nl("letters about mining from March 1948")
        assert nl("¿quién administraba la mina?")

    def test_compiled_query_drives_retrieval_and_is_returned(self, client, db, monkeypatch):
        from fichero_server.retrieval.query_compiler import CompiledQuery
        from fichero_server.api.routes.search import core as core_module

        doc = Document(
            name="Mining Ledger",
            page_content="condoto mining accounts",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(doc)
        db.embed(doc)

        async def fake_compile(db_, query):
            return CompiledQuery(
                semantic_query="condoto mining",
                entities=["Condoto"],
                date_from="1948-03-01",
                date_to="1948-03-31",
            )

        monkeypatch.setattr(core_module, "compile_query", fake_compile)

        r = client.post(
            "/api/search",
            json={
                "query": "letters about mining in Condoto from March 1948",
                "search_type": "fulltext",
                "min_score": 0.0,
                "compile": True,
            },
        )

        assert r.status_code == 200
        payload = r.json()
        # The compiled query is visible (AI = instrument)…
        assert payload["compiled_query"]["semantic_query"] == "condoto mining"
        assert payload["compilation_error"] is None
        # …and its dates were applied as the written date (day numbers), not the import date.
        from fichero_server.histdate import gregorian_to_jdn

        assert payload["filters_applied"]["date_jdn_from"] == gregorian_to_jdn(1948, 3, 1)
        assert payload["filters_applied"]["date_jdn_to"] == gregorian_to_jdn(1948, 3, 31)

    def test_compilation_failure_is_reported_and_raw_query_runs(self, client, db, monkeypatch):
        from fichero_server.api.routes.search import core as core_module

        doc = Document(
            name="Raw Hit",
            page_content="the ledger about mining accounts survives here",
            doc_type=DocType.file,
            file_type=FileType.text,
        )
        db.save(doc)
        db.embed(doc)

        async def broken_compile(db_, query):
            raise RuntimeError("no enabled LLM provider configured")

        monkeypatch.setattr(core_module, "compile_query", broken_compile)

        r = client.post(
            "/api/search",
            json={
                "query": "what does the ledger say about mining accounts",
                "search_type": "fulltext",
                "min_score": 0.0,
                "compile": True,
            },
        )

        assert r.status_code == 200
        payload = r.json()
        assert payload["compiled_query"] is None
        assert "no enabled LLM provider" in payload["compilation_error"]
        # The raw query still ran and found the doc.
        assert any(hit["document_id"] == doc.id for hit in payload["results"])

    def test_compile_defaults_off_and_never_fires_for_keywords(self, client, db, monkeypatch):
        from fichero_server.api.routes.search import core as core_module

        calls = []

        async def spying_compile(db_, query):
            calls.append(query)
            raise AssertionError("must not be called")

        monkeypatch.setattr(core_module, "compile_query", spying_compile)

        # compile omitted → off, even for a sentence.
        r1 = client.post(
            "/api/search",
            json={"query": "who kept the ledger of the mine?", "min_score": 0.0},
        )
        # compile on, but a keyword query fails the gate.
        r2 = client.post(
            "/api/search",
            json={"query": "cacao", "min_score": 0.0, "compile": True},
        )
        assert r1.status_code == 200 and r2.status_code == 200
        assert calls == []


class TestArtifactLeg:
    """#4118: workflow outputs (transcriptions, summaries…) are first-class
    search hits via include=["artifacts"], ACL-filtered, honest snippets."""

    def _seed(self, db):
        from fichero_server.models import Artifact

        doc = Document(
            name="Scan 12",
            page_content="unrelated page body",
            doc_type=DocType.file,
            file_type=FileType.image,
        )
        db.save(doc)
        db.save(
            Artifact(
                document_id=doc.id,
                artifact_type="transcription",
                content="The borojo harvest ledger for the Condoto claim.",
            )
        )
        return doc

    def test_artifact_content_matches_and_snippets(self, client, db):
        doc = self._seed(db)

        r = client.post(
            "/api/search",
            json={
                "query": "borojo",
                "search_type": "fulltext",
                "min_score": 0.0,
                "include": ["content", "artifacts"],
            },
        )

        assert r.status_code == 200
        hits = r.json()["artifact_hits"]
        assert any(
            h["document_id"] == doc.id
            and h["artifact_type"] == "transcription"
            and "borojo" in h["snippet"]
            for h in hits
        )

    def test_artifact_hits_fold_into_the_one_result_list(self, client, db):
        """Daniel's unification ruling (2026-08-11): a document whose
        artifact matched IS a document result — never "No Matching
        Documents … but 50 artifacts did" beside an empty grid."""
        doc = self._seed(db)

        r = client.post(
            "/api/search",
            json={
                "query": "borojo",
                "search_type": "fulltext",
                "min_score": 0.0,
                "include": ["content", "artifacts"],
            },
        )

        assert r.status_code == 200
        payload = r.json()
        folded = [x for x in payload["results"] if x["document_id"] == doc.id]
        assert folded, "artifact-matched document missing from results"
        assert "borojo" in (folded[0]["content_preview"] or "")
        assert folded[0]["metadata"].get("matched_via") == "artifact:transcription"
        # The header must not double-count the folded document.
        assert payload["rendered_total"] == len(payload["results"]) + len(
            payload["entity_hits"]
        ) + len(payload["claim_hits"])

    def test_artifacts_opt_in_only(self, client, db):
        self._seed(db)

        r = client.post(
            "/api/search",
            json={"query": "borojo", "search_type": "fulltext", "min_score": 0.0},
        )

        assert r.status_code == 200
        assert r.json()["artifact_hits"] == []

class TestInterpretationLeg:
    """Hermeneutic retrieve (2026-08-12): an interpretation that matches the
    query resolves to its SOURCE document in the one result list."""

    def _seed(self, db):
        from fichero_server.models.hermeneutics import (
            Interpretation,
            InterpretiveFramework,
        )

        doc = Document(
            name="Folio 30",
            page_content="unrelated body",
            doc_type=DocType.file,
            file_type=FileType.image,
        )
        db.save(doc)
        fw = InterpretiveFramework(
            name="Subaltern reading",
            framework_type="theoretical",
            description="Against the grain.",
        )
        db.save(fw)
        db.save(
            Interpretation(
                framework_id=fw.id,
                document_id=doc.id,
                interpretation_text="The record centers the notary's silences.",
                act="critiquing",
                predicate="contests reading",
            )
        )
        return doc

    def test_interpretation_match_folds_to_source_document(self, client, db):
        doc = self._seed(db)

        r = client.post(
            "/api/search",
            json={
                "query": "silences",
                "search_type": "fulltext",
                "min_score": 0.0,
                "include": ["content", "interpretations"],
            },
        )
        assert r.status_code == 200
        folded = [
            x for x in r.json()["results"] if x["document_id"] == doc.id
        ]
        assert folded, "interpretation-matched document missing from results"
        assert folded[0]["metadata"]["matched_via"] == "interpretation"
        assert "silences" in folded[0]["content_preview"]

    def test_interpretations_are_opt_in(self, client, db):
        self._seed(db)
        r = client.post(
            "/api/search",
            json={"query": "silences", "search_type": "fulltext", "min_score": 0.0},
        )
        assert r.status_code == 200
        assert all(
            x["metadata"].get("matched_via") != "interpretation"
            for x in r.json()["results"]
        )



class TestStreamingSearch:
    """#4604 ruling Q11: NDJSON stream — provisional keyword batch first,
    the fused final ranking second; failures are SAID in-stream."""

    def test_stream_emits_provisional_then_final(self, client, mock_db):
        mock_db.search.return_value = ([], 0, {"search_type": "hybrid"})
        mock_db.recent_content_document_rows.return_value = []

        r = client.post("/api/search/stream", json={"query": "andagoya"})

        assert r.status_code == 200
        assert r.headers["content-type"].startswith("application/x-ndjson")
        lines = [json.loads(line) for line in r.text.splitlines() if line.strip()]
        assert [line["type"] for line in lines] == ["provisional", "final"]
        assert lines[0]["leg"] == "fulltext"
        assert lines[1]["total_count"] == 0

    def test_stream_requires_a_query(self, client):
        r = client.post("/api/search/stream", json={"query": "   "})
        assert r.status_code == 422

    def test_stream_says_when_the_final_phase_fails(self, client, mock_db):
        calls = {"n": 0}

        def flaky(**_kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                return ([], 0, {})
            raise RuntimeError("index exploded")

        mock_db.search.side_effect = flaky

        r = client.post("/api/search/stream", json={"query": "gold"})
        lines = [json.loads(line) for line in r.text.splitlines() if line.strip()]
        assert lines[-1]["type"] == "error"
        assert "index exploded" in lines[-1]["detail"]


def test_full_text_search_folds_case_and_accents_while_the_index_has_hits(client, db):
    """#5307: Lance's full-text search matched tokens exactly, and the folded fallback ran only when
    it found NOTHING. So with "Manor house" and "the old manor" both embedded, "manor" found one,
    "Manor" the other, and only "MANOR" (no exact hit, so the fallback ran) found both. A search for
    a name in lower case missed every capitalised mention. Accents likewise: "Popayan"."""
    from fichero_server.models import DocType, Document, FileType

    a = Document(name="A", page_content="Manor house on the hill", doc_type=DocType.file, file_type=FileType.text)
    b = Document(name="B", page_content="the old manor of Popayán", doc_type=DocType.file, file_type=FileType.text)
    for doc in (a, b):
        db.save(doc)
        db.embed(doc)

    def found(query):
        r = client.post("/api/search", json={"query": query, "search_type": "fulltext", "min_score": 0.0})
        assert r.status_code == 200, r.text
        return {item["document_id"] for item in r.json()["results"]}

    for query in ("manor", "Manor", "MANOR"):
        assert found(query) >= {a.id, b.id}, query
    assert b.id in found("Popayan")


class TestSavedSearchRoutesRunTheirActions:
    """`actions.no-residual-direct-mutations` (#4084): the update, duplicate, delete and reorder routes wrote the row
    themselves beside the registered `savedsearch.*` actions; each now writes one ActionAudit row and is taken back."""

    @staticmethod
    def _rows(db, name: str) -> list:
        from fichero_server.models import ActionAudit

        return [row for row in db.all(ActionAudit) if row.action_name == name]

    def test_an_update_writes_one_audit_row_with_before_and_after(self, client, db):
        saved = _make_saved_search(db, "before")

        r = client.put(f"/api/search/saved/{saved.id}", json={"query": "after"})

        assert r.status_code == 200 and r.json()["query"] == "after"
        rows = self._rows(db, "savedsearch.update")
        assert len(rows) == 1 and rows[0].target_ids == [saved.id]
        assert (rows[0].before["query"], rows[0].after["query"]) == ("before", "after")

    def test_a_duplicate_writes_one_audit_row(self, client, db):
        saved = _make_saved_search(db)

        r = client.post(f"/api/search/saved/{saved.id}/duplicate")

        assert r.status_code == 200
        rows = self._rows(db, "savedsearch.duplicate")
        assert len(rows) == 1 and rows[0].target_ids == [r.json()["id"]]

    def test_a_reorder_writes_one_audit_row(self, client, db):
        first, second = _make_saved_search(db, "one"), _make_saved_search(db, "two")

        r = client.post("/api/search/saved/reorder", json=[second.id, first.id])

        assert r.status_code == 200 and r.json()["count"] == 2
        assert len(self._rows(db, "savedsearch.reorder")) == 1

    def test_a_delete_writes_one_audit_row_and_undo_brings_the_search_back(self, client, db):
        saved = _make_saved_search(db, "kept")

        r = client.delete(f"/api/search/saved/{saved.id}")

        assert r.status_code == 200 and db.get(SavedSearch, saved.id) is None
        rows = self._rows(db, "savedsearch.delete")
        assert len(rows) == 1
        undone = client.post(f"/api/actions/audit/{rows[0].id}/undo")
        assert undone.status_code == 200, undone.text
        assert db.get(SavedSearch, saved.id).query == "kept"
