"""The levels of Normalise and Translate come from one request per page, not one request per level (#7336).

Spec: docs/contributor_manual/specs/source/recipes-run.md `recipes-run.speed.one-call-many-outputs`. A fake provider
counts the requests; no network, no key.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from fichero_server import llm
from fichero_server.llm import LLMConfig, cloud_pages
from fichero_server.recipes import start

TAIL = start._LEVEL_TAIL
LEVELS = ["expanded", "regularised", "modernised"]
TOGETHER = [{"key": k, "prompt": start.LEVEL_PROMPTS[k] + TAIL} for k in LEVELS]
IMAGE = "data:image/png;base64,AAAA"


class _Model:
    def __init__(self, answer):
        self.answer = answer
        self.sent = []

    async def ainvoke(self, messages):
        from langchain_core.messages import AIMessage

        self.sent.append(messages[0].content)
        return AIMessage(content=self.answer)


@pytest.fixture
def provider(monkeypatch):
    cloud_pages.reset_memo()
    monkeypatch.setattr(llm, "_LLM_RESULT_CACHE", {})
    box = {"model": _Model(json.dumps({k: f"text at {k}" for k in LEVELS}))}

    async def ready(*a, **k):
        return None

    monkeypatch.setattr(llm, "get_langchain_model", lambda cfg: box["model"])
    monkeypatch.setattr(llm, "_ensure_managed_local_provider_ready", ready)
    monkeypatch.setattr(llm, "_enforce_local_only_provider", lambda *a, **k: None)
    monkeypatch.setattr(llm, "_runs_on_this_mac", lambda cfg: False)
    return box


def _read(level_prompt: str, page: str = "page 1", together=TOGETHER, images=(IMAGE,)) -> str:
    cfg = LLMConfig(provider="anthropic", model="m", api_key="k")
    prefix = f"Shared rules. {level_prompt}"

    async def go():
        t1, t2 = cloud_pages.together.set(together), cloud_pages.shared_prefix.set(prefix)
        try:
            return await llm.vision(list(images), f"{prefix}\n\n{page}", cfg)
        finally:
            cloud_pages.together.reset(t1)
            cloud_pages.shared_prefix.reset(t2)

    return asyncio.run(go())


def test_every_level_of_a_page_comes_from_one_request_and_each_run_gets_its_own_text(provider):
    got = {k: _read(start.LEVEL_PROMPTS[k] + TAIL) for k in LEVELS}
    assert got == {k: f"text at {k}" for k in LEVELS}
    assert len(provider["model"].sent) == 1
    asked = provider["model"].sent[0][0]["text"]  # the one request names every level
    assert all(k in asked and start.LEVEL_PROMPTS[k] in asked for k in LEVELS)
    assert provider["model"].sent[0][0]["cache_control"] == {"type": "ephemeral"}  # and its shared part is cacheable


def test_a_different_page_is_its_own_request(provider):
    _read(start.LEVEL_PROMPTS["expanded"] + TAIL, page="page 1")
    _read(start.LEVEL_PROMPTS["expanded"] + TAIL, page="page 2")
    assert len(provider["model"].sent) == 2


def test_an_answer_without_a_level_fails_that_page_and_says_which(provider):
    provider["model"].answer = json.dumps({"expanded": "x", "regularised": "y"})
    with pytest.raises(ValueError, match="modernised"):
        _read(start.LEVEL_PROMPTS["expanded"] + TAIL)


def test_an_answer_that_is_not_json_fails_that_page(provider):
    provider["model"].answer = "Here are the readings: ..."
    with pytest.raises(ValueError, match="JSON"):
        _read(start.LEVEL_PROMPTS["expanded"] + TAIL)


def test_one_run_alone_asks_for_its_own_text(provider):
    provider["model"].answer = "just the text"
    assert _read(start.LEVEL_PROMPTS["expanded"] + TAIL, together=None) == "just the text"
    assert len(provider["model"].sent) == 1


def test_the_plan_gives_every_level_run_the_whole_group():
    """Only the independent levels are asked together: a translation reads the corrected level before it (#8187)."""
    runs = start.together_for(["expanded", "regularised", "translation:en"])
    assert [r["key"] for r in runs] == ["expanded", "regularised"]
    assert start.together_for(["regularised"]) is None  # one level is a plain run


def test_a_bad_answer_is_not_kept_so_the_retry_asks_again(provider):
    provider["model"].answer = "not json"
    with pytest.raises(ValueError):
        _read(start.LEVEL_PROMPTS["expanded"] + TAIL)
    provider["model"].answer = json.dumps({k: f"text at {k}" for k in LEVELS})
    assert _read(start.LEVEL_PROMPTS["expanded"] + TAIL) == "text at expanded"
    assert len(provider["model"].sent) == 2


def test_the_memo_keeps_a_digest_of_the_page_never_its_image(provider):
    big = "data:image/png;base64," + "A" * 100_000
    _read(start.LEVEL_PROMPTS["expanded"] + TAIL, images=(big,))
    assert cloud_pages._MEMO and all(isinstance(k, str) and len(k) < 200 for k in cloud_pages._MEMO)


def test_two_targets_over_500_pages_ask_the_cloud_500_times():
    """The memo holds every page of a 500-page batch for the whole run (#8220); it is no 256-entry FIFO."""
    cloud_pages.reset_memo()
    asked: list[str] = []

    async def ask(combined: str) -> str:
        asked.append(combined)
        return json.dumps({k: f"text at {k}" for k in LEVELS})

    async def go():
        for level in LEVELS[:2]:  # one card per target, one after another
            for page in range(500):
                t = cloud_pages.together.set(TOGETHER)
                try:
                    got = await cloud_pages.read_together(ask, start.LEVEL_PROMPTS[level] + TAIL + f"\n\npage {page}", lambda rest: rest)
                finally:
                    cloud_pages.together.reset(t)
                assert got == f"text at {level}"

    asyncio.run(go())
    assert len(asked) == 500
