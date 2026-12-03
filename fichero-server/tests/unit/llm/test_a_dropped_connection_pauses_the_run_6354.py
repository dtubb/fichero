"""A dropped connection PAUSES the run with its cause and Continue goes on; it never fails the run (#6354, `runner.kinds.one-table`,
`runner.pause.one-path`; manager ruling 2026-11-30: network is a pausing kind, the owner's 2026-11-21 rule: interrupted runs are held)."""
from __future__ import annotations

import asyncio

import pytest

from fichero_server.execution.cancellation import clear_pause, pause_requested
from fichero_server.llm import retry
from fichero_server.workflows import circuit_breaker as cb
from fichero_server.workflows.node_context import set_current_node


class ConnectError(Exception):
    """A provider unreachable: no status, a connection error by name."""


class _Config:
    provider = "openrouter"
    model = "stub"


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    for name in ("_DEAD", "_SPENT", "_SLOWED", "_PAUSED_FOR_RATE_LIMIT", "_PAUSED_FOR_NETWORK"):
        monkeypatch.setattr(retry, name, {}, raising=False)
    monkeypatch.setattr(cb, "compute_backoff_delay", lambda *a, **k: 0.0)
    import fichero_server.llm as llm
    monkeypatch.setattr(llm, "_runs_on_this_mac", lambda config: False)
    yield
    clear_pause("run-net")


def test_a_provider_that_cannot_be_reached_pauses_the_run_with_the_network_cause():
    async def call():
        raise ConnectError("connection refused")

    async def go():
        set_current_node("read", run_id="run-net")
        for _ in range(cb.DEFAULT_BREAKER_THRESHOLD):
            with pytest.raises(ConnectError):
                await retry.resilient(call, _Config())

    asyncio.run(go())
    assert pause_requested("run-net"), "the run is asked to pause, not left to fail page after page"
    assert retry.paused_for_network(["run-net"])["provider"] == "openrouter"

    from fichero_server.llm.failure import network_pause_failure
    failure = network_pause_failure(retry.paused_for_network(["run-net"]), step="Read")
    assert failure.kind == "network" and failure.pauses and "resume" in [a.kind for a in failure.actions]
    assert "paused" in failure.words.lower()

    retry.forget_provider_pause("run-net")
    assert retry.paused_for_network(["run-net"]) is None, "Continue forgets the pause"


def test_a_server_error_is_not_a_network_pause():
    class Boom(Exception):
        status_code = 503

    async def call():
        raise Boom("503 service unavailable")

    async def go():
        set_current_node("read", run_id="run-net")
        for _ in range(cb.DEFAULT_BREAKER_THRESHOLD):
            with pytest.raises(Boom):
                await retry.resilient(call, _Config())

    asyncio.run(go())
    assert retry.paused_for_network(["run-net"]) is None


def test_continue_after_a_network_pause_probes_the_provider_again():
    calls = []

    async def down():
        raise ConnectError("connection refused")

    async def up():
        calls.append(1)
        return "ok"

    async def go():
        set_current_node("read", run_id="run-net")
        for _ in range(cb.DEFAULT_BREAKER_THRESHOLD):
            with pytest.raises(ConnectError):
                await retry.resilient(down, _Config())
        assert retry.dead_marks()["openrouter"][0] == "network"
        retry.forget_provider_pause("run-net")
        return await retry.resilient(up, _Config())

    assert asyncio.run(go()) == "ok" and calls, "Continue reaches the provider instead of failing fast"


def test_a_5xx_in_the_text_is_not_a_dropped_connection():
    assert not retry._dropped(ConnectError("502 Bad Gateway: connection reset"))
    assert retry._dropped(ConnectError("connection refused"))
