# ruff: noqa: F811  (a fixture imported from another test module and taken by name: the pattern test_share_scope_5967 uses)
"""The holds of review 3 (#6320), each through the real HTTP stack with multi-user on, on a scratch library. Four callers:
alice (project editor, a deny on folder B), bob (project viewer, a deny on B), carla (editor of folder A, a decoy `?x_id=A` in the
query) and dana (viewer of A, the same decoy). Each test fails on the code before its fix.

Spec ids these tests are cited by (rights-and-access.md): `source.rights.every-id-in-a-request-is-checked`,
`source.rights.claims-with-only-denied-evidence-are-hidden`, `source.rights.a-viewer-cannot-spend-keys-or-network`,
`source.rights.shared-folder-editor-writes-notes-on-that-folder`, `sharing.owner-only-asserted-in-the-action`."""

import re

import pytest

from fichero_server.db.manager import db_manager
from fichero_server.models import Conversation, DocType, Document
from fichero_server.security import authz
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401
from tests.unit.transport.test_person_bound_invite_5910 import _as
from tests.unit.transport.test_share_scope_5967 import _person, project  # noqa: F401


@pytest.fixture(autouse=True)
def _no_embedding_on_save(monkeypatch):
    """These tests check who may read and write; none reads a vector. A saved claim or entity is not embedded, so no
    test loads the embedding model (on a Mac without it the loader makes a download folder in the embedding cache)."""
    from fichero_server.db.embeddings import DatabaseEmbeddingMixin

    monkeypatch.setattr(DatabaseEmbeddingMixin, "_schedule_embedding_task", lambda *a, **k: None)


@pytest.fixture
def four(project):
    lib = authz.normalize_library_path(project.library)
    for name in ("alice", "bob"):
        project.harness.app_db.set_library_acl_override(user_id=project.users[name].id, library_path=lib, target_id=project.ids["B"], effect="deny")
    for name, role in (("carla", "editor"), ("dana", "viewer")):
        _person(project.harness, name)
        authz.grant_folder(actor=project.users["owner"], library=lib, user=name, folder_id=project.ids["A"], role=role)
    decoy = f"?x_id={project.ids['A']}"
    return [(n, _as(project.harness, n), decoy if n in ("carla", "dana") else "") for n in ("alice", "bob", "carla", "dana")]


def _all_refused(four, method, path, body, who=("alice", "bob", "carla", "dana")):
    for name, client, decoy in four:
        if name in who:
            got = client.request(method, path + decoy, json=body)
            assert got.status_code == 403, (name, method, path, got.status_code, got.text[:200])
    return True


def test_h1_execute_with_a_typed_selection_is_checked_like_its_inputs(project, four):
    b1, folder = project.ids["b1"], project.ids["B"]
    assert _all_refused(four, "POST", "/api/workflow-execution/execute", {"workflow_id": "x", "selection": {"kind": "documents", "ids": [b1]}})
    assert _all_refused(four, "POST", "/api/workflow-execution/execute", {"workflow_id": "x", "selection": {"kind": "folder", "ids": [folder]}})


def _spy_chat(monkeypatch, project):
    """The real route and retriever; the model and the search are fakes. Returns what the retriever was asked."""
    from types import SimpleNamespace

    from fichero_server.api.routes.system import chat
    from fichero_server.retrieval import graph_rag

    seen = []

    def retrieve(self, **kw):
        seen.append(kw)
        return graph_rag.RetrievalPayload()

    async def ask(*a, **k):
        return SimpleNamespace(content="ok", tool_calls=[])

    monkeypatch.setattr(graph_rag.GraphAwareRetriever, "retrieve", retrieve)
    monkeypatch.setattr(chat, "_get_langchain_llm", lambda *a, **k: object())
    from fichero_server.llm import LLMConfig

    monkeypatch.setattr(chat, "_chat_config", lambda *a, **k: LLMConfig(provider="apple", model="apple-intelligence"))
    monkeypatch.setattr(chat, "_ask", ask)
    monkeypatch.setattr(chat, "_chat_tools_enabled", lambda: False)
    return seen


def test_h2_chat_scope_document_id_and_a_conversations_own_scope_are_checked(project, four, monkeypatch):
    _spy_chat(monkeypatch, project)
    b = project.ids["B"]
    assert _all_refused(four, "POST", "/api/chat", {"message": "hi", "scope_document_id": b})
    db = db_manager.get_database(project.harness.library)
    conv = Conversation(title="b", messages=[], scope_document_id=b, document_ids=[])
    db.save(conv)
    assert _all_refused(four, "POST", "/api/chat", {"message": "hi", "conversation_id": conv.id})


def test_h2_an_unscoped_chat_retrieves_only_what_the_caller_may_read(project, four, monkeypatch):
    seen = _spy_chat(monkeypatch, project)
    by = {name: (client, decoy) for name, client, decoy in four}
    assert by["carla"][0].post("/api/chat", json={"message": "hi"}).status_code == 403  # an unscoped chat reads the whole library: not a folder person's (#6325 H5)
    for name in ("alice",):
        client, decoy = by[name]
        seen.clear()
        got = client.post("/api/chat" + decoy, json={"message": "hi"})
        assert got.status_code == 200, (name, got.text[:200])
        may_read = seen[0].get("may_read")
        assert may_read is not None and may_read(project.ids["b1"]) is False, name
        assert may_read(project.ids["a1"]) is True, name
    seen.clear()  # a person whose reads cannot differ page by page pays nothing
    owner = _as(project.harness, "owner")
    assert owner.post("/api/chat", json={"message": "hi"}).status_code == 200 and seen[0].get("may_read") is None


def test_h2_the_retriever_leaves_out_a_denied_page_found_by_search_scope_or_a_hop_of_the_graph(project):
    from types import SimpleNamespace

    from fichero_server.models import KnowledgeClaim
    from fichero_server.retrieval.graph_rag import GraphAwareRetriever

    db = db_manager.get_database(project.harness.library)
    for key in ("a1", "b1"):
        doc = db.get(Document, project.ids[key])
        doc.page_content = f"SECRET{key}"
        db.save(doc)
    claim = KnowledgeClaim(text="SECRET claim", source_document_id=project.ids["b1"], subject_canonical="Ann", predicate_verb="owned", object_phrase="x",
                           source_excerpt="SECRET claim")
    db.save(claim)
    hits = [SimpleNamespace(document_id=project.ids["b1"], score=0.9, transcript_excerpts=[]), SimpleNamespace(document_id=project.ids["a1"], score=0.8, transcript_excerpts=[])]
    db.search = lambda **kw: (hits, len(hits), None)
    allowed = {project.ids["a1"]}
    payload = GraphAwareRetriever(db).retrieve(query="q", max_sources=5, may_read=lambda d: d in allowed)
    text = " ".join(str(d) for d in payload.context_docs) + str(payload.sources)
    assert "SECRETa1" in text and "SECRETb1" not in text and "SECRET claim" not in text
    scoped = GraphAwareRetriever(db).retrieve(query="q", max_sources=5, document_ids=[project.ids["b1"], project.ids["a1"]], may_read=lambda d: d in allowed)
    assert "SECRETb1" not in str(scoped.context_docs)


def test_h2_the_agents_search_tool_returns_only_pages_the_caller_may_read(project, monkeypatch):
    from types import SimpleNamespace

    from fichero_server.actions.chat_tools import dispatch_tool_call
    from fichero_server.api.routes.search import core

    db = db_manager.get_database(project.harness.library)
    rows = [SimpleNamespace(document_id=project.ids["b1"]), SimpleNamespace(document_id=project.ids["a1"])]
    monkeypatch.setattr(core, "_run_content_search_sync", lambda db_, req, q: (rows, 2, None))
    monkeypatch.setattr(core, "asdict", lambda r: {"document_id": r.document_id})
    result = dispatch_tool_call(db, "search.query", {"query": "x"}, library_path=project.library, is_bootstrap=True, may_read=lambda d: d != project.ids["b1"])
    assert [r["document_id"] for r in result.result["results"]] == [project.ids["a1"]]


