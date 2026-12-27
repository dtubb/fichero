"""#6355: the note routes run their synchronous action off the event loop.

``POST /api/notes`` called ``registry.invoke`` straight from an ``async def``, so one slow
create held the event loop: the change stream, health checks and every other client waited
until it returned. The same held for ``PATCH`` and ``DELETE`` on a note. The action runs on a
worker thread now (the handlers are plain ``def``, which FastAPI runs in its threadpool).
"""

from __future__ import annotations

import asyncio

from fichero_server.actions import registry


def test_note_create_patch_delete_run_the_action_off_the_event_loop(client, monkeypatch):
    real = registry.invoke
    on_loop: list[bool] = []

    def spy(*args, **kwargs):
        try:
            asyncio.get_running_loop()
            on_loop.append(True)
        except RuntimeError:
            on_loop.append(False)
        return real(*args, **kwargs)

    monkeypatch.setattr(registry, "invoke", spy)

    created = client.post("/api/notes", json={"title": "Off the loop", "body": "body"})
    assert created.status_code == 200, created.text
    note_id = created.json()["id"]

    patched = client.patch(f"/api/notes/{note_id}", json={"title": "Still off the loop"})
    assert patched.status_code == 200, patched.text

    deleted = client.delete(f"/api/notes/{note_id}")
    assert deleted.status_code == 204, deleted.text

    assert on_loop, "the note routes never reached registry.invoke"
    assert not any(on_loop), f"an action ran on the event loop: {on_loop}"
