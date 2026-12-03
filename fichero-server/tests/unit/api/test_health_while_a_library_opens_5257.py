"""/api/health answers while a library's first open is in progress (#5257,
`engine.adopting-a-live-engine-is-instant`)."""
from __future__ import annotations

from fichero_server.db import db_manager
from tests.signed_in import signed_in_client
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401


def test_health_answers_while_a_library_is_being_opened_for_the_first_time(harness, monkeypatch) -> None:  # noqa: F811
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
        return real_open(path, *args, **kwargs)

    owner = signed_in_client(harness, _multiuser_on(harness, monkeypatch)["owner"]).headers
    real_open = db_manager.get_database
    monkeypatch.setattr(db_manager, "get_database", slow_open)

    async def go() -> tuple[int, float, int]:
        transport = httpx.ASGITransport(app=harness.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://engine", headers=owner) as client:
            assert (await client.get("/api/health")).status_code == 200  # the first answer reads versions once
            first_open = asyncio.create_task(
                client.get("/api/annotations", headers=harness.lib_header)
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
    assert open_status == 200
