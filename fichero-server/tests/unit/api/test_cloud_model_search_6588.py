"""`models.search.over-every-model` (#6588, docs/contributor_manual/specs/ui/models-and-compute-window.md): the cloud
providers' own model lists, served for the window's search, kept, with a refresh."""
from __future__ import annotations

import pytest
from fichero_server.api.routes.ai import provider_models


@pytest.fixture
def lists(monkeypatch):
    calls = []

    def fetcher(provider, models):
        async def fetch():
            cached = provider_models._live_cache_get(provider)
            if cached is not None:
                return cached
            calls.append(provider)
            provider_models._live_cache_put(provider, models)
            return models
        return fetch

    monkeypatch.setattr(provider_models, "_LIVE_CATALOG_FETCHERS", {
        "openrouter": fetcher("openrouter", [{"model_id": "anthropic/claude-sonnet", "full_name": "Claude Sónnet"}]),
        "anthropic": fetcher("anthropic", [{"model_id": "claude-haiku", "full_name": "Claude Haiku", "supports_vision": True}]),
        "openai": fetcher("openai", [{"model_id": "gpt-x"}]),
    })
    monkeypatch.setattr(provider_models, "get_api_key", lambda p: "k" if p == "anthropic" else None)
    provider_models._live_catalog_cache.clear()
    yield calls
    provider_models._live_catalog_cache.clear()


def test_search_filters_every_word_ignoring_case_and_accents(client, lists):
    got = client.get("/api/providers/search/cloud-models", params={"q": "CLAUDE sonnet"}).json()
    assert [(h["provider_type"], h["model_id"]) for h in got["items"]] == [("openrouter", "anthropic/claude-sonnet")]
    both = client.get("/api/providers/search/cloud-models", params={"q": "claude"}).json()
    assert both["count"] == 2


def test_a_provider_with_no_key_is_skipped_by_name_and_a_failing_one_is_named(client, lists, monkeypatch):
    got = client.get("/api/providers/search/cloud-models").json()
    assert got["skipped"] == ["openai"] and got["errors"] == {}

    async def boom():
        raise RuntimeError("HTTP 500")

    monkeypatch.setitem(provider_models._LIVE_CATALOG_FETCHERS, "anthropic", boom)
    got = client.get("/api/providers/search/cloud-models").json()
    assert got["errors"] == {"anthropic": "RuntimeError: HTTP 500"} and got["count"] == 1


def test_the_lists_are_kept_until_a_refresh_asks_again(client, lists):
    client.get("/api/providers/search/cloud-models")
    client.get("/api/providers/search/cloud-models", params={"q": "x"})
    assert sorted(lists) == ["anthropic", "openrouter"]
    client.get("/api/providers/search/cloud-models", params={"refresh": "true"})
    assert sorted(lists) == ["anthropic", "anthropic", "openrouter", "openrouter"]