def test_h2_the_chat_tool_loop_is_given_the_callers_reader(project, four, monkeypatch):
    from types import SimpleNamespace

    from fichero_server.api.routes.system import chat

    seen = _spy_chat(monkeypatch, project)
    got = {}

    async def loop(llm, messages, **kw):
        got.update(kw)
        return "ok", []

    monkeypatch.setattr(chat, "_chat_tools_enabled", lambda: True)
    monkeypatch.setattr(chat, "_run_chat_tools_loop", loop)
    alice = [c for n, c, _ in four if n == "alice"][0]
    assert alice.post("/api/chat", json={"message": "hi"}).status_code == 200
    assert got["may_read"] is not None and got["may_read"](project.ids["b1"]) is False
    assert SimpleNamespace and seen


def _schedule(inputs):
    return {"name": "n", "workflow_id": "w", "config": {"schedule_type": "interval", "interval_seconds": 86400}, "inputs": inputs}


def test_h3_a_viewer_cannot_make_a_schedule_and_nobody_schedules_a_run_on_a_denied_page(project, four):
    assert _all_refused(four, "POST", "/api/schedules", _schedule({}), who=("bob", "dana"))
    assert _all_refused(four, "POST", "/api/schedules", _schedule({"doc_id": project.ids["b1"]}), who=("alice", "carla"))


def test_h3_a_viewer_cannot_trigger_pause_or_delete_a_schedule(project, four):
    for method, tail in (("POST", "/s1/trigger"), ("POST", "/s1/pause"), ("POST", "/s1/resume"), ("DELETE", "/s1"), ("PUT", "/s1")):
        assert _all_refused(four, method, "/api/schedules" + tail, {} if method != "DELETE" else None, who=("bob", "dana")), tail


def test_h3_a_trigger_watches_a_folder_on_the_owners_mac_so_only_the_owner_makes_one(project, four, tmp_path):
    body = {"name": "t", "workflow_id": "w", "config": {"watch_path": str(tmp_path)}, "inputs_template": {}}
    assert _all_refused(four, "POST", "/api/triggers", body)
    assert _all_refused(four, "POST", "/api/triggers", {**body, "inputs_template": {"doc_id": project.ids["b1"]}})


def test_h4_migrations_are_the_owners(project, four):
    assert _all_refused(four, "POST", "/api/migrations/rollback", {"run_id": "r1"})
    assert _all_refused(four, "POST", "/api/migrations/run", {"command": "repair_orphaned_claim_links", "dry_run": True})
    assert _all_refused(four, "POST", "/api/migrations/validate", {"command": "repair_orphaned_claim_links"})


def test_g1_samples_names_only_pages_the_caller_reads(project, four):
    assert _all_refused(four, "PUT", "/api/recipes/samples", {"ids": [project.ids["b1"]]}, who=("alice", "carla"))


def test_g1_document_fetch_saves_a_top_level_document_so_a_folder_scoped_person_cannot(project, four):
    assert _all_refused(four, "POST", "/api/research/tools/document-fetch", {"url": "https://example.org/a.pdf", "project_id": "p"}, who=("bob", "carla", "dana"))


def test_g1_an_action_is_made_and_imported_only_by_someone_who_can_write(project, four):
    assert _all_refused(four, "POST", "/api/actions/import", {"json_data": "{}", "new_id": True}, who=("bob", "dana"))
    assert _all_refused(four, "POST", "/api/actions", {"name": "a"}, who=("bob", "dana"))


def test_g1_bibtex_export_names_only_pages_the_caller_reads(project, four):
    assert _all_refused(four, "POST", "/api/bibliography/export.bib", {"document_ids": [project.ids["b1"]]}, who=("alice", "bob", "carla", "dana"))


def test_g1_compare_tool_and_compare_workflow_inputs_are_checked(project, four):
    b1 = project.ids["b1"]
    assert _all_refused(four, "POST", "/api/model-comparison/compare-tool", {"tool_name": "describe", "inputs": {"selected_doc_ids": [b1]}, "models": []},
                        who=("alice", "carla"))
    assert _all_refused(four, "POST", "/api/model-comparison/compare-workflow",
                        {"doc_id": project.ids["a1"], "workflow_id": "x", "models": [], "inputs": {"selected_doc_ids": [b1]}}, who=("alice", "carla"))


def test_g1_the_integrations_move_files_on_the_owners_mac_so_they_are_the_owners(project, four):
    assert _all_refused(four, "POST", "/api/integrations/notes/import", {"external_id": "1"})
    assert _all_refused(four, "POST", "/api/integrations/notes/export", {"file_path": "/tmp/x"})


def test_m1_a_top_level_save_by_an_editor_with_a_deny_is_not_refused_for_the_deny(project, four):
    """`[None]` walked the whole project though the save only needs the project's top level."""
    alice = [c for n, c, _ in four if n == "alice"][0]
    got = alice.post("/api/research/tools/browser-save", json={"url": "ftp://x/a.pdf", "project_id": "p"})
    assert got.status_code != 403, got.text[:200]


def test_p2_a_signed_in_owner_or_plain_editor_pays_no_walk_but_a_denied_editor_still_walks(project, monkeypatch):
    calls = []
    real = authz._allowed
    monkeypatch.setattr(authz, "_allowed", lambda *a, **k: calls.append(a[2]) or real(*a, **k))
    pages = 7
    for name in ("owner", "alice", "bob"):  # no deny yet: one answer for the named id, no lookup per page
        calls.clear()
        assert _as(project.harness, name).post("/api/documents/dataset/query", json={}).status_code == 200, name
        assert len(calls) < pages, (name, len(calls))
    lib = authz.normalize_library_path(project.library)
    project.harness.app_db.set_library_acl_override(user_id=project.users["alice"].id, library_path=lib, target_id=project.ids["B"], effect="deny")
    calls.clear()
    assert _as(project.harness, "alice").post("/api/documents/dataset/query", json={}).status_code == 403
    assert len(calls) > 2  # the walk went past the named id, and found the denied folder


def test_g3_running_a_chain_on_a_denied_page_is_refused(project, four):
    """A chain's steps are runs: `inputs` names the pages they read and write, like /execute."""
    assert _all_refused(four, "POST", "/api/chains/c1/execute-steps", {"inputs": {"selected_doc_ids": [project.ids["b1"]]}})


def test_n1_a_snapshot_is_restored_pinned_and_deleted_only_by_the_owner(project, four):
    """Anyone signed in could restore one over the owner's whole project. The check comes before the snapshot is looked up."""
    assert _all_refused(four, "POST", "/api/storage/snapshots/s1/restore", None)
    assert _all_refused(four, "DELETE", "/api/storage/snapshots/s1", None)
    assert _all_refused(four, "PATCH", "/api/storage/snapshots/s1/pin", None)
    assert _all_refused(four, "POST", f"/api/storage/snapshots?library_path={project.library}", None)


def test_n2_a_library_is_taken_off_the_list_only_by_the_owner(project, four):
    from urllib.parse import quote

    assert _all_refused(four, "DELETE", "/api/registry/" + quote(project.library, safe=""), None)


def test_n8_tasks_and_policies_are_the_owners(project, four):
    for path in ("/api/tasks/reindex", "/api/tasks/reanchor", "/api/tasks/vector-repair", "/api/tasks/metrics", "/api/tasks/kg-metrics"):
        assert _all_refused(four, "POST", path, {}), path
    assert _all_refused(four, "POST", "/api/policies/orchestration", {"name": "n", "entity_type": "claim", "action": "allow"})


def _chain(project, static_inputs):
    return {"name": "c", "steps": [{"id": "s1", "workflow_id": "w", "static_inputs": static_inputs}]}


def test_n3_a_chain_is_made_changed_and_deleted_only_by_someone_who_can_write_there(project, four):
    assert _all_refused(four, "POST", "/api/chains", _chain(project, {}), who=("bob", "carla", "dana"))
    assert _all_refused(four, "POST", "/api/chains", _chain(project, {"selected_doc_ids": [project.ids["b1"]]}), who=("alice",))
    assert _all_refused(four, "PUT", "/api/chains/c1", {"steps": _chain(project, {"doc_id": project.ids["b1"]})["steps"]}, who=("alice",))
    assert _all_refused(four, "DELETE", "/api/chains/c1", None, who=("bob", "carla", "dana"))


