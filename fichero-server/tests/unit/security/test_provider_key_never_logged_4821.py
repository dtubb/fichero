"""#4821 (`keys.key-never-in-logs`): a provider key value never reaches a log record, on the route path
(`set_provider_api_key_impl`) or the keychain write, including when `/usr/bin/security` fails and echoes its input."""
from __future__ import annotations

import logging

import pytest
from fastapi import HTTPException

from fichero_server.api.routes.ai import provider_keys as route
from fichero_server.security import keychain

SECRET = 'sk-DO-NOT-LOG-ME-"quoted"-\\slash'


@pytest.fixture
def macos(monkeypatch):
    monkeypatch.setattr(keychain, "_is_macos", lambda: True)
    monkeypatch.setattr(keychain, "_invalidate_llm_api_key_cache", lambda provider: None)


def _echoing_security(returncode):
    def run(*args, input_data=None, **kwargs):
        # `security -i` reports a bad command line by quoting it back, key included.
        return returncode, "", f"security: syntax error in: {input_data or ' '.join(args)}"
    return run


def _assert_clean(caplog):
    assert caplog.records, "the write must leave a diagnostic line"
    for record in caplog.records:
        text = record.getMessage()
        assert SECRET not in text
        assert SECRET.replace("\\", "\\\\").replace('"', '\\"') not in text


def test_a_failed_keychain_write_never_logs_the_key_even_when_security_echoes_it(macos, monkeypatch, caplog):
    monkeypatch.setattr(keychain, "_run_security", _echoing_security(1))
    with caplog.at_level(logging.DEBUG):
        assert keychain.set_api_key("openai", SECRET) is False
    _assert_clean(caplog)


def test_a_failed_keychain_delete_never_logs_the_key(macos, monkeypatch, caplog):
    monkeypatch.setattr(keychain, "_run_security", _echoing_security(1))
    with caplog.at_level(logging.DEBUG):
        keychain.delete_api_key("openai")
    for record in caplog.records:
        assert SECRET not in record.getMessage()


def test_the_route_impl_never_logs_the_key_on_success_or_failure(monkeypatch, caplog):
    monkeypatch.setattr(route, "keychain_available", lambda: True)
    monkeypatch.setattr(route, "check_provider_api_key", lambda provider, key: None)
    monkeypatch.setattr(route, "set_api_key", lambda provider, key: True)
    with caplog.at_level(logging.DEBUG):
        route.set_provider_api_key_impl("openai", SECRET)
    _assert_clean(caplog)

    caplog.clear()
    monkeypatch.setattr(route, "set_api_key", lambda provider, key: False)
    with caplog.at_level(logging.DEBUG), pytest.raises(HTTPException):
        route.set_provider_api_key_impl("openai", SECRET)
    _assert_clean(caplog)
