"""A cloud step has 8 pages in flight per provider; a 429 or 529 lowers that and every page still finishes (#7336).

Spec: docs/contributor_manual/specs/source/recipes-run.md `recipes-run.speed.cloud-in-flight`. A fake provider stands in
for the cloud: no network, no key.
"""
from __future__ import annotations

import asyncio

import pytest

from fichero_server.execution import jobs
from fichero_server.workflows import circuit_breaker as cb


class _Status(Exception):
    def __init__(self, status: int):
        super().__init__(f"{status}: slow down" if status == 429 else f"{status}: overloaded")
        self.status_code = status


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(cb, "_PROVIDER_SLOTS", {})
    monkeypatch.setattr(cb, "_IN_FLIGHT", {})
    monkeypatch.setattr(cb, "_HELD_UNTIL", {})
    monkeypatch.setattr(cb, "CAP_CUT_SPACING_SECONDS", 0.0)


def test_the_default_is_eight_pages_in_flight_per_provider_and_the_network_lane_is_as_wide():
    assert cb.PROVIDER_CALLS_AT_ONCE == 8
    assert jobs.LANES["network"] == 8


def test_eight_requests_are_in_flight_at_once_against_a_fake_provider():
    seen = {"now": 0, "peak": 0}

    async def page():
        seen["now"] += 1
        seen["peak"] = max(seen["peak"], seen["now"])
        await asyncio.sleep(0.02)
        seen["now"] -= 1
        return "ok"

    async def go():
        breaker = cb.ProviderCircuitBreaker()
        return await asyncio.gather(*(cb.call_with_breaker(page, provider="anthropic", breaker=breaker) for _ in range(30)))

    assert asyncio.run(go()) == ["ok"] * 30
    assert seen["peak"] == 8


@pytest.mark.parametrize("status", [429, 529])
def test_a_429_or_529_lowers_the_number_in_flight_and_every_page_still_finishes(status):
    state = {"now": 0, "limit_hit": 0}

    async def page():
        if state["now"] >= 3:  # the provider's limit: three at once
            state["limit_hit"] += 1
            raise _Status(status)
        state["now"] += 1
        try:
            await asyncio.sleep(0.01)
        finally:
            state["now"] -= 1
        return "ok"

    async def go():
        breaker = cb.ProviderCircuitBreaker()
        return await asyncio.gather(*(cb.call_with_breaker(page, provider="anthropic", breaker=breaker, max_retries=12,
                                                           base_delay=0.002, max_delay=0.01) for _ in range(24)))

    assert asyncio.run(go()) == ["ok"] * 24
    assert state["limit_hit"] > 0
    assert cb.provider_cap("anthropic") < 8, "the number in flight came down"


def test_the_number_in_flight_rises_again_as_the_provider_answers():
    cb._throttled("anthropic")
    assert cb.provider_cap("anthropic") == 4
    for _ in range(cb.ANSWERS_PER_CAP_STEP * 8):
        cb._answered("anthropic")
    assert cb.provider_cap("anthropic") == 8, "never above where it started"


def test_a_burst_of_429s_cuts_the_number_once_not_once_per_answer(monkeypatch):
    monkeypatch.setattr(cb, "CAP_CUT_SPACING_SECONDS", 60.0)
    for _ in range(6):
        cb._throttled("anthropic")
    assert cb.provider_cap("anthropic") == 4
