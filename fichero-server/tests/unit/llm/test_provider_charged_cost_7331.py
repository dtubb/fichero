"""#7331: a cloud call books what the provider charged (OpenRouter's `usage.cost`), the price list only when the
provider gives none; an `~alias` is priced by the model it resolved to; the month's total sums the real costs."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from fichero_server.llm import model_types, spend
from fichero_server.llm.usage import aggregate_usage, price_call, usage_from_message


@pytest.fixture(autouse=True)
def _vendored_prices_only(monkeypatch, tmp_path):
    monkeypatch.setattr(model_types, "_cached_registry_path", lambda: tmp_path / "absent" / "model_prices.json")
    monkeypatch.setattr(model_types, "_schedule_registry_refresh", lambda cache: None)
    monkeypatch.setattr(model_types, "_PRICE_TABLE", None)


def _openrouter_answer(cost=0.00123, model_name="anthropic/claude-haiku-5.5"):
    """A recorded OpenRouter answer as langchain-openai returns it: the raw `usage` rides response_metadata."""
    usage = {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1200}
    if cost is not None:
        usage["cost"] = cost
    return SimpleNamespace(
        usage_metadata={"input_tokens": 1000, "output_tokens": 200, "total_tokens": 1200},
        response_metadata={"token_usage": usage, "model_name": model_name},
    )


def test_usage_cost_of_an_openrouter_response_is_stored_as_the_calls_cost():
    used = usage_from_message(_openrouter_answer())
    assert used["provider_cost_usd"] == 0.00123
    call = price_call({"provider": "openrouter", "model": "~anthropic/claude-haiku-latest", **{
        k: used[k] for k in ("input_tokens", "output_tokens", "total_tokens", "provider_cost_usd")}})
    assert call.priced and call.cost_usd == 0.00123 and call.cost_source == "provider"


def test_a_response_without_a_cost_reports_none():
    assert "provider_cost_usd" not in usage_from_message(_openrouter_answer(cost=None))


def test_an_unpriced_alias_is_priced_by_the_model_it_resolved_to():
    entry = {"provider": "openrouter", "model": "~anthropic/claude-haiku-latest",
             "input_tokens": 1_000_000, "output_tokens": 1_000_000}
    assert not price_call(entry).priced
    call = price_call({**entry, "resolved_model": "anthropic/claude-haiku-5.5"})
    assert call.priced and call.cost_usd == pytest.approx(0.10 + 0.50) and call.cost_source == "price_list"
    assert usage_from_message(_openrouter_answer())["resolved_model"] == "anthropic/claude-haiku-5.5"


def test_a_provider_cost_wins_over_the_price_list_and_the_total_sums_it():
    totals = aggregate_usage([
        {"provider": "openrouter", "model": "anthropic/claude-haiku-5.5", "input_tokens": 1_000_000,
         "output_tokens": 1_000_000, "provider_cost_usd": 0.25},
        {"provider": "openrouter", "model": "anthropic/claude-haiku-5.5", "input_tokens": 1_000_000,
         "output_tokens": 1_000_000},
    ])
    assert [c.cost_source for c in totals.calls] == ["provider", "price_list"]
    assert totals.cost_usd == pytest.approx(0.25 + 0.60)


def test_the_months_booked_total_sums_the_providers_charges(tmp_path, monkeypatch):
    library = str(tmp_path)
    monkeypatch.setattr(spend, "cap_usd", lambda lib: 100.5)
    monkeypatch.setattr(spend, "_recipe_dir", lambda lib: tmp_path)
    config = SimpleNamespace(provider="openrouter", model="~anthropic/claude-haiku-latest", max_tokens=100)

    async def one_call(cost):
        async with spend.holding(config, library):
            spend.note_actual(cost, provider_reported=True)

    monkeypatch.setattr(spend, "accepted_models", lambda lib: [spend.model_key(config.provider, config.model)])

    async def go():
        await one_call(0.0123)
        await one_call(0.0200)

    asyncio.run(go())
    assert spend.booked_usd(library) == pytest.approx(0.0323)
    assert spend.assumed(library) == (0, 0.0)  # the provider's own charge is not an assumed price


def test_a_call_with_no_provider_cost_on_an_unpriced_model_is_still_an_assumed_price(tmp_path, monkeypatch):
    library = str(tmp_path)
    monkeypatch.setattr(spend, "cap_usd", lambda lib: 100.5)
    monkeypatch.setattr(spend, "_recipe_dir", lambda lib: tmp_path)
    config = SimpleNamespace(provider="openrouter", model="~no/such-model-latest", max_tokens=100)
    monkeypatch.setattr(spend, "accepted_models", lambda lib: [spend.model_key(config.provider, config.model)])

    async def go():
        async with spend.holding(config, library):
            spend.note_actual(None)

    asyncio.run(go())
    assert spend.assumed(library)[0] == 1


def test_usage_from_message_without_response_metadata_is_unchanged():
    msg = SimpleNamespace(usage_metadata={"input_tokens": 1, "output_tokens": 2, "total_tokens": 3})
    assert usage_from_message(msg) == {"input_tokens": 1, "output_tokens": 2, "total_tokens": 3, "cache_read_tokens": 0}


def test_a_price_list_cost_is_labelled_estimated_and_the_providers_is_not():
    entry = {"provider": "openrouter", "model": "anthropic/claude-haiku-5.5", "input_tokens": 1000, "output_tokens": 200}
    assert aggregate_usage([entry]).cost_estimated is True
    assert aggregate_usage([{**entry, "provider_cost_usd": 0.002}]).cost_estimated is False
    assert aggregate_usage([{**entry, "provider_cost_usd": 0.002}, entry]).cost_estimated is True


def test_the_cap_line_says_spent_of_the_cap_this_month(tmp_path):
    from fichero_server.llm import spend

    lib = tmp_path / "P.fichero"
    (lib / "recipe").mkdir(parents=True)
    (lib / "recipe" / "setup.yaml").write_text("cloud_spend_cap_usd: 100.5\n")
    line = spend.plan_line(str(lib), estimate_usd=None)
    assert line["spent_words"] == "spent $0.00 of $100.50 this month"
