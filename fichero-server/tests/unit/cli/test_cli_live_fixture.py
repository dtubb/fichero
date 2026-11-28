from tests.integration._cli_live import fill_path


def test_fill_path_uses_seeded_ids_and_fallback():
    summary = {
        "keys": {
            "artifact": "art-1",
            "doc_letter": "doc-1",
            "entity_person": "ent-1",
            "collection": "folder-1",
            "page": "page-1",
            "workflow": "wf-1",
        },
        "ids": {"claims": ["claim-1"]},
    }

    assert fill_path("/api/documents/{document_id}/claims/{claim_id}", summary) == "/api/documents/doc-1/claims/claim-1"
    assert fill_path("/api/missing/{unknown_id}", summary) == "/api/missing/contract-walk-nonexistent"


def test_seeding_on_a_mac_without_the_search_model_never_asks_for_it(tmp_path, monkeypatch):
    """The seed saves names and statements, and each save embeds. Where the pinned model is not cached, fastembed's load
    makes `tmp/` in the embedding cache, which is linked to the real one: the real-state guard failed the first test of
    every module that uses `cli_live_engine`. The seed runs with the word-hash stand-in there, and the loader is the
    engine's own again afterwards."""
    from fichero_server.db import embed_process
    from tests._real_state_guard import drain
    from tests.integration import _cli_live

    asked = []

    def the_real_loader(model_name, *_a, **_k):
        asked.append(model_name)
        raise RuntimeError("the pinned model was asked for")

    monkeypatch.setattr(embed_process, "load_text_embedding", the_real_loader)
    monkeypatch.setattr(_cli_live, "embedding_model_cached", lambda: False)

    summary = _cli_live.seed_without_fetching_a_model(tmp_path / "library.fichero")

    assert summary["ids"]["claims"]
    assert asked == []
    assert embed_process.load_text_embedding is the_real_loader
    assert drain() == []
