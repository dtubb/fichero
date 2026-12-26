"""Reading-order `/entries` revalidates with an ETag, and the RSS log is in MB on macOS (#8413)."""

from __future__ import annotations

import sys
import types

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.importers import derivatives
from tests.unit.api.test_page_text_follows_the_file import SYRIAC, _import


def test_an_unchanged_level_answers_304_to_its_etag(db, client):
    doc_id = _import(db, SYRIAC)
    orders = client.get(f"/api/reading-orders/document/{doc_id}").json()
    order = next(o for o in orders["orders"] if o["name"] == "as-written")
    url = f"/api/reading-orders/{order['id']}/entries"

    first = client.get(url)
    etag = first.headers["etag"]
    assert etag and first.json()["entries"]

    again = client.get(url, headers={"If-None-Match": etag})
    assert again.status_code == 304
    assert again.content == b""

    other = client.get(url, headers={"If-None-Match": '"stale"'})
    assert other.status_code == 200 and other.headers["etag"] == etag


def test_rss_is_megabytes_on_macos_and_on_linux(monkeypatch):
    resource = types.SimpleNamespace(RUSAGE_SELF=0, getrusage=lambda _w: types.SimpleNamespace(ru_maxrss=500 * (1 << 20)))
    monkeypatch.setitem(sys.modules, "resource", resource)
    monkeypatch.setattr(sys, "platform", "darwin")
    assert derivatives._current_rss_mb() == 500          # bytes on macOS (was 512000)

    resource.getrusage = lambda _w: types.SimpleNamespace(ru_maxrss=500 * 1024)
    monkeypatch.setattr(sys, "platform", "linux")
    assert derivatives._current_rss_mb() == 500          # KB on Linux