def test_n3_a_chain_whose_step_names_a_denied_page_is_not_run_and_a_viewer_does_not_run_one(project, four):
    owner = _as(project.harness, "owner")
    made = owner.post("/api/chains", json=_chain(project, {"selected_doc_ids": [project.ids["b1"]]}))
    assert made.status_code == 200, made.text
    cid = made.json()["id"]
    assert _all_refused(four, "POST", f"/api/chains/{cid}/execute-steps", {"inputs": {}})  # the step's static_inputs, not the request, name b1
    assert _all_refused(four, "POST", f"/api/chains/{cid}/execute", {"inputs": {}})
    assert _all_refused(four, "POST", f"/api/chains/{cid}/execute", {"inputs": {"selected_doc_ids": [project.ids["b1"]]}}, who=("bob", "dana"))


def _seed_secret_records(project):
    from fichero_server.models import AgentNote, AgentNoteActor, AgentNoteSourceAnchor, KnowledgeClaim

    db = db_manager.get_database(project.harness.library)
    claim = KnowledgeClaim(text="SECRET claim", source_document_id=project.ids["b1"], subject_canonical="Ann", predicate_verb="owned", object_phrase="x")
    ok_claim = KnowledgeClaim(text="PLAIN claim", source_document_id=project.ids["a1"], subject_canonical="Ann", predicate_verb="owned", object_phrase="y")
    note = AgentNote(body="SECRET note", source_anchor=AgentNoteSourceAnchor(document_id=project.ids["b1"]), actor=AgentNoteActor(actor_id="agent"))
    conv = Conversation(title="SECRET chat", messages=[], scope_document_id=project.ids["b1"], document_ids=[])
    for row in (claim, ok_claim, note, conv):
        db.save(row)
    return claim, ok_claim, note, conv


def test_n4_plain_reads_of_claims_agent_memory_and_conversations_leave_out_what_rests_on_a_denied_page(project, four):
    claim, ok_claim, note, conv = _seed_secret_records(project)
    for name, client, decoy in four:
        for path in ("/api/claims", "/api/agent-memory", "/api/chat/conversations"):
            got = client.get(path + decoy)
            assert got.status_code in (200, 403), (name, path, got.status_code)
            assert "SECRET" not in got.text, (name, path, got.text[:200])
        for path in (f"/api/claims/{claim.id}", f"/api/agent-memory/{note.id}", f"/api/chat/conversations/{conv.id}"):
            assert client.get(path + decoy).status_code == 403, (name, path)
    alice = {n: c for n, c, _ in four}["alice"]
    assert ok_claim.id in alice.get("/api/claims").text  # what she may read is still there


def test_n5_the_action_route_reads_through_the_callers_reader_and_search_counts_what_it_returns(project, four, monkeypatch):
    from types import SimpleNamespace

    from fichero_server.actions.chat_tools import dispatch_tool_call
    from fichero_server.api.routes.search import core
    from fichero_server.models.knowledge import EntityType, KnowledgeEntity

    claim, ok_claim, _note, _conv = _seed_secret_records(project)
    db = db_manager.get_database(project.harness.library)
    db.save(KnowledgeEntity(canonical_name="SECRET entity", entity_type=EntityType.person, source_document_ids=[project.ids["b1"]]))
    alice = {n: c for n, c, _ in four}["alice"]

    def invoke(name, params):
        return alice.post("/api/actions/invoke", json={"name": name, "params": params})

    listed = invoke("claim.list", {})
    assert listed.status_code == 200 and "SECRET" not in listed.text and ok_claim.id in listed.text
    assert invoke("claim.get", {"claim_id": claim.id}).status_code == 403
    entities = invoke("entity.list", {})
    assert entities.status_code == 200 and "SECRET" not in entities.text
    rows = [SimpleNamespace(document_id=project.ids["b1"]), SimpleNamespace(document_id=project.ids["a1"])]
    monkeypatch.setattr(core, "_run_content_search_sync", lambda db_, req, q: (rows, 2, None))
    monkeypatch.setattr(core, "asdict", lambda r: {"document_id": r.document_id})
    got = dispatch_tool_call(db, "search.query", {"query": "x"}, library_path=project.library, is_bootstrap=True, may_read=lambda d: d != project.ids["b1"])
    assert got.result["total_results"] is None and got.result["has_more"] is False  # no exact total for a caller who reads only some pages
    owner = dispatch_tool_call(db, "search.query", {"query": "x"}, library_path=project.library, is_bootstrap=True)
    assert owner.result["total_results"] == 2


def test_n6_a_run_is_resumed_only_by_someone_who_can_write_the_pages_it_works_on(project, four, monkeypatch):
    from types import SimpleNamespace

    from fichero_server.api.routes.workflow_execution import core
    from fichero_server.workflows import checkpointer

    ck = SimpleNamespace(checkpoint={"id": "c1", "channel_values": {"workflow_id": "w", "selected_doc_ids": [project.ids["b1"]]}}, metadata={})

    class Saver:
        async def aget_tuple(self, config):
            return ck

    monkeypatch.setattr(checkpointer.AsyncDuckDBCheckpointer, "from_db_path", classmethod(lambda cls, path: Saver()))
    monkeypatch.setattr(core.WorkflowStore, "get", lambda self, wid: SimpleNamespace(name="w", id="w", nodes=[], edges=[]))
    assert _all_refused(four, "POST", "/api/workflow-execution/threads/thread-x/resume", {})
    # a continuation naming a denied page of its own is refused too
    ck.checkpoint["channel_values"].pop("selected_doc_ids")
    assert _all_refused(four, "POST", "/api/workflow-execution/threads/thread-x/resume", {"inputs": {"doc_id": project.ids["b1"]}})


def test_n7_a_person_shared_one_folder_opens_the_table_on_it_and_nowhere_else(project, four):
    by = {name: client for name, client, _ in four}
    for name in ("carla", "dana"):
        got = by[name].post("/api/documents/dataset/query", json={"parent_id": project.ids["A"]})
        assert got.status_code == 200, (name, got.status_code, got.text[:200])
        for refused in ({"parent_id": project.ids["B"]}, {}, {"parent_id": None}):
            assert by[name].post("/api/documents/dataset/query", json=refused).status_code == 403, (name, refused)


def test_n5_the_entity_and_kg_routes_hide_what_rests_on_a_denied_page_and_aggregates_are_refused(project, four):
    from fichero_server.models.knowledge import EntityType, KnowledgeEntity

    db = db_manager.get_database(project.harness.library)
    secret = KnowledgeEntity(canonical_name="SECRET entity", entity_type=EntityType.person, source_document_ids=[project.ids["b1"]])
    plain = KnowledgeEntity(canonical_name="PLAIN entity", entity_type=EntityType.person, source_document_ids=[project.ids["a1"]])
    db.save(secret), db.save(plain)
    _seed_secret_records(project)
    by = {name: (client, decoy) for name, client, decoy in four}
    for name in ("alice", "bob", "carla", "dana"):
        client, decoy = by[name]
        for path in ("/api/entities", f"/api/entities/{secret.id}", f"/api/kg/graph/neighborhood/{secret.id}", "/api/kg/search?q=entity"):
            sep = "&" if "?" in path else "?"
            got = client.get(path + (decoy.replace("?", sep, 1) if decoy else ""))
            assert got.status_code in (200, 403), (name, path, got.status_code)
            assert "SECRET" not in got.text, (name, path, got.text[:200])
        for path in ("/api/entities/top", "/api/entities/claim-counts", "/api/kg/graph/centrality", "/api/kg/graph/pagerank", f"/api/entities/{plain.id}/co-occurrence"):
            got = client.get(path + decoy)
            assert got.status_code == 403, (name, path, got.status_code)
    alice, _ = by["alice"]
    assert "PLAIN entity" in alice.get("/api/kg/search?q=entity").text and "PLAIN entity" in alice.get("/api/entities").text  # what she may read is still there


