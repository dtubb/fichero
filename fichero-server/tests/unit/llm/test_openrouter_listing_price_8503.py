"""`ai.where.openrouter-listed-price` (#8503): an OpenRouter model missing from the static table is priced from OpenRouter's
published listing; a price under another provider's prefix is never reused; a model with no price anywhere is asked about once
per project and model, not refused with a log line per page."""
from __future__ import annotations

import asyncio
import logging

import pytest

from fichero_server.llm import LLMConfig, model_types, openrouter_listing_prices, spend, usage

LISTING = {"data": [
    {"id": "qwen/qwen3-vl-235b-a22b-instruct", "pricing": {"prompt": "0.0000002", "completion": "0.0000012", "image": "0"}},
    {"id": "acme/free-text", "pricing": {"prompt": "0", "completion": "0"}},
    {"id": "acme/no-price", "pricing": {}},
]}
QWEN = LLMConfig(provider="openrouter", model="qwen/qwen3-vl-235b-a22b-instruct", api_key="k")
MYSTERY = LLMConfig(provider="openrouter", model="acme/no-price", api_key="k")


@pytest.fixture
def listing(monkeypatch):
    """The static table prices only the dashscope and bedrock rows of the model; OpenRouter's listing is the one given here."""
    static = {"dashscope/qwen3-vl-235b-a22b-instruct": {"input_cost_per_token": 9e-6, "output_cost_per_token": 9e-6}}
    monkeypatch.setattr(model_types, "_resolve_entry", lambda name: static.get(name))
    monkeypatch.setattr(openrouter_listing_prices, "_PRICES", openrouter_listing_prices.parse(LISTING))
    monkeypatch.setattr(openrouter_listing_prices, "_FETCHED_ON", "2026-12-23")
    monkeypatch.setattr(openrouter_listing_prices, "refresh", lambda: None)  # no network: the listing is the one above
    spend._RESERVED.clear()
    spend._ASKED.clear()


async def _call(library, config):
    async with spend.holding(config, library=library):
        pass


def test_a_model_missing_from_the_static_table_is_priced_from_the_listing(listing):
    entry = usage._registry_entry(QWEN.model, "openrouter")
    assert entry["input_cost_per_token"] == pytest.approx(2e-7)
    assert entry["output_cost_per_token"] == pytest.approx(1.2e-6)
    assert spend.has_listed_price("openrouter", QWEN.model)
    assert openrouter_listing_prices.fetched_on() == "2026-12-23"


def test_a_priced_model_runs_without_an_accept(tmp_path, listing):
    asyncio.run(_call(str(tmp_path / "P.fichero"), QWEN))
    assert spend.assumed(str(tmp_path / "P.fichero"))[0] == 0


def test_a_price_of_another_provider_prefix_is_never_reused(listing):
    assert usage._registry_entry("qwen3-vl-235b-a22b-instruct", "openrouter") is None
    assert not spend.has_listed_price("openrouter", "qwen3-vl-235b-a22b-instruct")
    assert not spend.has_listed_price("huggingface", QWEN.model)  # OpenRouter's price is for OpenRouter's calls only


def test_a_model_the_listing_gives_no_price_stays_unpriced(listing):
    assert not spend.has_listed_price("openrouter", "acme/no-price")


def test_a_truly_unpriced_model_asks_once_per_project_not_once_per_page(tmp_path, listing, caplog, monkeypatch):
    library = str(tmp_path / "P.fichero")
    paused: list[str | None] = []
    monkeypatch.setattr(spend, "_ask_run_to_pause", lambda: paused.append("run") or "run")  # one run, asked to wait
    caplog.set_level(logging.INFO, logger=spend.__name__)
    for _ in range(5):  # five pages
        with pytest.raises(spend.CloudModelUnpriced):
            asyncio.run(_call(library, MYSTERY))
    assert len(paused) == 1, "the run is asked to wait once, not on every page"
    assert len([r for r in caplog.records if "asking" in r.getMessage()]) == 1
    other = str(tmp_path / "Q.fichero")
    with pytest.raises(spend.CloudModelUnpriced):
        asyncio.run(_call(other, MYSTERY))
    assert len(paused) == 2, "another project is asked for itself"


def test_the_answer_ends_the_question(tmp_path, listing):
    library = str(tmp_path / "P.fichero")
    with pytest.raises(spend.CloudModelUnpriced):
        asyncio.run(_call(library, MYSTERY))
    spend.set_accepted(library, "openrouter", MYSTERY.model, True)
    asyncio.run(_call(library, MYSTERY))
    assert spend.assumed(library)[0] == 1
