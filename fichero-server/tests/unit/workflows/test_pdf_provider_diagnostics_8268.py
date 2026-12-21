"""#8268: an empty or declined page keeps the sanitized provider diagnostics (OpenRouter's native finish reason, the upstream
provider, the model, the page, the image's size and bytes) and never the image or the transcript. Generated image, mocked metadata."""
from __future__ import annotations

import asyncio
import base64
import io
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from fichero_server import llm
from fichero_server.llm import LLMConfig
from fichero_server.llm.read_guard import ModelText
from tests.unit.workflows.test_review_step_precise_errors_8113 import _read


def _png_uri() -> tuple[str, int]:
    out = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(out, format="PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode(), len(out.getvalue())


def test_the_openrouter_metadata_rides_the_answer(monkeypatch):
    meta = {"finish_reason": "stop", "native_finish_reason": "content_filter", "provider": "Anthropic",
            "model_name": "anthropic/claude-sonnet", "secret": "do not carry"}
    answer = SimpleNamespace(content="", usage_metadata=None, response_metadata=meta)

    class Model:
        async def ainvoke(self, _messages):
            return answer

    async def _ready(*a, **k):
        return None

    monkeypatch.setattr(llm, "get_langchain_model", lambda _config: Model())
    monkeypatch.setattr(llm, "_ensure_managed_local_provider_ready", _ready)
    got = asyncio.run(llm.vision(images=["data:image/png;base64,AAAA"], prompt="p",
                                 config=LLMConfig(provider="openrouter", model="m", max_tokens=64)))
    assert got.diagnostics == {"native_finish_reason": "content_filter", "upstream_provider": "Anthropic",
                               "model": "anthropic/claude-sonnet"}


@pytest.mark.asyncio
async def test_a_failed_page_names_the_diagnostics_and_not_the_image(tmp_path, test_package, db):
    uri, size = _png_uri()
    said = {"native_finish_reason": "content_filter", "upstream_provider": "Anthropic", "model": "anthropic/claude-sonnet"}
    vision = AsyncMock(return_value=ModelText("", "stop", said))
    result, _ = await _read(tmp_path, vision, test_package, db, image_uri=uri)
    error = result["error"]
    for part in ("native finish reason: content_filter", "upstream provider: Anthropic", "page.png", "40x30", f"{size} bytes"):
        assert part in error, error
    assert uri.split(",", 1)[1][:40] not in error