#: One route of each family: a caller whose reads differ page by page (alice, bob: a deny on B) is refused a route that sums,
#: walks or rewrites the whole library's knowledge rows, because it cannot be filtered after the fact.
_WHOLE_LIBRARY_FAMILIES = [
    ("GET", "/api/kg/predictions", None), ("GET", "/api/kg/pykeen/stored", None), ("GET", "/api/kg/review/summary", None),
    ("GET", "/api/kg/inclusion", None), ("GET", "/api/kg/entities/x/readable", None),
    ("GET", "/api/kg/curation-rules/claim-rules", None), ("GET", "/api/kg/entity-curation/audit", None),
    ("GET", "/api/kg/export/rdf", None), ("GET", "/api/kg/triangulation", None), ("GET", "/api/claims/x/links", None),
    ("GET", "/api/entities/x/inspector", None), ("GET", "/api/claims/queues/unreviewed", None),
    ("POST", "/api/claims", {"text": "t"}), ("PATCH", "/api/entities/x", {"canonical_name": "n"}),
    ("POST", "/api/kg/claims/merge", {}), ("POST", "/api/kg/rebuild", {}), ("POST", "/api/kg/review/pairs", {}),
]


def test_n5_every_whole_library_knowledge_family_is_refused_to_a_caller_with_a_deny(project, four):
    for method, path, body in _WHOLE_LIBRARY_FAMILIES:
        for name, client, decoy in four:
            if name in ("alice", "bob"):
                got = client.request(method, path, json=body)
                assert got.status_code == 403, (name, method, path, got.status_code, got.text[:120])


def test_a_new_knowledge_route_must_filter_its_rows_or_refuse_a_caller_with_a_deny():
    """The sweep's list: every route under the entity, claim and KG prefixes depends on `whole_library_reader_only`, or is one of
    the few that filter their own rows (named here). A new route of this kind fails until it does one or the other."""
    import os

    os.environ.setdefault("FICHERO_FEATURE_TIER", "dev")
    from fichero_server.api import main
    from tests.route_inventory import served_routes

    filters = {("GET", "/api/entities"), ("GET", "/api/entities/{entity_id}"), ("GET", "/api/claims"), ("GET", "/api/claims/{claim_id}"),
               ("GET", "/api/kg/search"), ("GET", "/api/kg/graph/neighborhood/{entity_id}"), ("GET", "/api/claim-links/{link_id}"),
               ("GET", "/api/kg/comments")}  # the comments list leaves out a node the caller may not read (`_anchor_visible`)

    def deps(d):
        for x in d.dependencies:
            yield getattr(x.call, "__name__", "")
            yield from deps(x)

    bare = []
    for route in served_routes(main.app):
        if not route.path.startswith(("/api/kg", "/api/claims", "/api/claim-links", "/api/entities")):
            continue
        for method in route.methods - {"HEAD"}:
            if (method, route.path) not in filters and "whole_library_reader_only" not in set(deps(route.dependant)):
                bare.append((method, route.path))
    assert not bare, f"these routes neither filter their rows nor refuse a caller with a deny (`whole_library_reader_only`): {sorted(bare)}"


def test_o1_one_restricted_page_does_not_turn_off_the_knowledge_views_for_someone_named_on_it(project):
    from fichero_server.models.rights import RightsRecord

    alice, bob = _as(project.harness, "alice"), _as(project.harness, "bob")
    views = ("/api/entities/top", "/api/entities/claim-counts", "/api/kg/graph/centrality", "/api/claims/queues/unreviewed")
    for client in (alice, bob):
        assert all(client.get(v).status_code == 200 for v in views)  # nothing restricted yet
    db = db_manager.get_database(project.harness.library)
    db.save(RightsRecord(target_kind="document", target_id=project.ids["b1"], restricted=True, readers=[project.users["alice"].id]))
    assert [alice.get(v).status_code for v in views] == [200] * 4  # a named reader keeps them
    assert [bob.get(v).status_code for v in views] == [403] * 4  # someone not named cannot be shown a count that includes it
    # The signed-in owner, not named, keeps every view (review 6 item 6): losing the page itself is the 2026-09-20 ruling, losing the views is not.
    owner = _as(project.harness, "owner")
    assert [owner.get(v).status_code for v in views] == [200] * 4
    table = owner.post("/api/documents/dataset/query", json={"limit": 10})
    assert table.status_code == 200, (table.status_code, table.text[:200])


def test_review_precision_counts_the_whole_library_so_a_page_gated_reader_is_refused(project, four):
    """#5545: `/api/kg/review-precision` tallies every name and statement, so a caller with a deny on a folder gets 403."""
    assert _all_refused(four, "GET", "/api/kg/review-precision", None, who=("alice", "bob"))
    owner = _as(project.harness, "owner")
    assert owner.get("/api/kg/review-precision").status_code == 200


def test_h5_a_query_name_no_route_declares_is_not_a_target(project, four):
    """#6325 H5: `?x_id=<A>` opened the library level to a person shared folder A. It names no id the route reads, so it changes nothing."""
    for method, path in (("POST", "/api/workflows"), ("POST", "/api/projects"), ("POST", "/api/search/reindex"), ("POST", "/api/storage/regenerate-missing"),
                         ("GET", "/api/actions"), ("GET", "/api/claims")):
        for name, client, decoy in four:
            if name in ("carla", "dana"):
                plain = client.request(method, path, json={} if method == "POST" else None)
                with_decoy = client.request(method, path + decoy, json={} if method == "POST" else None)
                assert with_decoy.status_code == plain.status_code, (name, method, path, plain.status_code, with_decoy.status_code)
    # a name the route DOES declare still counts: carla reads her own folder by `parent_id`
    own = next(c for n, c, _ in four if n == "carla").get(f"/api/documents?parent_id={project.ids['A']}")
    assert own.status_code == 200, own.text[:200]


def test_h7_the_write_check_reads_ids_and_items(project, four):
    """#6325 H7: `document.copy_into_project` carries its pages in `ids`, `document.transfer` in `items`; neither was a target."""
    assert authz.target_ids_from_params({"ids": ["a"], "items": ["b", {"document_id": "c"}], "name": "d"}) == ["a", "b", "c"]
    b1 = project.ids["b1"]
    assert _all_refused(four, "POST", "/api/actions/invoke", {"name": "document.copy_into_project", "params": {"ids": [b1], "project_id": project.ids["A"]}})
    assert _all_refused(four, "POST", "/api/actions/invoke", {"name": "document.transfer", "params": {"items": [b1], "source": project.library}})


def test_h9_the_machines_own_routes_are_the_owners(project, four):
    """#6325 H9: the MLX runtime, local models, paired machines, the registry of libraries and the chain preset change the owner's Mac.
    Every such write depends on the owner check (looked at, not fired: the runtime delete really deletes; the route sweep fires them in scratch);
    the harmless ones are also fired."""
    from fastapi.routing import APIRoute
    from fichero_server.api.routes.auth.accounts import _require_owner_for_writes
    from tests.route_inventory import served_routes

    machine = re.compile(r"^/api/(local-inference|local-models|machines|registry|chains/presets)\b")
    writes = [r for r in served_routes(project.harness.app) if isinstance(r, APIRoute) and machine.match(r.path) and set(r.methods) - {"GET", "HEAD", "OPTIONS"}]
    assert len(writes) >= 15
    open_routes = [f"{sorted(r.methods)} {r.path}" for r in writes if _require_owner_for_writes not in {d.call for d in _all_dependencies(r.dependant)}]
    assert not open_routes, open_routes
    erin = _person(project.harness, "erin")
    project.harness.app_db.set_library_role(user_id=erin.id, library_path=authz.normalize_library_path(project.library), role=authz.ROLE_EDITOR)
    for who, client in [(n, c) for n, c, _ in four] + [("erin", _as(project.harness, "erin"))]:
        for method, path in (("DELETE", "/api/machines/x"), ("POST", "/api/registry/add"), ("POST", "/api/registry/update-access"), ("POST", "/api/chains/presets/paleography")):
            got = client.request(method, path, json={})
            assert got.status_code == 403, (who, method, path, got.status_code, got.text[:120])
    assert _as(project.harness, "erin").get("/api/local-models").status_code == 200  # a read stays anyone's


def _all_dependencies(dependant):
    for dep in dependant.dependencies:
        yield dep
        yield from _all_dependencies(dep)


