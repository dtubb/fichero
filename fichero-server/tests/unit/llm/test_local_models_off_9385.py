"""#9385: a per-machine setting turns local models off. While it is off, a local model request is refused with the
reason and the cloud offered, and no local model server starts."""
from __future__ import annotations

import pytest

from fichero_server import llm
from fichero_server.llm import LLMConfig, LocalModelUnavailableError
from tests.unit.llm.test_local_model_choice import _Process, mac  # noqa: F401 - the fake Mac fixture


@pytest.mark.asyncio
async def test_a_local_model_request_is_refused_with_the_cloud_offered_when_local_models_are_off(mac, monkeypatch):  # noqa: F811
    mac.install("Qwen2.5-VL-3B")
    mac.app.set_setting("local_models_enabled", "off")
    started: list[int] = []

    async def no_start(self) -> None:
        started.append(1)

    monkeypatch.setattr(_Process, "start", no_start)

    with pytest.raises(LocalModelUnavailableError) as refusal:
        await llm._ensure_managed_local_provider_ready(LLMConfig(provider="omlx", model="Qwen2.5-VL-3B"), capability="vision")

    said = str(refusal.value)
    assert "turned off" in said and "cloud" in said, said
    assert started == [], "a local model server started while local models were off"


@pytest.mark.asyncio
async def test_local_models_are_on_when_the_setting_is_unset_or_on(mac, monkeypatch):  # noqa: F811
    mac.install("Qwen2.5-VL-3B")
    mac.app.set_setting("local_models_enabled", "on")
    started: list[int] = []

    async def fake_start(self) -> None:
        started.append(1)
        self.running, self.pid = True, 4343

    monkeypatch.setattr(_Process, "start", fake_start)

    await llm._ensure_managed_local_provider_ready(LLMConfig(provider="omlx", model="Qwen2.5-VL-3B"), capability="vision")

    assert started == [1]
