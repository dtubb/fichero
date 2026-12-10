"""The instructions every page shares are a cacheable prefix; the page's own part is never marked (#7336).

Spec: docs/contributor_manual/specs/source/recipes-run.md `recipes-run.speed.cloud-prompt-cached`.
"""
from __future__ import annotations

import asyncio

import pytest

from fichero_server import llm
from fichero_server.llm import cloud_pages
from fichero_server.llm import LLMConfig

SHARED = "Transcribe the page exactly. " * 3
PAGE = "\n\nContext of this page: line 4 reads 'anno domini'."


class _Model:
    def __init__(self):
        self.sent = None

    async def ainvoke(self, messages):
        self.sent = messages[0].content
        from langchain_core.messages import AIMessage

        return AIMessage(content="text")


def _run(provider: str, prefix: str | None, prompt: str):
    model = _Model()

    async def go():
        async def ready(*a, **k):
            return None

        orig = (llm.get_langchain_model, llm._ensure_managed_local_provider_ready, llm._enforce_local_only_provider)
        llm._enforce_local_only_provider = lambda *a, **k: None  # the egress gate is not what is tested
        llm.get_langchain_model = lambda cfg: model
        llm._ensure_managed_local_provider_ready = ready
        try:
            token = cloud_pages.shared_prefix.set(prefix)
            try:
                cfg = LLMConfig(provider=provider, model="m", api_key="k")
                return await llm.vision(["data:image/png;base64,AAAA"], prompt, cfg)
            finally:
                cloud_pages.shared_prefix.reset(token)
        finally:
            llm.get_langchain_model, llm._ensure_managed_local_provider_ready, llm._enforce_local_only_provider = orig

    asyncio.run(go())
    return model.sent


@pytest.mark.parametrize("provider", ["anthropic", "openrouter"])
def test_the_marker_is_on_the_shared_prefix_and_never_on_the_pages_own_part(provider):
    blocks = _run(provider, SHARED, SHARED + PAGE + f" {provider}")
    assert blocks[0] == {"type": "text", "text": SHARED, "cache_control": {"type": "ephemeral"}}
    assert blocks[1] == {"type": "text", "text": PAGE + f" {provider}"}
    assert [b["type"] for b in blocks[2:]] == ["image_url"]
    assert sum("cache_control" in b for b in blocks) == 1


def test_a_provider_that_caches_by_itself_gets_no_marker():
    blocks = _run("google", SHARED, SHARED + PAGE)
    assert blocks[0] == {"type": "text", "text": SHARED + PAGE}
    assert not any("cache_control" in b for b in blocks)


def test_a_prompt_that_does_not_start_with_the_prefix_is_sent_unmarked():
    blocks = _run("anthropic", SHARED, "another question")
    assert not any("cache_control" in b for b in blocks)
