"""`models.search.includes-provider-catalogs` (#6588): the one search also reads the cloud providers' model lists."""
from __future__ import annotations

import asyncio

from tests.unit.recipes.test_card_edits_6588 import bare  # noqa: F401  (fixture)
from fichero_server.recipes.provider_search import price_per_page, search_provider_catalogs

LIST = [{"model_id": "qwen/qwen-2.5-vl", "full_name": "Qwen 2.5 VL", "input_cost_per_million": 1.0,
         "output_cost_per_million": 2.0, "supports_vision": True},
        {"model_id": "meta/llama", "full_name": "Llama", "input_cost_per_million": 0.1, "output_cost_per_million": 0.1}]


async def _list():
    return LIST


async def _refuses():
    raise RuntimeError("503 from the provider")


def _search(words, keyed, providers=None):
    providers = providers or {"openrouter": ("OpenRouter", _list)}
    return asyncio.run(search_provider_catalogs(words, providers, lambda kind: keyed))


def test_the_words_find_a_card_with_provider_price_and_usable():
    out = _search("QWEN", keyed=True)
    [card] = out["cards"]
    assert card["provider"] == "OpenRouter" and card["model_id"] == "qwen/qwen-2.5-vl"
    assert card["price_per_page"] == price_per_page(LIST[0]) == 0.0031
    assert card["usable"] is True and card["usable_words"] == "Usable"
    assert out["sources"][0]["answered"] is True


def test_with_no_key_the_card_says_so():
    [card] = _search("qwen", keyed=False)["cards"]
    assert card["usable"] is False and card["usable_words"] == "Needs a key at OpenRouter"


def test_a_refusing_provider_is_named_and_the_others_still_answer():
    out = _search("qwen", keyed=True, providers={"openrouter": ("OpenRouter", _list), "other": ("Other AI", _refuses)})
    assert [c["provider"] for c in out["cards"]] == ["OpenRouter"]
    refused = next(s for s in out["sources"] if s["source"] == "other")
    assert refused["answered"] is False and "Other AI did not answer" in refused["why"] and "503" in refused["why"]


def test_the_route_asks_openrouters_list(bare, monkeypatch):  # noqa: F811
    from fichero_server.api.routes.ai import provider_models

    from fichero_server.recipes import discovery

    monkeypatch.setattr(provider_models, "live_openrouter_models", _list)
    monkeypatch.setattr(discovery, "egress_allowed", lambda: True)
    r = bare.get("/api/recipes/candidates/provider-models", params={"q": "qwen"})
    assert r.status_code == 200, r.text
    assert [c["model_id"] for c in r.json()["cards"]] == ["qwen/qwen-2.5-vl"]


def test_offline_no_fetch_is_made_and_the_offline_row_comes_back(bare, monkeypatch):  # noqa: F811
    from fichero_server.api.routes.ai import provider_models
    from fichero_server.recipes import discovery

    async def _must_not_run():
        raise AssertionError("an offline engine reached the provider")

    monkeypatch.setattr(provider_models, "live_openrouter_models", _must_not_run)
    monkeypatch.setattr(discovery, "egress_allowed", lambda: False)
    r = bare.get("/api/recipes/candidates/provider-models", params={"q": "qwen"})
    assert r.status_code == 200, r.text
    assert r.json()["cards"] == []
    assert r.json()["sources"] == [{"source": "openrouter", "name": "OpenRouter", "answered": False,
                                    "why": "this engine works offline"}]
    out = asyncio.run(search_provider_catalogs("qwen", {"a": ("A", _must_not_run), "b": ("B", _must_not_run)},
                                               lambda kind: True, online=False))
    assert out["cards"] == [] and [s["why"] for s in out["sources"]] == ["this engine works offline"] * 2
