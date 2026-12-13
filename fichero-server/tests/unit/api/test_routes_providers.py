"""Tests for LLM provider management routes.

Providers are the LiteLLM-backed LLM backends users configure (Anthropic,
OpenAI, Ollama, etc.). Routes handle: catalog discovery (read-only, no
external calls), provider CRUD (stored in app_db), and library provider refs.
Complex endpoints (api-key, model test) are excluded — they require live
external APIs.
"""

import pytest
from unittest.mock import AsyncMock, patch

from fichero_server.models import Provider, ProviderType
from fichero_server.api.routes.ai.providers import get_app_database


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def use_test_app_db(app_db, monkeypatch):
    """Override the get_app_database FastAPI dependency with test app_db."""
    from fichero_server.api.main import app
    app.dependency_overrides[get_app_database] = lambda: app_db
    yield
    app.dependency_overrides.pop(get_app_database, None)


def _make_provider(app_db, name: str = "Test Provider", ptype: str = "anthropic") -> Provider:
    p = Provider(
        name=name,
        provider_type=ProviderType(ptype),
        enabled=True,
    )
    app_db.save_provider(p)
    return p


# ---------------------------------------------------------------------------
# GET /api/providers/catalog
# ---------------------------------------------------------------------------


class TestProviderCatalog:
    def test_returns_catalog_list(self, client):
        r = client.get("/api/providers/catalog")
        assert r.status_code == 200
        data = r.json()["items"]
        assert isinstance(data, list)
        assert len(data) > 0  # At least one built-in provider

    def test_catalog_has_required_fields(self, client):
        r = client.get("/api/providers/catalog")
        assert r.status_code == 200
        first = r.json()["items"][0]
        assert "type" in first
        assert "name" in first
        assert "is_local" in first

    def test_catalog_specific_provider(self, client):
        r = client.get("/api/providers/catalog/anthropic")
        assert r.status_code == 200
        data = r.json()
        assert data["type"] == "anthropic"

    def test_catalog_unknown_provider_returns_404(self, client):
        r = client.get("/api/providers/catalog/does-not-exist")
        assert r.status_code == 404


class TestAppleAvailability:
    def test_reports_available_probe(self, client):
        with patch(
            "fichero_server.api.routes.ai.providers.probe_apple_intelligence_bridge",
            new=AsyncMock(return_value=(True, None)),
        ):
            r = client.get("/api/providers/apple/availability")
        assert r.status_code == 200
        assert r.json() == {"available": True, "reason": None}

    def test_reports_bridge_failure_reason(self, client):
        with patch(
            "fichero_server.api.routes.ai.providers.probe_apple_intelligence_bridge",
            new=AsyncMock(return_value=(False, "fm-bridge binary not found")),
        ):
            r = client.get("/api/providers/apple/availability")
        assert r.status_code == 200
        assert r.json() == {
            "available": False,
            "reason": "fm-bridge binary not found",
        }


class TestProviderKeysAndConnection:
    def test_local_provider_api_key_status_reports_true_without_key_lookup(self, client):
        with patch(
            "fichero_server.api.routes.ai.provider_keys.api_key_state",
            side_effect=AssertionError("local provider should not probe key presence"),
        ), patch(
            "fichero_server.api.routes.ai.provider_keys.has_supplied_api_key",
            side_effect=AssertionError("local provider should not probe supplied keys"),
        ), patch(
            "fichero_server.api.routes.ai.provider_keys.keychain_available",
            return_value=False,
        ):
            response = client.get("/api/providers/apple/api-key/status")

        assert response.status_code == 200
        body = {k: v for k, v in response.json().items() if v is not None}
        assert body == {
            "provider_type": "apple",
            "has_api_key": True,
            "key_state": "found",
            "is_local": True,
            "keychain_available": False,
        }

    def test_openai_connection_without_api_key_fails_loudly(self, client):
        with patch(
            "fichero_server.api.routes.ai.provider_keys.get_api_key",
            return_value=None,
        ):
            response = client.post("/api/providers/openai/test")

        assert response.status_code == 200
        assert response.json()["success"] is False
        assert response.json()["message"] == "No API key configured"
        assert response.json()["provider_type"] == "openai"

    def test_a_key_the_app_just_supplied_is_the_key_the_test_uses(self, client):
        # #6588: the app saves a key (held in memory only, never the engine's keychain) and tests it at once; the
        # test must read the lookup a call uses, or it answers "No API key configured" for a key that was just saved.
        from fichero_server.security.provider_keys import forget_api_key, supply_api_key

        seen: list[str] = []

        async def probe(_client, _start, provider_type, _url, _label, api_key):
            seen.append(api_key)
            return {"success": True, "provider_type": provider_type, "message": "ok", "verified": True}

        supply_api_key("mistral", "SENTINEL-SUPPLIED-NOT-A-KEY")
        try:
            with patch("fichero_server.security.keychain.get_api_key", return_value=None), patch(
                "fichero_server.api.routes.ai.provider_keys._probe_bearer_models", side_effect=probe
            ):
                response = client.post("/api/providers/mistral/test")
        finally:
            forget_api_key("mistral")

        assert response.status_code == 200
        assert response.json()["message"] != "No API key configured"
        assert seen == ["SENTINEL-SUPPLIED-NOT-A-KEY"]


