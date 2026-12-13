"""W11 (#6896): list one folder of generated pages, then the figures a folder shows. 5,000 pages (`FICHERO_PERF_PAGES=50000` for
the nightly). Each budget is from `docs/contributor_manual/specs/harness/app-engine-performance.md`; the ones whose fix is not
built are `xfail(strict=True)` with the issue that builds it, so the fix's commit must remove the marker."""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

import pytest

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from test_scale_support import BIG, PAGES, measure, peak_rss_mb, seed_folder  # noqa: E402

pytestmark = [pytest.mark.timing, pytest.mark.slow]


def _items(response) -> int:
    return len(response.json()["items"])


def _ids(client, folder) -> list[str]:
    return [d["id"] for d in client.get(f"/api/documents/{folder.id}/children", params={"limit": 60}).json()["items"]][:60]


def test_every_listing_route_answers_on_the_generated_folder(client, db):
    folder = seed_folder(db)
    whole, size = measure("GET children (whole folder, what the app asks)", lambda: client.get(f"/api/documents/{folder.id}/children"), runs=2)
    assert _items(client.get(f"/api/documents/{folder.id}/children")) >= PAGES
    measure("GET children?limit=200", lambda: client.get(f"/api/documents/{folder.id}/children", params={"limit": 200}), runs=2)
    measure("GET documents?limit=200", lambda: client.get("/api/documents", params={"limit": 200}), runs=2)
    measure("GET rollup", lambda: client.get(f"/api/documents/{folder.id}/rollup"), runs=2)
    measure("GET outline", lambda: client.get(f"/api/documents/{folder.id}/outline"), runs=2)
    measure("GET inspector", lambda: client.get(f"/api/documents/{folder.id}/inspector"), runs=2)
    ids = _ids(client, folder)
    measure("POST columns (60 ids)", lambda: client.post("/api/library-items/columns", json={"item_ids": ids}), runs=2)


@pytest.mark.xfail(strict=True, reason="#5260: limit is a Python slice after the whole folder is read")
def test_first_page_costs_the_same_at_5k_and_50k(client, db):
    folder = seed_folder(db)
    p50, size = measure("children?limit=200", lambda: client.get(f"/api/documents/{folder.id}/children", params={"limit": 200}))
    assert p50 <= 50, f"{p50:.0f} ms for the first 200 rows of {PAGES}; budget 50 ms"


@pytest.mark.xfail(strict=True, reason="#5260: a list row is a whole document")
def test_a_list_row_is_under_300_bytes(client, db):
    folder = seed_folder(db)
    _p50, size = measure("children?limit=200", lambda: client.get(f"/api/documents/{folder.id}/children", params={"limit": 200}), runs=1)
    assert size <= 200 * 300, f"{size / 200:.0f} bytes a row; budget 300"


@pytest.mark.xfail(strict=True, reason="#6899: the rollup, outline and inspector read whole tables")
def test_folder_rollup_outline_and_inspector_do_not_grow_with_the_library(client, db):
    folder = seed_folder(db)
    slow = {}
    for name in ("rollup", "outline", "inspector"):
        p50, _ = measure(name, lambda n=name: client.get(f"/api/documents/{folder.id}/{n}"))
        slow[name] = p50
    assert all(ms <= 50 for ms in slow.values()), f"over the 50 ms budget at {PAGES} pages: {slow}"


@pytest.mark.xfail(strict=True, reason="#6900: columns reads every document")
def test_columns_for_60_rows_do_not_grow_with_the_library(client, db):
    folder = seed_folder(db)
    ids = _ids(client, folder)
    p50, _ = measure("columns (60 ids)", lambda: client.post("/api/library-items/columns", json={"item_ids": ids}))
    assert p50 <= 30, f"{p50:.0f} ms for 60 rows at {PAGES} pages; budget 30 ms"


# At 5,000 pages the read set adds less than 50 MB to the peak; at 50,000 it adds hundreds, until the paged listing (#6903).
@pytest.mark.xfail(BIG, strict=True, reason="#6903: the whole-folder read leaves the rows in memory")
def test_peak_rss_added_by_the_read_set(client, db):
    folder = seed_folder(db)
    before = peak_rss_mb()
    assert client.get(f"/api/documents/{folder.id}/children").status_code == 200  # the whole folder, as the app asks
    assert client.get("/api/documents", params={"limit": 200}).status_code == 200
    added = peak_rss_mb() - before
    assert added <= 50, f"the read set added {added:.0f} MB; budget 50 MB"
