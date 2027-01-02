"""#9373: a run keeps the local model it loaded until it ends. Another run that asks for a different model waits for that run
(or is refused with the reason while it is still live); it never switches the model under the holding run between its pages."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from fichero_server import llm
from fichero_server.api.routes.ai import local_inference as routes
from fichero_server.execution import jobs
from fichero_server.llm import LLMConfig, LocalModelUnavailableError
from tests.unit.llm.test_local_model_choice import _served, mac  # noqa: F401 - the fake Mac fixture


def _as_run(monkeypatch, run_id: str) -> None:
    """The calling task is the given run's node (`workflows.node_context.get_current_node`)."""
    import fichero_server.workflows.node_context as node_context

    monkeypatch.setattr(node_context, "get_current_node", lambda: SimpleNamespace(run_id=run_id))


@pytest.mark.asyncio
async def test_a_switch_is_refused_while_the_run_holding_the_model_is_still_live(mac, monkeypatch):  # noqa: F811
    """Reproduces #9373: run B switched the 3B run A had loaded, between A's pages (no read in flight at that moment)."""
    mac.ram(24)
    mac.install("Qwen2.5-VL-3B", "mlx-community/Qwen3-VL-8B")
    monkeypatch.setattr(routes, "SERVED_RELEASE_WAIT_SECONDS", 0.01)
    monkeypatch.setattr(jobs, "live_run_ids", lambda: ["run-a"])

    _as_run(monkeypatch, "run-a")
    await llm._ensure_managed_local_provider_ready(LLMConfig(provider="omlx", model="Qwen2.5-VL-3B"), capability="vision")
    holding = routes._MANAGERS[routes.DEFAULT_OMLX_PROFILE_ID]
    _as_run(monkeypatch, "run-b")

    with pytest.raises(LocalModelUnavailableError) as refusal:
        await llm._ensure_managed_local_provider_ready(
            LLMConfig(provider="omlx", model="mlx-community/Qwen3-VL-8B"), capability="vision")

    said = str(refusal.value)
    assert "run-a" in said and "still" in said, said
    assert _served() == "Qwen2.5-VL-3B", "the holding run's model was switched under it"
    assert holding.process.stops == 0 and holding.process.is_running()


@pytest.mark.asyncio
async def test_a_switch_proceeds_once_the_holding_run_has_ended(mac, monkeypatch):  # noqa: F811
    mac.ram(24)
    mac.install("Qwen2.5-VL-3B", "mlx-community/Qwen3-VL-8B")
    live = ["run-a"]
    monkeypatch.setattr(jobs, "live_run_ids", lambda: list(live))

    _as_run(monkeypatch, "run-a")
    await llm._ensure_managed_local_provider_ready(LLMConfig(provider="omlx", model="Qwen2.5-VL-3B"), capability="vision")
    live.clear()  # run A has ended
    _as_run(monkeypatch, "run-b")

    await llm._ensure_managed_local_provider_ready(
        LLMConfig(provider="omlx", model="mlx-community/Qwen3-VL-8B"), capability="vision")

    assert _served() == "mlx-community/Qwen3-VL-8B"


@pytest.mark.asyncio
async def test_the_row_of_the_holding_run_and_of_the_waiting_run_say_so(mac, monkeypatch):  # noqa: F811
    """Activity shows which run holds the local server: the holder's row says it holds it, and a run waiting for it says so
    with the holder's name. Run B waits until run A ends and then gets the server; neither fails."""
    mac.ram(24)
    mac.install("Qwen2.5-VL-3B", "mlx-community/Qwen3-VL-8B")
    monkeypatch.setattr(routes, "_RELEASE_LOOK_AGAIN_SECONDS", 0.001)
    monkeypatch.setattr(routes, "SERVED_RELEASE_WAIT_SECONDS", 5)
    polls = {"n": 0}

    def live() -> list[str]:
        polls["n"] += 1
        return ["run-a"] if polls["n"] <= 3 else []

    notes: list[str] = []
    monkeypatch.setattr(jobs, "live_run_ids", live)
    monkeypatch.setattr(jobs, "note_call_reason", lambda reason: notes.append(reason))

    _as_run(monkeypatch, "run-a")
    await llm._ensure_managed_local_provider_ready(LLMConfig(provider="omlx", model="Qwen2.5-VL-3B"), capability="vision")
    _as_run(monkeypatch, "run-b")
    await llm._ensure_managed_local_provider_ready(
        LLMConfig(provider="omlx", model="mlx-community/Qwen3-VL-8B"), capability="vision")

    assert "Holds the local model server (Qwen2.5-VL-3B)" in notes, notes
    assert any(n.startswith("Waiting for the local model server") and "run-a" in n for n in notes), notes
    assert _served() == "mlx-community/Qwen3-VL-8B"
