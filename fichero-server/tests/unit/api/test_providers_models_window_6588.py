"""The engine's side of the Models & Cluster window (#6588, docs/contributor_manual/specs/ui/models-and-compute-window.md): what the add sheet, the
provider page and the sidebar read from `/api/providers`, `/api/providers/catalog` and the key route."""
from __future__ import annotations

import pytest
from fichero_server.api.routes.ai import provider_models
from fichero_server.api.routes.ai.providers import get_app_database
from fichero_server.llm import provider_status, spend
from fichero_server.models import Provider, ProviderType


@pytest.fixture(autouse=True)
def use_test_app_db(app_db):
    from fichero_server.api.main import app

    app.dependency_overrides[get_app_database] = lambda: app_db
    provider_status._STATE.clear()
    yield
    app.dependency_overrides.pop(get_app_database, None)
    provider_status._STATE.clear()


def _catalog(client) -> dict:
    return {i["type"]: i for i in client.get("/api/providers/catalog").json()["items"]}


def test_local_servers_say_they_take_an_address_and_its_default(client):
    catalog = _catalog(client)
    assert catalog["ollama"]["takes_api_base"] is True
    assert catalog["ollama"]["default_api_base"] == "http://localhost:11434/v1"
    assert catalog["lmstudio"]["default_api_base"] == "http://localhost:1234/v1"
    assert catalog["omlx"]["takes_api_base"] is True
    assert catalog["openai"]["takes_api_base"] is False
    assert catalog["openai"]["default_api_base"] is None


def test_the_default_address_is_the_one_calls_use():
    from fichero_server.llm import _OPENAI_COMPATIBLE_BASE_URLS
    from fichero_server.llm.providers import PROVIDERS

    for ptype in (ProviderType.ollama, ProviderType.lmstudio, ProviderType.omlx):
        assert _OPENAI_COMPATIBLE_BASE_URLS[ptype.value] == PROVIDERS[ptype].default_api_base


def test_catalog_entries_carry_a_price_and_one_line_of_what_it_does(client):
    catalog = _catalog(client)
    for entry in catalog.values():
        assert entry["what_it_does"]
        assert "price_per_mtok_in" in entry and "price_per_mtok_out" in entry
    assert catalog["ollama"]["price_per_mtok_in"] is None  # local: no listed price
    priced = [e for e in catalog.values() if e["price_per_mtok_in"] is not None]
    assert priced, "a cloud provider's default model has a listed price"
    assert all(e["price_per_mtok_out"] is not None and e["price_per_mtok_in"] >= 0 for e in priced)


def test_the_single_catalog_entry_has_the_same_fields(client):
    one = client.get("/api/providers/catalog/ollama").json()
    assert one["takes_api_base"] is True and one["what_it_does"]


def test_key_route_declares_its_400_404_and_503_with_a_detail():
    from fichero_server.api.main import app

    responses = app.openapi()["paths"]["/api/providers/{provider_type}/api-key"]["post"]["responses"]
    for code in ("400", "404", "503"):
        schema = responses[code]["content"]["application/json"]["schema"]
        assert schema["$ref"].endswith("/ProviderKeyError"), code
    body = app.openapi()["components"]["schemas"]["ProviderKeyError"]
    assert body["required"] == ["detail"] and body["properties"]["detail"]["type"] == "string"


def test_a_bad_key_answers_400_with_detail_and_an_unknown_provider_404(client):
    assert "detail" in client.post("/api/providers/openai/api-key", json={"api_key": "x"}).json()
    r = client.post("/api/providers/no-such/api-key", json={"api_key": "x"})
    assert r.status_code == 404 and isinstance(r.json()["detail"], str)


def test_spend_is_booked_per_provider_and_survives_a_month(tmp_path):
    from datetime import datetime, timezone

    lib = str(tmp_path / "p.fichero")
    may, june = datetime(2026, 5, 3, tzinfo=timezone.utc), datetime(2026, 6, 3, tzinfo=timezone.utc)
    spend._book(lib, 1.5, may, provider="openai")
    spend._book(lib, 0.5, may, provider="anthropic")
    spend._book(lib, 2.0, june, provider="OpenAI")
    spend._book(lib, 0.25, june)  # no provider: the project's totals only
    assert spend._by_provider(spend._raw_ledger(lib), "openai", june) == (2.0, 3.5)
    assert spend._by_provider(spend._raw_ledger(lib), "anthropic", june) == (0.0, 0.5)
    assert spend._by_provider(spend._raw_ledger(lib), "groq", june) == (0.0, 0.0)
    assert spend.total_booked_usd(lib) == pytest.approx(4.25)


