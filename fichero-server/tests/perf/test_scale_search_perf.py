"""W12 (#6896, #6897, #6898): full-text search on pages with no vectors, generated pages, three queries.

Budget 200 ms at 5,000 pages and 500 ms at 50,000 (`speed.engine.search-without-vectors-is-indexed`); the statements a
query makes do not grow with the hits (`speed.engine.search-checks-hits-in-one-query`)."""

from __future__ import annotations

import statistics
import sys as _sys
import time
from pathlib import Path as _Path

import pytest

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from perf_scale import BIG, PAGES, page_text, seed_folder  # noqa: E402

from fichero_server.db import Database  # noqa: E402

pytestmark = [pytest.mark.timing, pytest.mark.slow]

BUDGET_MS = 500 if BIG else 200
SEARCH = {"limit": 10, "include": ["content"], "search_type": "fulltext"}


def _texts():
    """Every 50th page says 'zephyr', every 500th 'café' (an accent the query leaves out), page 1 says 'Zürich'."""
    out = {i: page_text(i, extra="zephyr") for i in range(0, PAGES, 50)}
    out.update({i: page_text(i, extra="the café by the quay") for i in range(7, PAGES, 500)})
    out[1] = page_text(1, extra="Zürich")
    return out


def _search(client, query):
    return client.post("/api/search", json={"query": query, **SEARCH})


def _hit_ids(response):
    body = response.json()
    results = body["results"] if isinstance(body, dict) else body
    return {r.get("document_id") or r.get("id") for r in results}


@pytest.mark.xfail(strict=True, reason="#6897: every page without a vector is folded in Python per query")
def test_a_query_over_unembedded_pages_meets_its_budget(client, db):
    seed_folder(db, texts=_texts())
    for query in ("zephyr", "cafe", "zurich"):
        _search(client, query)  # warm
        times = []
        for _ in range(3):
            started = time.perf_counter()
            response = _search(client, query)
            times.append((time.perf_counter() - started) * 1000)
            assert response.status_code == 200, response.text[:200]
        elapsed_ms = statistics.median(times)
        assert _hit_ids(response), f"{query!r} found nothing: an accent-folded match was lost"
        print(f"\n[perf] search {query!r}: {elapsed_ms:.0f} ms over {PAGES} pages (budget {BUDGET_MS} ms)")
        assert elapsed_ms <= BUDGET_MS, f"{query!r} took {elapsed_ms:.0f} ms over {PAGES} pages; budget {BUDGET_MS} ms"


@pytest.mark.xfail(strict=True, reason="#6898: two or three single-row reads per candidate")
def test_statements_per_query_do_not_grow_with_hits(client, db, monkeypatch):
    seed_folder(db, texts=_texts())
    counts = {"n": 0}
    for name in ("_execute",):
        original = getattr(Database, name)

        def counted(self, *args, _original=original, **kwargs):
            counts["n"] += 1
            return _original(self, *args, **kwargs)

        monkeypatch.setattr(Database, name, counted)
    per_query = {}
    for query, hits in (("zephyr", PAGES // 50), ("ledger", PAGES)):  # a few hits, then a hit on every page
        counts["n"] = 0
        assert _search(client, query).status_code == 200
        per_query[query] = counts["n"]
    print(f"\n[perf] Database._execute calls per query: {per_query}")
    # two statements for each 500 candidates, never one or more per candidate
    allowed = per_query["zephyr"] + 2 * (PAGES // 500 + 1)
    assert per_query["ledger"] <= allowed, f"statements grow with the hits: {per_query}, allowed {allowed}"
