"""One key store: an app-supplied key is what every surface reads (#5369, #5882).

Spec: docs/contributor_manual/specs/ai/ai-settings.md (keys.status-sees-supplied-keys).
"""

from __future__ import annotations

import pytest

from fichero_server.security import keychain, provider_keys
from fichero_server.security.keychain import KeychainLookup, ProviderKeyState


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    provider_keys._SUPPLIED.clear()
    keychain.forget_cached_lookups()
    monkeypatch.setattr(keychain, "_is_macos", lambda: True)
    yield
    provider_keys._SUPPLIED.clear()
    keychain.forget_cached_lookups()


def _keychain_says(monkeypatch, state, detail=None):
    monkeypatch.setattr(keychain, "_read_api_key", lambda p: KeychainLookup(state=state, detail=detail))


def test_a_saved_key_reads_as_saved_without_a_restart(monkeypatch):
    _keychain_says(monkeypatch, ProviderKeyState.ABSENT)
    assert provider_keys.has_api_key("openai") is False
    provider_keys.supply_api_key("openai", "sk-1")
    assert provider_keys.has_api_key("openai") is True


def test_a_deleted_key_reads_as_missing_at_once(monkeypatch):
    _keychain_says(monkeypatch, ProviderKeyState.ABSENT)
    provider_keys.supply_api_key("openai", "sk-1")
    assert provider_keys.has_api_key("openai") is True
    provider_keys.forget_api_key("openai")
    assert provider_keys.has_api_key("openai") is False


def test_a_keychain_delete_drops_the_cached_found_answer_at_once(monkeypatch):
    _keychain_says(monkeypatch, ProviderKeyState.FOUND)
    monkeypatch.setattr(keychain, "_read_api_key", lambda p: KeychainLookup(state=ProviderKeyState.FOUND, key="k"))
    assert keychain.api_key_state("openai").is_found
    monkeypatch.setattr(keychain, "_run_security", lambda *a, **k: (0, "", ""))
    monkeypatch.setattr(keychain, "_read_api_key", lambda p: KeychainLookup(state=ProviderKeyState.ABSENT))
    keychain.delete_api_key("openai")
    assert keychain.api_key_state("openai").state is ProviderKeyState.ABSENT


def test_an_unreadable_item_says_so(monkeypatch):
    _keychain_says(monkeypatch, ProviderKeyState.UNREADABLE, "security exited 36")
    state = keychain.api_key_state("openai")
    assert state.state is ProviderKeyState.UNREADABLE and "36" in state.detail
    assert provider_keys.has_api_key("openai") is False


def test_add_provider_writes_the_app_store_only(monkeypatch):
    from fichero_server.api.routes.ai import providers as routes

    written = []
    monkeypatch.setattr(keychain, "set_api_key", lambda p, k: written.append((p, k)) or True)
    routes.supply_api_key("openai", "sk-added")
    assert provider_keys.supplied_api_key("openai") == "sk-added"
    assert written == []
    assert not hasattr(routes, "set_api_key") and not hasattr(routes, "delete_api_key")


def test_after_a_restart_the_apps_resupply_reads_the_key_again(monkeypatch):
    _keychain_says(monkeypatch, ProviderKeyState.ABSENT)
    provider_keys.supply_api_key("openai", "sk-1")
    assert provider_keys.has_api_key("openai") is True
    provider_keys._SUPPLIED.clear()  # a new engine process starts with nothing supplied
    assert provider_keys.has_api_key("openai") is False
    provider_keys.supply_api_key("openai", "sk-1")  # the app re-supplies from its Keychain at connect
    assert provider_keys.supplied_api_key("openai") == "sk-1"
    assert provider_keys.has_api_key("openai") is True