def test_h2_read_routes_outside_the_walked_families_leave_out_a_denied_page(project, four):
    """#6325 H2: search explain, the global KG view, cross-language entity search (refused to a caller whose reads differ page by page);
    the roots list, the sample pages and the KG note hits leave out what rests on a denied page."""
    from fichero_server.models.knowledge import Note

    db = db_manager.get_database(project.harness.library)
    leaf = Document(name="leaf", doc_type=DocType.page, parent_id=project.ids["b1"])
    db.save(leaf)
    db.save(Note(page_id=leaf.id, body="zzsecretnote"))
    for name, client, decoy in four:
        for path in ("/api/search/explain/SECRET", "/view/kg/global"):
            assert client.get(path + decoy).status_code == 403, (name, path)
        assert client.post("/api/search/explain" + decoy, json={"query": "SECRET"}).status_code == 403, name
        assert client.post("/api/multilingual/entities/search" + decoy, json={"query": "SECRET", "target_languages": ["en"]}).status_code == 403, name
        if name in ("alice", "bob"):
            assert "Folder B" not in client.get("/api/documents/collections").text, name
            assert "zzsecretnote" not in client.get("/api/kg/search?q=zzsec").text, name
            assert project.ids["b1"] not in client.get("/api/recipes/samples").text, name
    assert "Folder B" in _as(project.harness, "owner").get("/api/documents/collections").text
    assert "zzsecretnote" in _as(project.harness, "owner").get("/api/kg/search?q=zzsec").text


def test_h3_h4_a_conversation_without_a_scope_is_its_authors_and_every_route_and_action_agrees(project, four):
    """#6325 H3/H4: a caller whose reads differ page by page sees the unscoped conversations they started, none other (a deny cannot be
    told from message text). Read, list, change, copy and delete go through the one rule; the owner and a plain editor see all."""
    db = db_manager.get_database(project.harness.library)
    theirs = Conversation(title="SECRETUNSCOPED", messages=[{"role": "user", "content": "SECRETMSG"}], metadata={"author": "owner"})
    onb = Conversation(title="SECRETONB", messages=[{"role": "assistant", "content": "SECRETANSWER"}], scope_document_id=project.ids["b1"], metadata={"author": "owner"})
    db.save(theirs)
    db.save(onb)
    for name, client, decoy in four:
        if name not in ("alice", "bob"):
            continue
        listed = client.get("/api/chat/conversations").text
        assert "SECRETUNSCOPED" not in listed and "SECRETONB" not in listed, name
        for cid in (theirs.id, onb.id):
            assert client.get(f"/api/chat/conversations/{cid}").status_code == 403, (name, cid)
            if name == "alice":  # bob is a viewer: refused for another reason
                assert client.put(f"/api/chat/conversations/{cid}", json={"title": "x"}).status_code == 403
                assert client.post(f"/api/chat/conversations/{cid}/duplicate").status_code == 403
                assert client.delete(f"/api/chat/conversations/{cid}").status_code == 403
                for act, params in (("conversation.delete", {"conversation_id": cid}), ("conversation.duplicate", {"conversation_id": cid}),
                                    ("conversation.update", {"conversation_id": cid, "title": "x"})):
                    got = client.post("/api/actions/invoke", json={"name": act, "params": params})
                    assert got.status_code == 403 and "SECRET" not in got.text, (act, got.status_code, got.text[:120])
    alice = next(c for n, c, _ in four if n == "alice")
    made = alice.post("/api/chat/conversations", json={"title": "mine"}).json()["id"]  # her own, no scope: hers alone
    assert alice.get(f"/api/chat/conversations/{made}").status_code == 200
    assert made in alice.get("/api/chat/conversations").text
    assert alice.put(f"/api/chat/conversations/{made}", json={"title": "still mine"}).status_code == 200
    assert alice.delete(f"/api/chat/conversations/{made}").status_code == 200
    owner = _as(project.harness, "owner")  # the owner reads every page, so every conversation
    assert theirs.id in owner.get("/api/chat/conversations").text and onb.id in owner.get("/api/chat/conversations").text
    assert db.get(Conversation, theirs.id) is not None and db.get(Conversation, onb.id) is not None


def test_h1_h8_n6_a_run_over_a_folder_source_is_shown_and_acted_on_only_to_a_caller_who_reads_its_pages(project, four, tmp_path, monkeypatch):
    """#6325: the recipe's folder source names no id in the request. The run's record is what says which pages its state rests on."""
    import time

    from fichero_server.importers import derivatives
    from fichero_server.models import DocType, FileType, Status

    monkeypatch.setattr(derivatives, "_embed_stage", lambda doc_id, library: None)
    db = db_manager.get_database(project.harness.library)
    page = tmp_path / "b1.txt"
    page.write_text("SECRETTEXT")
    row = db.get(Document, project.ids["b1"])
    row.path, row.file_type, row.doc_type, row.status, row.page_content = str(page), FileType.text, DocType.file, Status.completed, "SECRETTEXT"
    db.save(row)
    recipe = {"name": "recipe over B", "edges": [], "nodes": [
        {"id": "src", "tool": "folder", "label": "F", "inputs": {"folder_id": project.ids["B"], "include_subfolders": True}, "config": {}}]}
    owner = _as(project.harness, "owner")
    wid = owner.post("/api/workflows", json=recipe).json()["id"]
    thread = owner.post("/api/workflow-execution/execute", json={"workflow_id": wid, "inputs": {}}).json()["thread_id"]
    for _ in range(300):
        if owner.get(f"/api/workflow-execution/threads/{thread}/status").json().get("status") in ("completed", "failed"):
            break
        time.sleep(0.2)
    base = f"/api/workflow-execution/threads/{thread}"
    # A folder source passes files on and the run keeps no page text (its log says "no text output"); what the run does hold is the
    # folder it read, in its snapshot: the owner reads that, and the refused callers below must not (#6586).
    assert project.ids["B"] in owner.get(base + "/run").text
    erin = _person(project.harness, "erin")
    project.harness.app_db.set_library_role(user_id=erin.id, library_path=authz.normalize_library_path(project.library), role=authz.ROLE_EDITOR)
    assert _as(project.harness, "erin").get(base + "/run").status_code == 200  # a plain editor keeps it
    for name, client, decoy in four:
        for path in ("/status", "/history", "/run", "/episodes"):
            got = client.get(base + path + decoy)
            assert got.status_code == 403 and "SECRET" not in got.text and project.ids["B"] not in got.text, (name, path, got.status_code)
        if name != "bob" and name != "dana":  # a viewer is refused a write for being a viewer
            for method, path in (("POST", "/read-again"), ("POST", "/cancel"), ("POST", "/pause"), ("DELETE", ""), ("POST", "/resume")):
                assert client.request(method, base + path + decoy, json={}).status_code == 403, (name, method, path)
            assert client.post("/api/workflow-execution/runs/delete" + decoy, json={"thread_ids": [thread]}).status_code == 403, name
        assert client.get(f"/api/workflow-execution/comparisons?left={thread}&right={thread}").status_code == 403, name
        # starting a run over the recipe is a write on its source folder
        assert client.post("/api/workflow-execution/execute" + decoy, json={"workflow_id": wid, "inputs": {}}).status_code == 403, name
    assert owner.get(base + "/run").status_code == 200


def test_h6_an_export_that_names_a_path_on_the_mac_is_an_editors_right(project, four, tmp_path):
    """#6325 H6, reversed by the owner's ruling of 2026-11-01: writing a path on the Mac is part of an editor's work. No export route with an
    `output_path` depends on the owner check; a plain editor exports page A; a caller whose reads differ page by page is still refused by the
    body-id read check (`test_read_exports_check_the_body_ids_6320.py`)."""
    from fastapi.routing import APIRoute
    from fichero_server.api.routes.auth.accounts import _require_owner_for_writes
    from tests.route_inventory import served_routes

    named = [r for r in served_routes(project.harness.app) if isinstance(r, APIRoute) and r.path.startswith("/api/export/") and r.body_field is not None
             and "output_path" in getattr(r.body_field.field_info.annotation, "model_fields", {})]
    assert len(named) >= 7
    assert not [r.path for r in named if _require_owner_for_writes in {d.call for d in _all_dependencies(r.dependant)}]
    erin = _plain(project, "erin", authz.ROLE_EDITOR)
    got = erin.post("/api/export/jsonl", json={"output_path": str(tmp_path / "out"), "target_id": project.ids["A"]})
    assert got.status_code == 200, got.text[:200]


