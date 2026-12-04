"""research.chat.names-the-model-that-answered: model_used is the provider and model that ran, never auto/auto."""

from fichero_server.api.routes.system import chat as chat_module
from fichero_server.llm import LLMConfig

from tests.unit.api.test_chat_context_is_the_matched_passage import _FakeLLM


def test_chat_names_the_model_that_answered(client, monkeypatch):
    monkeypatch.setattr(chat_module, "_get_langchain_llm", lambda *_a, **_k: _FakeLLM())
    monkeypatch.setattr(
        chat_module, "_chat_config", lambda *_a, **_k: LLMConfig(provider="apple", model="apple-intelligence")
    )

    r = client.post("/api/chat", json={"message": "Anything?"})

    assert r.status_code == 200
    assert r.json()["model_used"] == "apple/apple-intelligence"
