"""#9373: one model server per engine. A run asking for another local model must not stop the server while another run's read
is still using it: the switch waits for those reads, and is refused with a reason when they do not end in time."""
from __future__ import annotations

import pytest

from fichero_server import llm
from fichero_server.api.routes.ai import local_inference as routes
from fichero_server.llm import LLMConfig, LocalModelUnavailableError
from fichero_server.llm import local_inference
from tests.unit.llm.test_local_model_choice import _served, mac  # noqa: F401 - the fake Mac fixture


@pytest.fixture
def reads(monkeypatch):
    """Another run's read on the served model: `busy` polls of it still in flight, then none."""
    monkeypatch.setattr(routes, "_RELEASE_LOOK_AGAIN_SECONDS", 0.001)
    state = {"busy": 0}

    def in_flight() -> int:
        if state["busy"] > 0:
            state["busy"] -= 1
            return 1
        return 0

    monkeypatch.setattr(local_inference, "reads_in_flight", in_flight)
    return state


@pytest.mark.asyncio
async def test_a_switch_stops_the_served_model_only_after_the_reads_on_it_end(mac, reads):  # noqa: F811
    """Reproduces #9373: the 8B was stopped while another run still read from it ('model was switched')."""
    mac.install("Qwen2.5-VL-3B", "mlx-community/Qwen3-VL-8B")
    eight = mac.loaded("mlx-community/Qwen3-VL-8B")
    busy_at_stop: list[int] = []
    stop = eight.process.stop

    async def watched_stop() -> None:
        busy_at_stop.append(reads["busy"])
        await stop()

    eight.process.stop = watched_stop
    reads["busy"] = 2

    await llm._ensure_managed_local_provider_ready(LLMConfig(provider="omlx", model="Qwen2.5-VL-3B"), capability="vision")

    assert busy_at_stop == [0], "the 8B was stopped while a read was still using it"
    assert _served() == "Qwen2.5-VL-3B"


@pytest.mark.asyncio
async def test_a_switch_refused_with_a_reason_when_the_reads_never_end(mac, reads, monkeypatch):  # noqa: F811
    """The other run keeps its model: past the limit the switch is refused, naming the model and the reads, and the server keeps running."""
    monkeypatch.setattr(routes, "SERVED_RELEASE_WAIT_SECONDS", 0.01)
    mac.install("Qwen2.5-VL-3B", "mlx-community/Qwen3-VL-8B")
    eight = mac.loaded("mlx-community/Qwen3-VL-8B")
    reads["busy"] = 10**9

    with pytest.raises(LocalModelUnavailableError) as refusal:
        await llm._ensure_managed_local_provider_ready(LLMConfig(provider="omlx", model="Qwen2.5-VL-3B"), capability="vision")

    said = str(refusal.value)
    assert "Qwen3-VL-8B" in said and "still" in said and "reading" in said, said
    assert eight.process.stops == 0 and eight.process.is_running()
    assert not local_inference.release_pending(), "the release ends even when the switch is refused"
