"""#7117: a thumbnail request never waits on a run. While a document's thumbnail is being made (a recipe run or a refresh
holds its lock) and the current revision has none, the last good thumbnail is served at once; with none at all the request
is shed as `not_generated_yet`, not queued."""

from __future__ import annotations

import os
import time

from PIL import Image

from fichero_server.db import storage as storage_module
from fichero_server.models import DocType, Document, FileType

HEALTH_BUDGET_SECONDS = 1.0


def _page(db, tmp_path) -> tuple[Document, object]:
    path = tmp_path / "folio.jpg"
    Image.new("RGB", (64, 48), (200, 180, 150)).save(path)
    doc = Document(name="Folio 1", doc_type=DocType.page, file_type=FileType.image, path=str(path))
    db.save(doc)
    return doc, path


def _held(doc_id: str):
    """A long run holding the document's thumbnail lock until released."""
    lock = storage_module._thumbnail_lock(doc_id)
    lock.acquire()
    return lock


def test_a_thumbnail_asked_during_a_long_run_serves_the_last_good_one_within_the_budget(client, db, tmp_path):
    doc, path = _page(db, tmp_path)
    first = client.get(f"/api/storage/thumbnail/{doc.id}")
    assert first.status_code == 200
    now = time.time_ns()
    os.utime(path, ns=(now + 5_000_000_000, now + 5_000_000_000))  # the source moved: the current revision has no thumbnail
    lock = _held(doc.id)
    try:
        started = time.monotonic()
        during = client.get(f"/api/storage/thumbnail/{doc.id}")
        elapsed = time.monotonic() - started
    finally:
        lock.release()
    assert during.status_code == 200
    assert during.content == first.content
    assert elapsed < HEALTH_BUDGET_SECONDS


def test_a_thumbnail_with_none_yet_asked_during_a_run_is_shed_not_queued(client, db, tmp_path):
    doc, _ = _page(db, tmp_path)
    client.get("/api/storage/thumbnail/" + "0" * 32)  # the first request of a test pays for opening the library, not the budget
    lock = _held(doc.id)
    try:
        started = time.monotonic()
        during = client.get(f"/api/storage/thumbnail/{doc.id}")
        elapsed = time.monotonic() - started
    finally:
        lock.release()
    assert during.status_code == 404
    assert during.json()["reason"] == "not_generated_yet"
    assert elapsed < HEALTH_BUDGET_SECONDS


def test_the_stale_thumbnail_is_refreshed_after_it_is_served(client, db, tmp_path):
    doc, path = _page(db, tmp_path)
    assert client.get(f"/api/storage/thumbnail/{doc.id}").status_code == 200
    now = time.time_ns()
    os.utime(path, ns=(now + 5_000_000_000, now + 5_000_000_000))
    stale = client.get(f"/api/storage/thumbnail/{doc.id}")
    assert stale.status_code == 200
    fresh = client.get(f"/api/storage/thumbnail/{doc.id}")  # the refresh ran after the first response
    assert fresh.status_code == 200
    assert fresh.headers["cache-control"] == "max-age=86400"


def test_a_stale_thumbnail_is_not_refreshed_while_the_inline_permits_are_taken(client, db, tmp_path):
    from fichero_server.api.routes.system import storage as route

    doc, path = _page(db, tmp_path)
    assert client.get(f"/api/storage/thumbnail/{doc.id}").status_code == 200
    now = time.time_ns()
    os.utime(path, ns=(now + 5_000_000_000, now + 5_000_000_000))
    taken = 0
    while route._inline_thumbnail_permits.acquire(blocking=False):
        taken += 1
    try:
        assert client.get(f"/api/storage/thumbnail/{doc.id}").status_code == 200  # stale, served
        assert client.get(f"/api/storage/thumbnail/{doc.id}").headers["cache-control"] == "no-cache"  # no refresh ran
    finally:
        for _ in range(taken):
            route._inline_thumbnail_permits.release()
    client.get(f"/api/storage/thumbnail/{doc.id}")  # a permit is free again: this serves stale and refreshes
    assert client.get(f"/api/storage/thumbnail/{doc.id}").headers["cache-control"] == "max-age=86400"


def test_a_refresh_that_never_runs_does_not_take_a_permit(client, db, tmp_path):
    """The permit is taken inside the background task, so a request dropped before it runs cannot lose one."""
    from fichero_server.api.routes.system import storage as route

    doc, path = _page(db, tmp_path)
    assert client.get(f"/api/storage/thumbnail/{doc.id}").status_code == 200
    now = time.time_ns()
    os.utime(path, ns=(now + 5_000_000_000, now + 5_000_000_000))
    free_before = route._inline_thumbnail_permits._value
    taken = []
    while route._inline_thumbnail_permits.acquire(blocking=False):
        taken.append(1)
    try:
        route._refresh_thumbnail_then_release(doc, None, None)  # none free: returns without making one and without releasing
        assert route._inline_thumbnail_permits._value == 0
    finally:
        for _ in taken:
            route._inline_thumbnail_permits.release()
    assert route._inline_thumbnail_permits._value == free_before