def _recipe(client, nodes):
    made = client.post("/api/workflows", json={"name": "recipe", "edges": [], "nodes": nodes})
    assert made.status_code == 200, made.text
    return made.json()["id"]


def test_recipes_that_name_no_page_or_write_a_path_are_refused_at_every_start(project, four, tmp_path):
    """#6325 items 1-3 (review 6): the run's text and files come out through a recipe whose source names no page (a folder by name, a
    search) or whose step writes a path. One check, `recipe_check`, in front of execute, chains, batches and schedules."""
    alice = next(c for n, c, _ in four if n == "alice")
    owner = _as(project.harness, "owner")
    out = str(tmp_path / "copied")
    recipes = {
        "by name": [{"id": "s", "tool": "folder", "label": "F", "inputs": {"folder_path": "SECRETFOLDER"}, "config": {}}],
        "search": [{"id": "s", "tool": "search", "label": "S", "inputs": {"query": "SECRET", "search_type": "fulltext"}, "config": {}}],
        "export": [{"id": "e", "tool": "export_documents", "label": "E", "inputs": {"formats": ["markdown"], "destination": out}, "config": {}}],
        "export of B": [{"id": "e", "tool": "export_documents", "label": "E", "inputs": {"source_id": project.ids["B"], "destination": out}, "config": {}}],
    }
    for label, nodes in recipes.items():
        wid = _recipe(owner, nodes)  # alice cannot save these (review 8 item 4); the owner's is what she is refused to start
        assert alice.post("/api/workflow-execution/execute", json={"workflow_id": wid, "inputs": {}}).status_code == 403, label
        chain = owner.post("/api/chains", json={"name": "c", "steps": [{"id": "s1", "workflow_id": wid, "name": "s"}]})
        assert chain.status_code == 200, chain.text
        cid = chain.json()["id"]
        assert alice.post(f"/api/chains/{cid}/execute-steps", json={"inputs": {}}).status_code == 403, label
        assert alice.post(f"/api/chains/{cid}/execute", json={"inputs": {}}).status_code == 403, label
        batch = owner.post("/api/batches", json={"workflow_id": wid, "items": [{"x": 1}]})
        assert batch.status_code == 200, batch.text
        assert alice.post(f"/api/batches/{batch.json()['batch_id']}/execute").status_code == 403, label
        assert alice.post("/api/schedules", json={"name": "n", "workflow_id": wid, "config": {"schedule_type": "cron", "cron_expression": "0 3 * * *"}, "inputs": {}}).status_code == 403, label
        assert alice.post("/api/batches", json={"workflow_id": wid, "items": [{"x": 1}]}).status_code == 403, label
    assert not (tmp_path / "copied").exists()
    # the owner's own recipe is not touched
    wid = _recipe(owner, recipes["by name"])
    assert owner.post("/api/workflow-execution/execute", json={"workflow_id": wid, "inputs": {}}).status_code == 202


def test_item4_an_owner_only_route_is_not_open_through_its_action(project, four):
    """Review 6 item 4: `POST /api/actions/invoke` reached the actions behind the owner-only routes with library write alone."""
    erin = _person(project.harness, "erin")
    project.harness.app_db.set_library_role(user_id=erin.id, library_path=authz.normalize_library_path(project.library), role=authz.ROLE_EDITOR)
    cases = (("provider.update", {"provider_id": "x", "name": "n"}), ("document.relink_originals", {"new_root": "/nowhere"}),
             ("document.unrelink_originals", {"moved": {}}), ("library.release", {"path": project.library}),
             ("model.download", {"runtime": "x", "model": "y"}), ("import.folder", {"path": "/nowhere"}))
    for who, client in [(n, c) for n, c, _ in four] + [("erin", _as(project.harness, "erin"))]:
        for name, params in cases:
            got = client.post("/api/actions/invoke", json={"name": name, "params": params})
            assert got.status_code in (403, 422), (who, name, got.status_code, got.text[:100])
            if got.status_code == 422:  # a body the action's model refuses is no proof: say which
                raise AssertionError(f"fix the body for {name}: {got.text[:200]}")
    owner = _as(project.harness, "owner")
    assert owner.post("/api/actions/invoke", json={"name": "document.relink_originals", "params": {"new_root": "/nowhere"}}).status_code != 403


def test_item5_only_the_owner_approves_an_agent_write(project, four):
    for who, client, decoy in four:
        got = client.post("/api/agents/write/approve?record_id=x", json={"approved_by": "owner", "approved": True})
        assert got.status_code == 403 and "owner access required" in got.text, who
    assert _as(project.harness, "owner").post("/api/agents/write/approve?record_id=x", json={"approved_by": "owner", "approved": True}).status_code == 404


def test_single_user_a_paired_device_acts_as_the_owner_so_the_owner_only_actions_still_answer(harness):
    """Multi-user off: a paired device is bound to the owner account, so its actor passes `require_app_owner` (the actions made
    owner-only for review 6 item 4 do not lock the one person out)."""
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.security import accounts

    assert not authz.multiuser_enabled()
    owner = harness.app_db.create_user(username="theowner", display_name="O", password_hash=accounts.hash_password("x"), is_owner=True)
    ctx = ActionContext(actor=owner.username, library_path=str(harness.library), is_bootstrap=False)
    for name, params in (("provider.update", {"provider_id": "none"}), ("document.relink_originals", {"new_root": "/nowhere"})):
        try:
            registry.invoke(db_manager.get_database(harness.library), name, params, ctx)
        except authz.AuthorizationError as refused:
            raise AssertionError(f"{name} refused the one person: {refused}") from refused
        except Exception:  # noqa: BLE001 -- a missing provider or folder is past the owner check
            pass


def _plain(project, name, role):
    u = _person(project.harness, name)
    project.harness.app_db.set_library_role(user_id=u.id, library_path=authz.normalize_library_path(project.library), role=role)
    return _as(project.harness, name)


def test_o2_a_person_shared_one_folder_writes_notes_and_annotations_on_that_folder_only(project, four):
    a1, b1 = project.ids["a1"], project.ids["b1"]
    carla, dana = ({n: c for n, c, _ in four})["carla"], ({n: c for n, c, _ in four})["dana"]
    def note(doc):
        return carla.put(f"/api/documents/{doc}/notes", json={"content": "n"}).status_code

    def mark(who, body):
        return who.post("/api/annotations", json=body).status_code

    assert (note(a1), note(b1)) == (200, 403)
    assert mark(carla, {"kind": "highlight", "document_id": a1}) == 200
    assert mark(carla, {"kind": "highlight", "document_id": b1}) == 403
    assert mark(carla, {"kind": "highlight"}) == 403  # names nothing: the library itself
    assert mark(dana, {"kind": "highlight", "document_id": a1}) == 403  # shared to read only
    assert carla.post("/api/research/notes", json={"project_id": "p", "content": "c"}).status_code == 403  # a research project's note is the project's, not a folder's


def test_viewers_cannot_spend_keys_or_use_the_network(project):
    fred, erin = _plain(project, "fred", authz.ROLE_VIEWER), _plain(project, "erin", authz.ROLE_EDITOR)
    for path, body in (("/api/model-comparison/compare", {}), ("/api/model-comparison/compare-node", {}),
                       ("/api/research/tools/web-search", {}), ("/api/research/tools/browser-navigate", {})):
        assert fred.post(path, json=body).status_code == 403, path
        assert erin.post(path, json=body).status_code != 403, path  # past the gate (the empty body is then a 422)


