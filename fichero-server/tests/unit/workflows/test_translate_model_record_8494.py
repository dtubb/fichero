"""#8494: the Translate step runs with the model chosen for it.

A recipe's Translate step hands the translate tool the id of a saved model record (a model profile, 32 hex
characters) as its provider. The tool must resolve that id to the record's provider and model, the way the reading
and correcting steps do, and call that model. A record that no longer exists fails the step with a message naming
the step and saying the chosen model is missing, never with "Unknown LLM provider".
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

import fichero_server.llm as llm
from fichero_server.llm import LLMConfig
from fichero_server.llm.model_profiles import ModelProfile, ModelProfileParams
from fichero_server.workflows.builder import _resolve_node_llm_config
from fichero_server.workflows.tools.text_translate import text_translate
from fichero_server.workflows.types import NodeDef

RECORD_ID = "3f9c2a7e0b1d4c58a6e2f19d7b4c0a12"


def _profile() -> ModelProfile:
    return ModelProfile(
        id=RECORD_ID,
        name="Chosen for Translate",
        provider="ollama",
        model="llama3.2",
        role="text",
        local_only=True,
        params=ModelProfileParams(temperature=0.1),
    )


def _fake_db(profile: ModelProfile | None):
    return SimpleNamespace(
        get_model_profile=lambda profile_id: (
            profile if profile is not None and profile_id == profile.id else None
        ),
        get_model_profile_by_name=lambda _name: None,
        get_default_model_for_category=lambda _category: ("openai", "gpt-category"),
        get_default_model=lambda: None,
        list_providers=lambda: [],
        list_models=lambda _provider_id: [],
    )


def _translate_node(provider_name: str) -> NodeDef:
    return NodeDef(
        id="text_translate",
        tool="text_translate",
        label="Translate",
        provider_name=provider_name,
        config={},
    )


@pytest.fixture
def translate_tool_def(monkeypatch):
    monkeypatch.setattr(
        "fichero_server.workflows.builder.get_tool_def",
        lambda _tool: SimpleNamespace(uses_llm=True, category="llm"),
    )


def test_translate_node_with_a_record_id_resolves_to_the_records_provider_and_model(
    monkeypatch, translate_tool_def
):
    monkeypatch.setattr("fichero_server.db.app.get_app_db", lambda: _fake_db(_profile()))

    resolved = _resolve_node_llm_config(
        _translate_node(RECORD_ID), LLMConfig(provider="openai", model="gpt-workflow")
    )

    assert resolved.provider == "ollama"
    assert resolved.model == "llama3.2"
    assert resolved.temperature == 0.1


def test_translate_tool_calls_the_records_model(monkeypatch, translate_tool_def):
    monkeypatch.setattr("fichero_server.db.app.get_app_db", lambda: _fake_db(_profile()))
    resolved = _resolve_node_llm_config(_translate_node(RECORD_ID), LLMConfig(provider="", model=""))

    called: list[tuple[str, str]] = []

    async def fake_chat(prompt, *, config, system):
        called.append((config.provider, config.model))
        return "Hello"

    monkeypatch.setattr(llm, "chat", fake_chat)

    result = asyncio.run(text_translate(
        {"text": "Hola", "save_to_db": False}, {}, resolved,
    ))

    assert called == [("ollama", "llama3.2")]
    assert result["text"] == "Hello"


def test_missing_record_fails_the_step_naming_it_and_not_as_an_unknown_provider(
    monkeypatch, translate_tool_def
):
    monkeypatch.setattr("fichero_server.db.app.get_app_db", lambda: _fake_db(None))

    with pytest.raises(ValueError) as caught:
        _resolve_node_llm_config(_translate_node(RECORD_ID), LLMConfig(provider="openai", model="gpt-workflow"))

    message = str(caught.value)
    assert "Translate" in message  # the step, by its label
    assert "missing" in message
    assert "choose" in message.lower()
    assert "Unknown LLM provider" not in message
