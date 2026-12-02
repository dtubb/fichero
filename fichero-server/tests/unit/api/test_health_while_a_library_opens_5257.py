"""/api/health answers while a library's first open is in progress (#5257,
`engine.adopting-a-live-engine-is-instant`)."""
from __future__ import annotations

from fichero_server.api.auth import initialize_token
from fichero_server.api.main import app
from fichero_server.db import db_manager
from fichero_server.db.manager import LibraryNotFoundError


def test_health_answers_while_a_library_is_being_opened_for_the_first_time(monkeypatch) -> None:
    """#5257: a library's first open (connect, migrations) took ~6 s on the event loop, and the app's
    readiness probe waited behind it. The open runs in the thread pool: health answers while it is going."""
    import asyncio
    import threading
    import time

    import httpx

    opening = threading.Event()
    release = threading.Event()

    def slow_open(path, *args, **kwargs):
        opening.set()
        release.wait(timeout=5)
        raise LibraryNotFoundError(f"no library at {path}")

    monkeypatch.setattr(db_manager, "get_database", slow_open)
    token = f"Bearer {initialize_token()}"

    async def go() -> tuple[int, float, int]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://engine", headers={"Authorization": token}) as client:
            assert (await client.get("/api/health")).status_code == 200  # the first answer reads versions once
            first_open = asyncio.create_task(
                client.get("/api/annotations", headers={"X-Fichero-Library-Path": "/tmp/slow-open-5257/Slow.fichero"})
            )
            started = time.monotonic()  # before the open starts: an open on the loop holds this very coroutine
            while not opening.is_set() and time.monotonic() - started < 3:
                await asyncio.sleep(0.01)
            health = await client.get("/api/health")
            took = time.monotonic() - started
            assert opening.is_set() and not release.is_set(), "the open was not in progress when health answered"
            release.set()
            return health.status_code, took, (await first_open).status_code

    health_status, took, open_status = asyncio.run(go())
    assert health_status == 200
    assert took < 2.0, f"health waited {took:.1f} s behind a library open"
    assert open_status == 404