def test_item1_a_run_that_names_no_page_is_not_shown_to_a_caller_with_a_deny(project, four, tmp_path, monkeypatch):
    """Review 8 item 1: a run of a `search` source, or a `folder` source by path, records no page; its state, history and text were shown."""
    import time

    from fichero_server.importers import derivatives
    from fichero_server.models import DocType, FileType, Status

    monkeypatch.setattr(derivatives, "_embed_stage", lambda doc_id, library: None)
    db = db_manager.get_database(project.harness.library)
    row = db.get(Document, project.ids["b1"])
    row.file_type, row.doc_type, row.status, row.page_content = FileType.text, DocType.file, Status.completed, "SECRETTEXT"
    db.save(row)
    owner = _as(project.harness, "owner")
    erin = _plain(project, "erin", authz.ROLE_EDITOR)
    recipes = {
        "search": [{"id": "s", "tool": "search", "label": "S", "inputs": {"query": "SECRETTEXT", "search_type": "fulltext"}, "config": {}}],
        "folder by path": [{"id": "s", "tool": "folder", "label": "F", "inputs": {"folder_path": "SECRETFOLDER"}, "config": {}}],
    }
    for label, nodes in recipes.items():
        wid = _recipe(owner, nodes)
        thread = owner.post("/api/workflow-execution/execute", json={"workflow_id": wid, "inputs": {}}).json()["thread_id"]
        for _ in range(300):
            if owner.get(f"/api/workflow-execution/threads/{thread}/status").json().get("status") in ("completed", "failed"):
                break
            time.sleep(0.2)
        base = f"/api/workflow-execution/threads/{thread}"
        assert erin.get(base + "/status").status_code == 200, label  # a plain editor reads every page: nothing to hide
        for name, client, decoy in four:
            if name in ("carla", "dana"):
                continue
            for path in ("/status", "/history", "/run"):
                got = client.get(base + path + decoy)
                assert got.status_code == 403 and "SECRET" not in got.text, (label, name, path, got.status_code)


def test_item3_a_sub_workflow_step_is_checked_with_its_childs_steps(project, four, tmp_path):
    """Review 8 item 3: a parent whose only step is `sub_workflow` started a child that writes a path, or reads a folder by name or a search."""
    alice = next(c for n, c, _ in four if n == "alice")
    owner = _as(project.harness, "owner")
    out = str(tmp_path / "copied")
    children = {
        "export": [{"id": "e", "tool": "export_documents", "label": "E", "inputs": {"formats": ["markdown"], "destination": out}, "config": {}}],
        "search": [{"id": "s", "tool": "search", "label": "S", "inputs": {"query": "SECRET", "search_type": "fulltext"}, "config": {}}],
        "folder on B": [{"id": "f", "tool": "folder", "label": "F", "inputs": {"folder_id": project.ids["B"]}, "config": {}}],
    }
    for label, nodes in children.items():
        child = _recipe(owner, nodes)
        parent = _recipe(owner, [{"id": "p", "tool": "sub_workflow", "label": "P", "inputs": {}, "config": {"workflow_ref": child}}])
        assert alice.post("/api/workflow-execution/execute", json={"workflow_id": parent, "inputs": {}}).status_code == 403, label
    assert not (tmp_path / "copied").exists()


def test_item2_compare_tool_workflow_and_node_check_the_recipe_they_run(project, four, tmp_path, monkeypatch):
    """Review 8 item 2: `compare-tool` with a folder input, and `compare-workflow` / `compare-node` over a search or an export step,
    read denied text or wrote a path for a caller with a deny; and a caller's `library_path` in the tool's inputs chose the library."""
    from types import SimpleNamespace

    from fichero_server.api.routes.ai import model_comparison

    base = "/api/model-comparison/"
    out = str(tmp_path / "copied")
    search = {"id": "s", "tool": "search", "label": "S", "inputs": {"query": "SECRET", "search_type": "fulltext"}, "config": {}}
    export = {"id": "e", "tool": "export_documents", "label": "E", "inputs": {"formats": ["markdown"], "destination": out}, "config": {}}
    a1 = project.ids["a1"]
    assert _all_refused(four, "POST", base + "compare-tool", {"tool_name": "folder", "models": [],
                                                              "inputs": {"folder_id": project.ids["B"], "include_subfolders": True, "library_path": project.library}},
                        who=("alice",))
    assert _all_refused(four, "POST", base + "compare-tool", {"tool_name": "export_documents", "models": [], "inputs": {"destination": out}}, who=("alice",))
    for label, node in (("search", search), ("export", export)):
        wf = {"workflow": {"name": "w", "nodes": [node], "edges": []}}
        assert _all_refused(four, "POST", base + "compare-workflow", {**wf, "doc_id": a1, "models": []}, who=("alice",)), label
        assert _all_refused(four, "POST", base + "compare-node", {**wf, "node_id": "s" if node is search else "e", "models": []}, who=("alice",)), label
    assert not (tmp_path / "copied").exists()
    # a plain editor reads every page: the folder tool is not refused to her, and the library the tool reads is the one the request named
    seen = {}

    class Engine:
        async def compare_tool(self, **kw):
            seen.update(kw)
            return SimpleNamespace(to_dict=lambda: {"prompt": "", "models_compared": [], "results": [], "fastest_model": None, "cheapest_model": None, "total_latency_ms": 0.0, "comparison_id": "c", "timestamp": "2026-11-01T00:00:00"}, results=[])

    monkeypatch.setattr(model_comparison, "get_comparison_engine", lambda: Engine())
    monkeypatch.setattr(model_comparison, "_model_specs", lambda *a, **k: [])
    erin = _plain(project, "erin", authz.ROLE_EDITOR)
    got = erin.post(base + "compare-tool", json={"tool_name": "folder", "models": [], "inputs": {"folder_id": project.ids["B"], "library_path": "/elsewhere/other.fichero"}})
    assert got.status_code != 403, got.text[:200]
    assert seen["inputs"]["library_path"] != "/elsewhere/other.fichero"


def test_item4_a_caller_with_a_deny_cannot_save_a_recipe_the_run_check_would_refuse(project, four, tmp_path):
    """Review 8 item 4: a schedule (or a file watcher) fires its recipe with no caller to check, so a recipe edited to `export_documents`
    after it was scheduled wrote the path. The save is where the rule runs."""
    alice = next(c for n, c, _ in four if n == "alice")
    owner = _as(project.harness, "owner")
    erin = _plain(project, "erin", authz.ROLE_EDITOR)
    export = {"id": "e", "tool": "export_documents", "label": "E", "inputs": {"formats": ["markdown"], "destination": str(tmp_path / "copied")}, "config": {}}
    search = {"id": "s", "tool": "search", "label": "S", "inputs": {"query": "SECRET", "search_type": "fulltext"}, "config": {}}
    harmless = {"id": "h", "tool": "folder", "label": "F", "inputs": {"folder_id": project.ids["A"]}, "config": {}}
    for node in (export, search):
        assert alice.post("/api/workflows", json={"name": "r", "edges": [], "nodes": [node]}).status_code == 403
        data = {"nodes": [node], "edges": []}
        assert alice.post("/api/workflows/import", json=data).status_code == 403
        assert alice.post("/api/actions/invoke", json={"name": "workflow.create", "params": {"name": "r", "edges": [], "nodes": [node]}}).status_code == 403
        assert alice.post("/api/actions/invoke", json={"name": "workflow.import", "params": {"name": "r", "description": "", "workflow_data": data}}).status_code == 403
    mine = _recipe(alice, [harmless])
    owners = _recipe(owner, [harmless])
    for wid in (mine, owners):
        body = {"name": "r", "edges": [], "nodes": [export]}
        assert alice.put(f"/api/workflows/{wid}", json=body).status_code == 403
        assert alice.post("/api/actions/invoke", json={"name": "workflow.update", "params": {"workflow_id": wid, "workflow": body}}).status_code == 403
    assert alice.put(f"/api/workflows/{mine}", json={"name": "renamed", "edges": [], "nodes": [harmless]}).status_code == 200
    for client in (owner, erin):  # nobody whose reads can differ page by page is held to it
        assert client.post("/api/workflows", json={"name": "r", "edges": [], "nodes": [export]}).status_code == 200


