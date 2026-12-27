"""engine.loop-never-blocks (#8436): no request handler holds the event loop for more than a second;
blocking database and file work runs in a thread. A chat that records its usage and saves its conversation
with a slow (2 s) database must not hold up a health request made while it runs.
Do not loosen the bound to make it pass."""
from __future__ import annotations

import asyncio
import time

import httpx

from fichero_server.models import Conversation
from tests.signed_in import signed_in_client
from tests.unit.api.test_chat_context_is_the_matched_passage import _FakeLLM
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401

SLOW = 2.0
DELAY = [0.0]  # the stubs' sleep: nothing while the chat warms up, SLOW while it is timed


async def worst_health_wait(c, running: asyncio.Task) -> float:
    """Ask /api/health every 50 ms while `running` is under way; the longest a probe waited past its own 50 ms.
    A handler that holds the loop makes the probe's sleep wake late, whenever in the request that happens."""
    worst = 0.0
    while not running.done():
        began = time.perf_counter()
        await asyncio.sleep(0.05)
        health = await c.get("/api/health")
        assert health.status_code == 200
        worst = max(worst, time.perf_counter() - began - 0.05)
    return worst


def _health_during(harness, post_json: dict, owner) -> tuple[int, float]:  # noqa: F811
    session = signed_in_client(harness, owner)
    library = {**harness.lib_header, **session.headers}

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=harness.app), base_url="http://test") as c:
            assert (await c.get("/api/health")).status_code == 200  # the first answer reads versions once
            assert (await c.post("/api/chat", json=post_json, headers=library, timeout=60)).status_code == 200  # first use imports lazily
            DELAY[0] = SLOW
            chat = asyncio.create_task(c.post("/api/chat", json=post_json, headers=library, timeout=30))
            worst = await worst_health_wait(c, chat)
            return (await chat).status_code, worst

    return asyncio.run(run())


def test_a_slow_usage_record_and_conversation_save_do_not_hold_the_loop(harness, db, monkeypatch):  # noqa: F811
    monkeypatch.setattr("fichero_server.api.routes.system.chat._get_langchain_llm", lambda *_a, **_k: _FakeLLM())
    _slept: list = []
    monkeypatch.setattr("fichero_server.llm.record_call_usage", lambda *_a, **_k: _slept.append(time.sleep(DELAY[0])))
    real_save = type(db).save

    def slow_save(self, obj, *a, **k):
        if isinstance(obj, Conversation):
            _slept.append(time.sleep(DELAY[0]))
        return real_save(self, obj, *a, **k)

    monkeypatch.setattr(type(db), "save", slow_save)
    owner = _multiuser_on(harness, monkeypatch)["owner"]
    status, took = _health_during(harness, {"message": "Hello?", "provider": "openai", "model": "gpt-4o-mini"}, owner)
    assert status == 200
    assert len(_slept) == 4, "the usage record and the conversation save were reached by the warm-up and by the timed chat"
    assert took < 0.5, f"health waited {took:.2f}s behind a chat"
