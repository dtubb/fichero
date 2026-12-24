"""engine.loop-never-blocks (#8436): planning Start reads every page; with 200 pages a health request made while the
plan runs still answers at once. Do not loosen the bound to make it pass."""
from __future__ import annotations

import asyncio
import time

import httpx

from fichero_server.api.main import app
from fichero_server.models import DocType, Document, FileType

SLOW = 2.0


def test_planning_start_on_200_pages_does_not_hold_the_loop(client, db, monkeypatch):
    for n in range(200):
        db.save(Document(name=f"p{n}.png", doc_type=DocType.file, file_type=FileType.image, path=f"/nowhere/p{n}.png"))
    from fichero_server.api.routes.system import recipes

    real = recipes._start_plan

    def slow_plan(*a, **k):
        time.sleep(SLOW)  # the plan's page reads and the database's gate
        return real(*a, **k)

    monkeypatch.setattr(recipes, "_start_plan", slow_plan)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test",
                                     headers=dict(client.headers)) as c:
            plan = asyncio.create_task(c.get("/api/recipes/project/start", timeout=60))
            await asyncio.sleep(0.3)
            started = time.perf_counter()
            health = await c.get("/api/health")
            took = time.perf_counter() - started
            await plan
            return health.status_code, took

    status, took = asyncio.run(run())
    assert status == 200
    assert took < 0.5, f"health waited {took:.2f}s behind the plan"
