"""`recipes.unpriced-hf-assumed-price` (#8464, owner 2026-12-22): a Hugging Face serverless model gets the price its provider's
listing gives (the router's `/v1/models`, the highest price among the providers serving it, never a lower one). Where the
listing gives none it stays unpriced: refused until accepted, then booked at the assumed price, listed apart, against the cap."""
from __future__ import annotations

import asyncio
import contextlib

import pytest

from fichero_server.llm import LLMConfig, hf_listing_prices, model_types, spend

LISTING = {"data": [
    {"id": "Qwen/Qwen3-VL-8B-Instruct", "providers": [
        {"provider": "a", "pricing": {"input": 0.1, "output": 0.4}},
        {"provider": "b", "pricing": {"input": 0.2, "output": 0.3}}]},
    {"id": "datalab-to/chandra-ocr-2", "providers": [{"provider": "c"}]},
]}
QWEN = LLMConfig(provider="huggingface", model="Qwen/Qwen3-VL-8B-Instruct", api_key="k")
CHANDRA = LLMConfig(provider="huggingface", model="datalab-to/chandra-ocr-2", api_key="k")


@pytest.fixture
def listing(monkeypatch):
    """Nothing in the price registry; the Hugging Face listing is the one the test gives."""
    monkeypatch.setattr(model_types, "_resolve_entry", lambda name: None)
    monkeypatch.setattr(hf_listing_prices, "_PRICES", hf_listing_prices.parse(LISTING))
    monkeypatch.setattr(hf_listing_prices, "refresh", lambda: None)  # no network: the listing is the one above
    spend._RESERVED.clear()


async def _call(library, config):
    async with spend.holding(config, library=library):
        pass


def test_the_listing_gives_the_highest_price_per_million_tokens_of_the_providers_serving_a_model():
    table = hf_listing_prices.parse(LISTING)
    assert table["Qwen/Qwen3-VL-8B-Instruct"] == {"input_cost_per_token": 0.2e-6, "output_cost_per_token": 0.4e-6}
    assert "datalab-to/chandra-ocr-2" not in table, "no price is not a price"


def test_a_model_the_listing_prices_is_priced_and_runs_without_an_accept(tmp_path, listing):
    assert spend.has_listed_price("huggingface", "Qwen/Qwen3-VL-8B-Instruct")
    asyncio.run(_call(str(tmp_path / "P.fichero"), QWEN))  # no refusal: its price is listed
    assert spend.assumed(str(tmp_path / "P.fichero"))[0] == 0


def test_an_hf_model_with_no_listed_price_is_refused_until_accepted_then_booked_at_the_assumed_price(tmp_path, listing):
    library = str(tmp_path / "P.fichero")
    with pytest.raises(spend.CloudModelUnpriced):
        asyncio.run(_call(library, CHANDRA))
    spend.set_accepted(library, "huggingface", "datalab-to/chandra-ocr-2", True)
    asyncio.run(_call(library, CHANDRA))
    calls, usd = spend.assumed(library)
    assert (calls, usd) == (1, pytest.approx(spend.UNPRICED_CALL_USD))
    line = spend.plan_line(library, estimate_usd=None, cloud_models=[("huggingface", "datalab-to/chandra-ocr-2")])
    assert line["unpriced_models"] == [] and line["assumed_calls"] == 1


def test_the_plan_lists_an_hf_model_with_no_listed_price_apart_at_the_assumed_price(tmp_path, listing):
    line = spend.plan_line(str(tmp_path / "P.fichero"), estimate_usd=None,
                           cloud_models=[("huggingface", "datalab-to/chandra-ocr-2"), ("huggingface", "Qwen/Qwen3-VL-8B-Instruct")])
    assert line["unpriced_models"] == ["huggingface/datalab-to/chandra-ocr-2"]
    assert f"US${spend.UNPRICED_CALL_USD:.2f}" in line["note"]
