"""`ai.where.openrouter-prices-from-its-listing` (#8503): a model called through OpenRouter is priced from OpenRouter's own
listing, never refused as unpriced while OpenRouter prices it; another provider's row is never reused; a model no source
prices is refused once for the run, not once per page. Invented model names only."""
from __future__ import annotations

import asyncio

import pytest

from fichero_server.llm import LLMConfig, model_types, openrouter_listing_prices, spend, usage

LISTING = {"data": [
    {"id": "acme/vision-big", "pricing": {"prompt": "0.0000002", "completion": "0.0000008", "image": "0.0001"}},
    {"id": "acme/router-auto", "pricing": {"prompt": "-1", "completion": "-1"}},
    {"id": "acme/half-priced", "pricing": {"prompt": "0.000001"}},
]}
BIG = LLMConfig(provider="openrouter", model="acme/vision-big", api_key="k")
UNLISTED = LLMConfig(provider="openrouter", model="acme/not-listed", api_key="k")
OTHER_PROVIDERS_ROW = {"input_cost_per_token": 1e-6, "output_cost_per_token": 2e-6, "litellm_provider": "dashscope"}


@pytest.fixture
def listing(monkeypatch):
    """The static table holds only another provider's row for the model; OpenRouter's listing is the fake one above."""
    monkeypatch.setattr(model_types, "_price_table", lambda: {"dashscope/vision-big": OTHER_PROVIDERS_ROW})
    monkeypatch.setattr(openrouter_listing_prices, "_PRICES", openrouter_listing_prices.parse(LISTING))
    monkeypatch.setattr(openrouter_listing_prices, "_FETCHED_ON", "2026-12-26")
    monkeypatch.setattr(openrouter_listing_prices, "refresh", lambda: None)  # no network
    spend._RESERVED.clear()


async def _call(library, config):
    async with spend.holding(config, library=library):
        pass


def test_the_listing_gives_the_per_token_prices_and_leaves_out_a_model_it_does_not_price():
    table = openrouter_listing_prices.parse(LISTING)
    assert table == {"acme/vision-big": {"input_cost_per_token": 2e-7, "output_cost_per_token": 8e-7}}


def test_a_model_missing_from_the_static_table_is_priced_from_openrouters_listing(tmp_path, listing):
    assert spend.has_listed_price("openrouter", "acme/vision-big")
    asyncio.run(_call(str(tmp_path / "P.fichero"), BIG))  # no refusal
    priced = usage.price_call({"provider": "openrouter", "model": "acme/vision-big", "input_tokens": 1_000_000, "output_tokens": 1_000_000})
    assert priced.priced and priced.cost_usd == pytest.approx(1.0)
    assert usage._registry_entry("acme/vision-big", "openrouter")["price_fetched_on"] == "2026-12-26"


def test_openrouters_price_beats_the_static_rows_of_the_same_model(listing, monkeypatch):
    monkeypatch.setattr(model_types, "_price_table", lambda: {
        "openrouter/acme/vision-big": {"input_cost_per_token": 9e-6, "output_cost_per_token": 9e-6, "max_output_tokens": 4096}})
    entry = usage._registry_entry("acme/vision-big", "openrouter")
    assert entry["input_cost_per_token"] == 2e-7 and entry["max_output_tokens"] == 4096


def test_the_static_table_answers_where_the_listing_does_not_price_the_model(listing, monkeypatch):
    monkeypatch.setattr(model_types, "_price_table", lambda: {
        "openrouter/acme/router-auto": {"input_cost_per_token": 3e-6, "output_cost_per_token": 4e-6}})
    assert spend.has_listed_price("openrouter", "acme/router-auto")


def test_another_providers_row_is_never_reused_for_an_openrouter_call(listing):
    assert not spend.has_listed_price("openrouter", "acme/not-listed")
    assert not usage.price_call({"provider": "openrouter", "model": "acme/not-listed", "input_tokens": 5, "output_tokens": 5}).priced


def test_a_model_no_source_prices_is_refused_once_for_the_run_and_the_plan_asks_once(tmp_path, listing):
    library = str(tmp_path / "P.fichero")
    with pytest.raises(spend.CloudModelUnpriced) as refused:
        asyncio.run(_call(library, UNLISTED))
    assert isinstance(refused.value, spend.RefusedForTheRun)  # a page loop stops at the first and says it once
    line = spend.plan_line(library, estimate_usd=None, cloud_models=[("openrouter", "acme/not-listed")] * 3)
    assert line["unpriced_models"] == ["openrouter/acme/not-listed"]
    spend.set_accepted(library, "openrouter", "acme/not-listed", True)
    asyncio.run(_call(library, UNLISTED))
    assert spend.assumed(library)[0] == 1