# ---------------------------------------------------------------------------
# GET /api/providers
# ---------------------------------------------------------------------------


_LOCAL_RUNTIME_TYPES = {"omlx", "spacy", "kraken", "whisper"}


class TestListProviders:
    def test_the_on_device_runtimes_are_always_present(self, client):
        # Daniel's "on by default": with NO configured providers, the four
        # on-device runtimes still come back as enabled rows so the user never
        # has to "add" them.
        r = client.get("/api/providers")
        assert r.status_code == 200
        by_type = {item["provider_type"] for item in r.json()["items"]}
        assert _LOCAL_RUNTIME_TYPES <= by_type
        for item in r.json()["items"]:
            if item["provider_type"] in _LOCAL_RUNTIME_TYPES:
                assert item["enabled"] is True
                assert item["has_api_key"] is True  # no key required

    def test_returns_configured_providers_alongside_the_runtimes(self, client, app_db):
        _make_provider(app_db, "Claude Provider")
        r = client.get("/api/providers")
        assert r.status_code == 200
        names = [item["name"] for item in r.json()["items"]]
        assert "Claude Provider" in names
        # The four runtimes are here too.
        assert _LOCAL_RUNTIME_TYPES <= {i["provider_type"] for i in r.json()["items"]}

    def test_a_configured_local_runtime_is_not_duplicated(self, client, app_db):
        # If the user has a real oMLX row, the synthetic always-present one must
        # be skipped — exactly one oMLX row, not two.
        _make_provider(app_db, "My oMLX", ptype="omlx")
        r = client.get("/api/providers")
        omlx_rows = [i for i in r.json()["items"] if i["provider_type"] == "omlx"]
        assert len(omlx_rows) == 1
        assert omlx_rows[0]["name"] == "My oMLX"

    def test_synthetic_local_provider_is_gettable_by_id(self, client):
        # The read path agrees with the list: GET /providers/local-<type>
        # resolves instead of 404ing.
        r = client.get("/api/providers/local-spacy")
        assert r.status_code == 200
        body = r.json()
        assert body["id"] == "local-spacy"
        assert body["provider_type"] == "spacy"
        assert body["enabled"] is True

    def test_unknown_local_or_missing_id_still_404s(self, client):
        assert client.get("/api/providers/local-nonsense").status_code == 404
        assert client.get("/api/providers/does-not-exist").status_code == 404


# ---------------------------------------------------------------------------
# POST /api/providers
# ---------------------------------------------------------------------------


class TestCreateProvider:
    def test_create_provider(self, client):
        with patch("fichero_server.api.routes.ai.providers.supply_api_key"):
            r = client.post("/api/providers", json={
                "name": "My Anthropic",
                "provider_type": "anthropic",
                "api_key": "sk-ant-test-key-123456",
            })
        assert r.status_code == 200
        data = r.json()
        assert data["provider_type"] == "anthropic"
        assert "id" in data

    def test_invalid_provider_type_returns_400(self, client):
        r = client.post("/api/providers", json={
            "name": "Bad",
            "provider_type": "made-up-llm",
        })
        assert r.status_code == 400


# ---------------------------------------------------------------------------
# GET /api/providers/{provider_id}
# ---------------------------------------------------------------------------


class TestGetProvider:
    def test_get_existing(self, client, app_db):
        p = _make_provider(app_db)
        r = client.get(f"/api/providers/{p.id}")
        assert r.status_code == 200
        assert r.json()["id"] == p.id

    def test_get_missing_returns_404(self, client):
        r = client.get("/api/providers/no-such-id")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# PATCH /api/providers/{provider_id}
# ---------------------------------------------------------------------------


class TestPatchProvider:
    def test_patch_name(self, client, app_db):
        p = _make_provider(app_db, "Old Name")
        r = client.patch(f"/api/providers/{p.id}", json={"name": "New Name"})
        assert r.status_code == 200
        assert r.json()["name"] == "New Name"

    def test_patch_missing_returns_404(self, client):
        r = client.patch("/api/providers/no-such-id", json={"name": "x"})
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# DELETE /api/providers/{provider_id}
# ---------------------------------------------------------------------------


class TestDeleteProvider:
    def test_delete_removes_provider(self, client, app_db):
        p = _make_provider(app_db)
        r = client.delete(f"/api/providers/{p.id}")
        assert r.status_code == 200
        r2 = client.get(f"/api/providers/{p.id}")
        assert r2.status_code == 404

    def test_delete_missing_returns_404(self, client):
        r = client.delete("/api/providers/no-such-id")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# GET /api/providers/refs
# ---------------------------------------------------------------------------


class TestProviderRefs:
    def test_empty_refs_list(self, client):
        r = client.get("/api/providers/refs")
        assert r.status_code == 200
        assert r.json()["items"] == []