def test_booking_into_a_ledger_written_before_by_provider_existed(tmp_path):
    import json

    lib = str(tmp_path / "p.fichero")
    path = spend._recipe_dir(lib) / spend.LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"month": spend._month(None), "usd": 2.0, "total_usd": 2.0}), encoding="utf-8")
    spend._book(lib, 1.0, provider="openai")
    assert spend._by_provider(spend._raw_ledger(lib), "openai") == (1.0, 1.0)
    assert spend.total_booked_usd(lib) == pytest.approx(3.0)


def test_providers_answer_carries_spend_and_the_cloud_flag(client, app_db, tmp_path, monkeypatch):
    app_db.save_provider(Provider(name="OpenAI", provider_type=ProviderType.openai, enabled=True))
    lib = str(tmp_path / "p.fichero")
    spend._book(lib, 1.25, provider="openai")
    monkeypatch.setattr("fichero_server.llm.egress.current_library", lambda: lib)
    monkeypatch.setattr("fichero_server.llm.egress.project_allows_leaving", lambda library: library == lib)

    body = client.get("/api/providers").json()
    row = next(i for i in body["items"] if i["provider_type"] == "openai")
    assert row["spend_usd_this_month"] == pytest.approx(1.25) and row["spend_usd_total"] == pytest.approx(1.25)
    assert body["cloud_allowed"] is True


def test_with_no_project_open_spend_and_the_cloud_flag_are_null(client, app_db, monkeypatch):
    monkeypatch.setattr("fichero_server.llm.egress.current_library", lambda: None)
    app_db.save_provider(Provider(name="OpenAI", provider_type=ProviderType.openai, enabled=True))
    body = client.get("/api/providers").json()
    row = next(i for i in body["items"] if i["provider_type"] == "openai")
    assert row["spend_usd_this_month"] is None and row["spend_usd_total"] is None
    assert body["cloud_allowed"] is None


def test_a_402_badges_needs_credit_a_429_over_limit_and_an_answer_clears_it(client, app_db):
    app_db.save_provider(Provider(name="OpenAI", provider_type=ProviderType.openai, enabled=True))
    app_db.save_provider(Provider(name="Groq", provider_type=ProviderType.groq, enabled=True))

    def flags(ptype):
        row = next(i for i in client.get("/api/providers").json()["items"] if i["provider_type"] == ptype)
        return row["needs_credit"], row["over_limit"]

    assert flags("openai") == (False, False)
    provider_status.note_refused("openai", 402, "Payment required")
    provider_status.note_refused("groq", 429, "Too many requests")
    assert flags("openai") == (True, False)
    assert flags("groq") == (False, True)
    provider_status.note_refused("groq", 400, "insufficient_quota: you exceeded your current quota")
    assert flags("groq") == (True, False)

    provider_status.note_answered("openai")
    assert flags("openai") == (False, False)


def test_a_quota_refusal_from_a_call_sets_the_state_and_a_recorded_answer_clears_it(monkeypatch):
    from fichero_server.execution import jobs

    monkeypatch.setattr(jobs, "note_usage", lambda entry: None)
    monkeypatch.setattr(spend, "note_actual", lambda *a, **k: None)
    from fichero_server.llm import LLMConfig, ProviderQuotaError, _raise_provider_quota_error, _record_usage

    class Refused(Exception):
        status_code = 402

    config = LLMConfig(provider="openrouter", model="m")
    with pytest.raises(ProviderQuotaError):
        _raise_provider_quota_error(config, Refused("out of credits"))
    assert provider_status.state_of("openrouter") == provider_status.NEEDS_CREDIT

    _record_usage("openrouter", "m", "chat", input_tokens=1, output_tokens=1, total_tokens=2)
    assert provider_status.state_of("openrouter") is None


def test_a_new_key_clears_the_badge():
    from fichero_server.security.provider_keys import forget_api_key, supply_api_key

    provider_status.note_refused("openai", 402, "")
    supply_api_key("openai", "sk-test-key-123456789012345678901234")
    try:
        assert provider_status.state_of("openai") is None
    finally:
        forget_api_key("openai")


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
