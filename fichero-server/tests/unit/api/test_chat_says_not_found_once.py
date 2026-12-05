"""research.chat.says-not-found-once: nothing above the floor means no sources and a prompt that asks for one sentence."""

from tests.unit.api.test_chat_context_is_the_matched_passage import _FakeLLM


def test_chat_says_not_found_once(client, db, monkeypatch):
    seen = {}

    def _search(_self, **kw):
        seen.update(kw)
        return [], 0, {}

    monkeypatch.setattr(type(db), "search", _search)
    fake_llm = _FakeLLM()
    monkeypatch.setattr(
        "fichero_server.api.routes.system.chat._get_langchain_llm", lambda *_a, **_k: fake_llm
    )

    r = client.post("/api/chat", json={"message": "Who painted the ceiling?", "provider": "openai", "model": "gpt-4o-mini"})

    assert r.status_code == 200
    body = r.json()
    assert body["sources"] == []
    system = fake_llm.messages[0].content
    assert "say in one sentence that nothing in the project answers it" in system
    assert "Question: Who painted the ceiling?" in fake_llm.messages[-1].content  # no page was handed over
    assert body["context_count"] == 0
    assert body["conversation_id"]
    assert seen["min_score"] > 0  # the search's floor applies; chat no longer asks for everything
