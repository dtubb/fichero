"""engine.loop-never-blocks (#8436): no request handler holds the event loop for more than a second;
blocking database and file work runs in a thread. A chat that records its usage and saves its conversation
with a slow (2 s) database must not hold up a health request made while it runs.
Do not loosen the bound to make it pass."""
from __future__ import annotations

import asyncio
import time

import httpx

from fichero_server.api.auth import initialize_token

from fichero_server.models import Conversation
from tests.unit.api.test_chat_context_is_the_matched_passage import _FakeLLM

SLOW = 2.0


def _health_during(client, post_json: dict) -> tuple[int, float]:
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=client.app), base_url="http://test",
                                     headers={"Authorization": f"Bearer {initialize_token()}"}) as c:
            library = dict(client.headers)
            assert (await c.get("/api/health")).status_code == 200  # the first answer reads versions once
            chat = asyncio.create_task(c.post("/api/chat", json=post_json, headers=library, timeout=30))
            await asyncio.sleep(0.3)  # the chat is under way
            started = time.perf_counter()
            health = await c.get("/api/health")
            took = time.perf_counter() - started
            r = await chat
            return r.status_code, health.status_code, took

    chat_status, health_status, took = asyncio.run(run())
    assert health_status == 200
    return chat_status, took


def test_a_slow_usage_record_and_conversation_save_do_not_hold_the_loop(client, db, monkeypatch):
    monkeypatch.setattr("fichero_server.api.routes.system.chat._get_langchain_llm", lambda *_a, **_k: _FakeLLM())
    monkeypatch.setattr("fichero_server.llm.record_call_usage", lambda *_a, **_k: time.sleep(SLOW))
    real_save = type(db).save

    def slow_save(self, obj, *a, **k):
        if isinstance(obj, Conversation):
            time.sleep(SLOW)
        return real_save(self, obj, *a, **k)

    monkeypatch.setattr(type(db), "save", slow_save)
    status, took = _health_during(client, {"message": "Hello?", "provider": "openai", "model": "gpt-4o-mini"})
    assert status == 200
    assert took < 0.5, f"health waited {took:.2f}s behind a chat"
