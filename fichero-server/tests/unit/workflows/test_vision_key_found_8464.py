"""`providers.key-lookup-matches-test` (#8464, owner 2026-12-22): the vision call's log says `key_found` from the key the call
resolves, which is the key the connection test verifies. A Hugging Face key in the keychain was logged as `key_found=False`
because the log read the config's own key field, which a call from the app leaves empty."""
from __future__ import annotations

import logging

from fichero_server import llm
from fichero_server.llm import LLMConfig
from fichero_server.workflows.tools import vision_call_guards as guards

IMAGE = "data:image/png;base64,iVBORw0KGgo="


def test_the_vision_log_finds_the_huggingface_key_the_connection_test_finds(monkeypatch, caplog, tmp_path):
    monkeypatch.setattr(llm, "get_api_key", lambda provider: "hf_test_key" if provider == "huggingface" else None)
    assert llm.get_api_key("huggingface")  # what the connection test verifies
    config = LLMConfig(provider="huggingface", model="Qwen/Qwen3-VL-8B-Instruct")  # no api_key: the call resolves it
    caplog.set_level(logging.INFO, logger=guards.logger.name)
    guards.refuse_empty_image(IMAGE, config, str(tmp_path / "page.png"))
    assert "key_found=True" in caplog.text


def test_the_vision_log_says_no_key_when_there_is_none(monkeypatch, caplog, tmp_path):
    monkeypatch.setattr(llm, "get_api_key", lambda provider: None)
    config = LLMConfig(provider="huggingface", model="Qwen/Qwen3-VL-8B-Instruct")
    caplog.set_level(logging.INFO, logger=guards.logger.name)
    guards.refuse_empty_image(IMAGE, config, str(tmp_path / "page.png"))
    assert "key_found=False" in caplog.text
