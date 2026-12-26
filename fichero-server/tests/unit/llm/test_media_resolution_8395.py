"""#8395: a dense page reaches the model at the resolution its text needs: the request asks for high media resolution,
a page taller than one image budget is read in bands, the tokens in are recorded, and a tiny answer from a thumbnail is
unread with its reason instead of saved as an empty reading. Every provider here is a fake."""
from __future__ import annotations

import asyncio
import base64
import io
import itertools

import pytest
from langchain_core.messages import AIMessage
from PIL import Image

from fichero_server import llm
from fichero_server.llm import LLMConfig, reasoning_policy as policy
from fichero_server.llm import vision_call
from fichero_server.llm.vision_call import image_part

_unique = itertools.count()


def _uri(w: int, h: int) -> str:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _answer(text: str, *, tokens_in: int = 5000, out: int = 50) -> AIMessage:
    return AIMessage(content=text, response_metadata={"finish_reason": "stop"},
                     usage_metadata={"input_tokens": tokens_in, "output_tokens": out, "total_tokens": tokens_in + out})


def _call(monkeypatch, config, images, answers):
    sent = []

    class _Model:
        async def ainvoke(self, messages):
            sent.append(messages[0])
            return answers.pop(0)

    async def ready(*a, **k):
        return None

    async def once(make_coro, config):
        return await make_coro()

    policy.set_catalogue([])
    monkeypatch.setattr(llm, "get_langchain_model", lambda c: _Model())
    monkeypatch.setattr(llm, "_ensure_managed_local_provider_ready", ready)
    monkeypatch.setattr(llm, "_enforce_local_only_provider", lambda *a, **k: None)
    monkeypatch.setattr(llm, "_resilient", once)
    prompt = f"Read the page. ({next(_unique)})"
    return sent, asyncio.run(llm.vision(images, prompt, config))


def test_a_gemini_card_asks_for_high_media_resolution():
    for provider, model in (("openrouter", "google/gemini-3-flash-preview"), ("google", "gemini-3-pro")):
        assert image_part("data:x", provider, model)["image_url"]["media_resolution"] == "high"
    assert "media_resolution" not in image_part("data:x", "openrouter", "anthropic/claude-x")["image_url"]
    assert "media_resolution" not in image_part("data:x", "anthropic", "claude-x")["image_url"]


def test_the_request_to_a_gemini_card_carries_it(monkeypatch):
    config = LLMConfig(provider="openrouter", model="google/gemini-3-flash-preview", api_key="k")
    sent, _ = _call(monkeypatch, config, [_uri(400, 300)], [_answer("some text here")])
    parts = [p for p in sent[0].content if p.get("type") == "image_url"]
    assert parts[0]["image_url"]["media_resolution"] == "high"


def test_a_page_taller_than_one_budget_is_read_in_bands(monkeypatch):
    config = LLMConfig(provider="openrouter", model="google/gemini-3-flash-preview", api_key="k")
    sent, text = _call(monkeypatch, config, [_uri(1000, vision_call.TILE_EDGE * 2 + 100)],
                       [_answer("top"), _answer("middle"), _answer("bottom")])
    assert len(sent) == 3 and all(sum(p.get("type") == "image_url" for p in m.content) == 1 for m in sent)
    assert str(text) == "top\nmiddle\nbottom"


def test_the_tokens_in_ride_with_the_answer(monkeypatch):
    config = LLMConfig(provider="openrouter", model="google/gemini-3-flash-preview", api_key="k")
    _, text = _call(monkeypatch, config, [_uri(400, 300)], [_answer("some text here", tokens_in=1234)])
    assert text.input_tokens == 1234 and text.image_size == (400, 300)


def test_a_tiny_answer_from_a_thumbnail_is_unread_with_its_reason(monkeypatch):
    config = LLMConfig(provider="openrouter", model="google/gemini-3-flash-preview", api_key="k")
    with pytest.raises(vision_call.PageUnreadError) as caught:
        _call(monkeypatch, config, [_uri(2000, 1500)], [_answer("a", tokens_in=560, out=1)])
    assert "560" in str(caught.value) and "2000x1500" in str(caught.value) and "too small" in str(caught.value)


def test_a_tiny_answer_from_a_small_page_is_left_alone(monkeypatch):
    config = LLMConfig(provider="openrouter", model="google/gemini-3-flash-preview", api_key="k")
    _, text = _call(monkeypatch, config, [_uri(300, 200)], [_answer("a", tokens_in=300, out=1)])
    assert str(text) == "a"


def test_a_short_answer_at_the_full_high_cost_is_a_real_blank_page_not_a_thumbnail(monkeypatch):
    config = LLMConfig(provider="openrouter", model="google/gemini-3-flash-preview", api_key="k")
    _, text = _call(monkeypatch, config, [_uri(2000, 1500)], [_answer("x", tokens_in=1300, out=1)])
    assert str(text) == "x"


def test_a_provider_that_is_not_gemini_is_not_judged_by_its_token_count(monkeypatch):
    config = LLMConfig(provider="openrouter", model="anthropic/claude-x", api_key="k")
    _, text = _call(monkeypatch, config, [_uri(2000, 1500)], [_answer("x", tokens_in=300, out=1)])
    assert str(text) == "x"


def test_a_page_read_in_bands_is_not_read_again_on_a_second_run(monkeypatch):
    config = LLMConfig(provider="openrouter", model="google/gemini-3-flash-preview", api_key="k")
    page = [_uri(1000, vision_call.TILE_EDGE * 2 + 100)]
    _call(monkeypatch, config, [_uri(400, 300)], [_answer("warm up")])  # installs the fakes
    answers = [_answer("top"), _answer("middle"), _answer("bottom")]
    calls = []

    class _Model:
        async def ainvoke(self, messages):
            calls.append(messages[0])
            return answers.pop(0)

    monkeypatch.setattr(llm, "get_langchain_model", lambda c: _Model())
    prompt = f"Read the tall page. ({next(_unique)})"
    first = asyncio.run(llm.vision(page, prompt, config))
    second = asyncio.run(llm.vision(page, prompt, config))
    assert len(calls) == 3
    assert str(second) == str(first) == "top\nmiddle\nbottom"
