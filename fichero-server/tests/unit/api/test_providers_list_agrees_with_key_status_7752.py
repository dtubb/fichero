"""#7752: the providers list and the key-status route answer the same for a key held only in the keychain.

Spec: docs/contributor_manual/specs/ui/windows-models-recipes-training.md (models.providers.detail).
"""

import pytest

from fichero_server.api.routes.ai.providers import get_app_database
from fichero_server.security import keychain, provider_keys
from fichero_server.security.keychain import KeychainLookup, ProviderKeyState


@pytest.fixture(autouse=True)
def use_test_app_db(app_db, monkeypatch):
    from fichero_server.api.main import app

    app.dependency_overrides[get_app_database] = lambda: app_db
    provider_keys._SUPPLIED.clear()
    keychain.forget_cached_lookups()
    monkeypatch.setattr(keychain, "_is_macos", lambda: True)
    yield
    app.dependency_overrides.pop(get_app_database, None)
    provider_keys._SUPPLIED.clear()
    keychain.forget_cached_lookups()


def _listed(client):
    items = client.get("/api/providers").json()["items"]
    return [i for i in items if i["provider_type"] == "openrouter"]


def test_a_keychain_held_key_counts_in_the_list_as_in_the_status(client, monkeypatch):
    created = client.post(
        "/api/providers", json={"provider_type": "openrouter", "api_key": "sk-or-v1-SENTINEL-NOT-A-KEY"}
    )
    assert created.status_code == 200
    # The key now lives only in the keychain, as after a relaunch.
    provider_keys._SUPPLIED.clear()
    keychain.forget_cached_lookups()
    monkeypatch.setattr(
        keychain, "_read_api_key", lambda p: KeychainLookup(state=ProviderKeyState.FOUND, key="k")
    )

    status = client.get("/api/providers/openrouter/api-key/status").json()
    listed = _listed(client)

    assert status["has_api_key"] is True and status["key_state"] == "found"
    assert len(listed) == 1
    assert listed[0]["has_api_key"] is True