def test_item5_a_recipe_step_that_writes_a_path_or_runs_a_program_is_an_editors_right(project, four, tmp_path):
    """Review 8 item 5, reversed by the owner's ruling of 2026-11-01: a recipe step that writes a path or runs a program is an editor's right
    to save, run and schedule. A caller whose reads differ page by page is still refused such a recipe at the save (item 4) and at every
    start (`recipe_hazard`): the two doors agree the other way round. The editor's `cli_agent` run is saved, not fired (it starts a program)."""
    alice = next(c for n, c, _ in four if n == "alice")
    erin = _plain(project, "erin", authz.ROLE_EDITOR)
    out = tmp_path / "copied"
    export = {"id": "e", "tool": "export_documents", "label": "E", "inputs": {"formats": ["markdown"], "destination": str(out)}, "config": {}}
    cli = {"id": "c", "tool": "cli_agent", "label": "C", "inputs": {"task": "x"}, "config": {}}
    wid = _recipe(erin, [export])
    assert erin.post("/api/workflow-execution/execute", json={"workflow_id": wid, "inputs": {}}).status_code == 202
    assert alice.post("/api/workflow-execution/execute", json={"workflow_id": wid, "inputs": {}}).status_code == 403
    assert alice.put(f"/api/workflows/{wid}", json={"name": "r", "edges": [], "nodes": [export]}).status_code == 403
    _recipe(erin, [cli])
    harmless = {"id": "f", "tool": "folder", "label": "F", "inputs": {"folder_id": project.ids["A"]}, "config": {}}
    edited = _recipe(erin, [harmless])  # one schedule per test: the harness's scheduler loop closes after the first request that adds a job
    schedule = {"name": "n", "workflow_id": edited, "config": {"schedule_type": "cron", "cron_expression": "0 3 * * *"}, "inputs": {}}
    assert erin.post("/api/schedules", json=schedule).status_code == 200
    # an editor edits the scheduled recipe into an export (review 9 must-fix 1): allowed, the same right as running one
    assert erin.put(f"/api/workflows/{edited}", json={"name": "r", "edges": [], "nodes": [export]}).status_code == 200


def test_item6_a_viewer_does_not_make_a_library_of_his_own_and_so_an_owner_role_to_spend_keys(project, tmp_path):
    """Review 8 item 6: `POST /api/library` was open to a viewer, who got the `owner` role on the new library and named it to pass `editor_or_owner_only`."""
    fred, erin = _plain(project, "fred", authz.ROLE_VIEWER), _plain(project, "erin", authz.ROLE_EDITOR)
    for client in (fred, erin):
        target = tmp_path / f"{id(client)}.fichero"
        assert client.post("/api/library", json={"path": str(target)}).status_code == 403
        assert not target.exists()
    owner = _as(project.harness, "owner")
    assert owner.post("/api/library", json={"path": str(tmp_path / "owners.fichero")}).status_code == 200


def test_item7_activitys_retry_of_a_run_is_checked_like_read_again(project, four):
    """Review 8 item 7: `POST /api/activity/jobs/{run}/retry` went into `read_again` without `run_check`; `read-again` on the run routes is 403 for a caller with a deny."""
    import time

    owner = _as(project.harness, "owner")
    wid = _recipe(owner, [{"id": "s", "tool": "search", "label": "S", "inputs": {"query": "SECRETTEXT", "search_type": "fulltext"}, "config": {}}])
    thread = owner.post("/api/workflow-execution/execute", json={"workflow_id": wid, "inputs": {}}).json()["thread_id"]
    for _ in range(300):
        if owner.get(f"/api/workflow-execution/threads/{thread}/status").json().get("status") in ("completed", "failed"):
            break
        time.sleep(0.2)
    for name, client, decoy in four:
        if name in ("carla", "dana"):
            continue
        got = client.post(f"/api/activity/jobs/{thread}/retry{decoy}")
        assert got.status_code == 403, (name, got.status_code, got.text)


def test_a_reread_of_edited_lines_is_refused_for_a_caller_denied_the_page(project, four):
    """`POST /api/recipes/project/reread-edited` names its lines in the body: a line on a page the caller is denied is refused."""
    from fichero_server.models.anchors import SourceAnchor
    from fichero_server.models.knowledge import ProvenanceKind
    from fichero_server.models.segments import Segment, SegmentPass, bbox_and_tile_from_anchor

    db = db_manager.get_database(project.harness.library)
    document_id = project.ids["b1"]
    pass_row = SegmentPass(document_id=document_id, name="p", provenance_kind=ProvenanceKind.workflow)
    db.save(pass_row)
    anchor = SourceAnchor(document_id=document_id, rect=[0.1, 0.1, 0.1, 0.1])
    x, y, w, h, tile = bbox_and_tile_from_anchor(anchor)
    line = Segment(document_id=document_id, pass_id=pass_row.id, kind="word", anchor=anchor, bbox_x=x, bbox_y=y, bbox_w=w, bbox_h=h,
                   tile=tile, doc_kind=f"{document_id}:word", provenance_kind=ProvenanceKind.workflow)
    db.save(line)
    assert _all_refused(four, "POST", "/api/recipes/project/reread-edited", {"segment_ids": [line.id]}, who=("alice", "bob", "carla"))


def test_a_comment_on_a_line_of_a_denied_page_is_not_withdrawn_or_restored_by_a_caller_denied_the_page(project, four):
    """`kg.comment.withdraw` and `kg.comment.restore` name only the comment: a comment on a line or on a page the caller is
    denied resolves to that page, so a deny on the page reaches it."""
    from fichero_server.models.anchors import SourceAnchor
    from fichero_server.models.kg_comments import CommentAnchorKind, KgComment
    from fichero_server.models.knowledge import ProvenanceKind
    from fichero_server.models.segments import Segment, SegmentPass, bbox_and_tile_from_anchor

    db = db_manager.get_database(project.harness.library)
    document_id = project.ids["b1"]
    pass_row = SegmentPass(document_id=document_id, name="p", provenance_kind=ProvenanceKind.workflow)
    db.save(pass_row)
    anchor = SourceAnchor(document_id=document_id, rect=[0.1, 0.1, 0.1, 0.1])
    x, y, w, h, tile = bbox_and_tile_from_anchor(anchor)
    line = Segment(document_id=document_id, pass_id=pass_row.id, kind="word", anchor=anchor, bbox_x=x, bbox_y=y, bbox_w=w, bbox_h=h,
                   tile=tile, doc_kind=f"{document_id}:word", provenance_kind=ProvenanceKind.workflow)
    db.save(line)
    on_line = KgComment(anchor_kind=CommentAnchorKind.segment, anchor_id=line.id, body="on the line")
    on_page = KgComment(anchor_kind=CommentAnchorKind.source, anchor_id=document_id, body="on the page")
    for comment in (on_line, on_page):
        db.save(comment)
    for comment in (on_line, on_page):
        for name in ("kg.comment.withdraw", "kg.comment.restore"):
            assert _all_refused(four, "POST", "/api/actions/invoke", {"name": name, "params": {"comment_id": comment.id}}, who=("alice", "bob", "carla"))
    assert all(db.get(KgComment, c.id).withdrawn_at is None for c in (on_line, on_page))
    owner = _as(project.harness, "owner")
    assert owner.post("/api/actions/invoke", json={"name": "kg.comment.withdraw", "params": {"comment_id": on_line.id}}).status_code == 200


def test_a_viewer_does_not_add_or_bookmark_a_model_card(project, four):
    """`POST /api/recipes/candidates/add` reads Hugging Face over the network and, with `.../bookmark`, writes the engine-wide kept
    list, and `DELETE .../bookmark` writes it too: a viewer may not use the network or change what every library sees (`source.rights.a-viewer-cannot-spend-keys-or-network`).
    An editor passes the check and reaches the route (an address naming no model is 422, a card no search found is 404)."""
    assert _all_refused(four, "POST", "/api/recipes/candidates/add", {"address": "acme/x"}, who=("bob", "dana"))
    assert _all_refused(four, "POST", "/api/recipes/candidates/bookmark", {"key": "nobody/nothing"}, who=("bob", "dana"))
    assert _all_refused(four, "DELETE", "/api/recipes/candidates/bookmark", {"key": "nobody/nothing"}, who=("bob", "dana"))
    alice = dict((n, c) for n, c, _ in four)["alice"]
    assert alice.post("/api/recipes/candidates/add", json={"address": "nonsense"}).status_code == 422
    assert alice.post("/api/recipes/candidates/bookmark", json={"key": "nobody/nothing"}).status_code == 404
    assert alice.request("DELETE", "/api/recipes/candidates/bookmark", json={"key": "nobody/nothing"}).status_code == 404
