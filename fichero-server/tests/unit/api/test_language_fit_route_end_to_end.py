"""GET /api/model-comparison/language-fit end to end (loove-audit).

The route produces (published coverage fetched, injected here), caches (JSON in the
coverage directory), and serves. The fetch is injected: no test touches the network.
"""

import inspect
import json

import pytest

from fichero_server.api.routes.ai import model_comparison
from fichero_server.llm import script_coverage as sc


def _doc():
    return {
        "languages": {
            "es": {
                "name": "Spanish",
                "script": "Latn",
                "main": {
                    "weighted_score": 0.97,
                    "tier0_count": 50,
                    "tier1_count": 2,
                    "tier2_count": 0,
                    "tier3_count": 0,
                    "total": 52,
                },
            }
        }
    }


@pytest.fixture
def fetches(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_LANGUAGE_COVERAGE_DIR", str(tmp_path))
    calls = []

    def fake_get(url, timeout=30.0):
        calls.append(url)
        return json.dumps(_doc()).encode()

    monkeypatch.setattr(sc, "_http_get_bytes", fake_get)
    monkeypatch.setattr(sc, "load_tokenizer", lambda *a, **k: None)
    sc._fetch_andy_doc.cache_clear()
    yield calls
    sc._fetch_andy_doc.cache_clear()


def _get(client, language="es"):
    return client.get(
        "/api/model-comparison/language-fit",
        params={"language": language, "provider": "openai", "model": "gpt-4o-mini"},
    )


def test_route_produces_caches_and_serves(client, fetches, tmp_path):
    first = _get(client).json()["results"][0]
    assert first["status"] == "derived"
    assert first["coverage_score"] == 0.97
    assert first["score_band"] == "excellent"
    assert len(fetches) == 1
    assert (tmp_path / "openai__gpt-4o-mini.json").is_file()

    sc._fetch_andy_doc.cache_clear()
    second = _get(client).json()["results"][0]
    assert second["coverage_score"] == 0.97
    assert len(fetches) == 1  # served from the cached file


def test_route_miss_is_unknown_not_a_guess(client, fetches):
    r = _get(client, "fr").json()["results"][0]
    assert r["coverage_score"] is None
    assert r["score_band"] == "unknown"


def test_route_does_not_block_the_event_loop():
    # The producer fetches over the network (8 s timeout, once per model); an
    # `async def` route would stall every other request while it waits.
    assert not inspect.iscoroutinefunction(model_comparison.get_language_fit)


def test_published_coverage_fetch_has_a_short_timeout():
    # A blocking fetch inside a request must give up quickly, not after 30 s.
    default = inspect.signature(sc._http_get_bytes).parameters["timeout"].default
    assert default <= 10.0
