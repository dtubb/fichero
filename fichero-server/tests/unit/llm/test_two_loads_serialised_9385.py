"""#9385: two load requests for different local models never load at once. Two MLX models in memory beside each other
reset a 24 GB Mac; the readiness check of a served-model call runs one at a time, so the second waits for the first's start."""
from __future__ import annotations

import asyncio

import pytest

from fichero_server import llm
from fichero_server.llm import LLMConfig
from tests.unit.llm.test_local_model_choice import _Process, mac  # noqa: F401 - the fake Mac fixture


@pytest.mark.asyncio
async def test_two_load_requests_for_different_models_never_load_at_once(mac, monkeypatch):  # noqa: F811
    mac.ram(24)  # the 8B's vision path needs 24 GB (its card); on less it is refused, not loaded
    mac.install("Qwen2.5-VL-3B", "mlx-community/Qwen3-VL-8B")
    starting: list[object] = []
    most_at_once: list[int] = []

    async def slow_start(self) -> None:
        starting.append(self)
        most_at_once.append(len(starting))
        for _ in range(20):  # let the other request run while this start is in progress
            await asyncio.sleep(0)  # poll: ok - zero-delay yield to the loop, no wall-clock wait
        self.running, self.pid = True, 4343
        starting.remove(self)

    monkeypatch.setattr(_Process, "start", slow_start)
    three = LLMConfig(provider="omlx", model="Qwen2.5-VL-3B")
    eight = LLMConfig(provider="omlx", model="mlx-community/Qwen3-VL-8B")

    await asyncio.gather(
        llm._ensure_managed_local_provider_ready(three, capability="vision"),
        llm._ensure_managed_local_provider_ready(eight, capability="vision"),
    )

    assert most_at_once == [1, 1], "two local models were starting at once"
