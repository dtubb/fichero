"""#8111: a key saved for OpenRouter makes the provider ready, and a cloud provider is not created without one.

The Models window's add page created OpenRouter with no key; the engine refuses that with "requires an API key"
and the pasted key never reached it. The app now sends the key with the create, and the engine, given a key, adds
the provider and reports it ready. Keys here are made up, never real.
"""

import pytest

from fichero_server.api.routes.ai.providers import get_app_database
from fichero_server.security.provider_keys import forget_api_key

_MADE_UP_KEY = "sk-or-v1-SENTINEL-NOT-A-KEY-9f3a"


@pytest.fixture(autouse=True)
def use_test_app_db(app_db):
    from fichero_server.api.main import app

    app.dependency_overrides[get_app_database] = lambda: app_db
    yield
    app.dependency_overrides.pop(get_app_database, None)
    forget_api_key("openrouter")


def test_a_cloud_provider_created_without_a_key_is_refused(client):
    response = client.post("/api/providers", json={"provider_type": "openrouter"})

    assert response.status_code == 400
    assert "requires an API key" in response.json()["detail"]


def test_a_key_saved_for_openrouter_makes_the_provider_ready(client):
    created = client.post(
        "/api/providers", json={"provider_type": "openrouter", "api_key": _MADE_UP_KEY}
    )
    assert created.status_code == 200

    listed = client.get("/api/providers").json()["items"]
    openrouter = [item for item in listed if item["provider_type"] == "openrouter"]
    assert len(openrouter) == 1
    assert openrouter[0]["has_api_key"] is True

    status = client.get("/api/providers/openrouter/api-key/status").json()
    assert status["has_api_key"] is True
    assert status["key_state"] == "found"
