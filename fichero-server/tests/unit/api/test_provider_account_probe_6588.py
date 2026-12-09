"""`models.row.account-from-a-probe` and `models.row.credit-and-limits` (#6588,
docs/contributor_manual/specs/ui/models-and-compute-window.md): a provider's account, balance and limits from its own API,
probed on demand and kept."""
from __future__ import annotations

import httpx
import pytest
from fichero_server.workflows import provider_account


class _Reply:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body or {}, headers or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("bad", request=None, response=None)


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    provider_account.forget()
    monkeypatch.setattr("fichero_server.llm.get_api_key", lambda p: "sk-test")
    yield
    provider_account.forget()


def _serve(monkeypatch, routes):
    seen = []

    def get(self, url, **kw):
        seen.append(url)
        return routes[url]

    monkeypatch.setattr(httpx.Client, "get", get)
    return seen


def test_openrouter_gives_balance_limit_and_rate_limit(monkeypatch):
    _serve(monkeypatch, {
        "https://openrouter.ai/api/v1/auth/key": _Reply(200, {"data": {"usage": 1.5, "limit": 10, "rate_limit": {"requests": 20, "interval": "10s"}}}),
        "https://openrouter.ai/api/v1/credits": _Reply(200, {"data": {"total_credits": 12.0, "total_usage": 4.5}}),
    })
    got = provider_account.probe("openrouter")
    assert (got["account"], got["balance_usd"], got["limit_usd"], got["used_usd"]) == ("ready", 7.5, 10, 1.5)
    assert got["rate_limits"] == {"requests": "20", "interval": "10s"}


def test_a_balance_the_api_does_not_offer_stays_null_not_zero(monkeypatch):
    _serve(monkeypatch, {
        "https://openrouter.ai/api/v1/auth/key": _Reply(200, {"data": {"usage": 0}}),
        "https://openrouter.ai/api/v1/credits": _Reply(403),
    })
    assert provider_account.probe("openrouter")["balance_usd"] is None
    _serve(monkeypatch, {"https://api.openai.com/v1/models": _Reply(200, headers={"x-ratelimit-limit-requests": "500"})})
    got = provider_account.probe("openai")
    assert got["balance_usd"] is None and got["rate_limits"] == {"x-ratelimit-limit-requests": "500"}


def test_a_refused_key_is_needs_key_and_a_dead_network_is_not_reachable(monkeypatch):
    _serve(monkeypatch, {"https://api.openai.com/v1/models": _Reply(401)})
    assert provider_account.probe("openai")["account"] == "needs-key"

    def down(self, url, **kw):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(httpx.Client, "get", down)
    got = provider_account.probe("openai")
    assert got["account"] == "not-reachable" and "ConnectError" in got["note"]


def test_the_probe_route_keeps_the_answer_and_the_place_carries_it(client, app_db, monkeypatch):
    from fichero_server.models import Provider, ProviderType
    from fichero_server.workflows import activity_models

    app_db.save_provider(Provider(id="p-or", name="OR", provider_type=ProviderType("openrouter")))
    _serve(monkeypatch, {"https://api.openai.com/v1/models": _Reply(401),
                         "https://openrouter.ai/api/v1/auth/key": _Reply(401)})
    assert client.get("/api/providers/openrouter/account").json() is None
    done = client.post("/api/providers/openrouter/probe")
    assert done.status_code == 200 and done.json()["account"] == "needs-key"
    assert client.get("/api/providers/openrouter/account").json()["account"] == "needs-key"
    monkeypatch.setattr(activity_models, "models", lambda db, **kw: [])
    place = next(p for p in client.get("/api/activity/models").json()["places"] if p["provider"] == "OpenRouter")
    assert place["account"] == "needs-key" and place["probe"]["note"] == "OpenRouter refused the key"


def test_a_local_provider_has_no_account_to_probe(client):
    assert client.post("/api/providers/ollama/probe").status_code == 404
