"""`sharing.share.says-why-no-link` (#9434): an engine on a socket with no TCP+TLS listener says so in
`GET /api/pair/sharing`, so the Share sheet can name the setting instead of waiting for a link that cannot come."""
from __future__ import annotations

from tests.unit.transport.test_sharing_state_and_multiuser_switch_to_spec import _owner
from tests.unit.transport.test_two_macs_end_to_end_to_spec import two_macs  # noqa: F401

# ruff: noqa: F811  -- pytest fixtures are passed by name


def test_a_socket_only_engine_reports_no_network_listener(two_macs, monkeypatch):
    monkeypatch.setenv("FICHERO_UDS_PATH", "/tmp/fichero-test.sock")
    monkeypatch.delenv("FICHERO_TCP_TLS_ALSO", raising=False)
    body = two_macs["a"].get("/api/pair/sharing", headers=_owner(two_macs["a"])).json()
    assert body["network_listener"] is False


def test_an_engine_with_tcp_tls_also_reports_a_network_listener(two_macs, monkeypatch):
    monkeypatch.setenv("FICHERO_UDS_PATH", "/tmp/fichero-test.sock")
    monkeypatch.setenv("FICHERO_TCP_TLS_ALSO", "1")
    body = two_macs["a"].get("/api/pair/sharing", headers=_owner(two_macs["a"])).json()
    assert body["network_listener"] is True


def test_an_engine_with_no_socket_reports_a_network_listener(two_macs, monkeypatch):
    monkeypatch.delenv("FICHERO_UDS_PATH", raising=False)
    monkeypatch.delenv("FICHERO_TCP_TLS_ALSO", raising=False)
    body = two_macs["a"].get("/api/pair/sharing", headers=_owner(two_macs["a"])).json()
    assert body["network_listener"] is True


def test_the_state_builder_reports_the_same_without_the_route(monkeypatch):
    from unittest.mock import MagicMock

    from fichero_server.api.routes.auth.pairing import _sharing_state

    app_db = MagicMock()
    app_db.list_users.return_value = []
    app_db.list_devices.return_value = []
    monkeypatch.setenv("FICHERO_UDS_PATH", "/tmp/fichero-test.sock")
    monkeypatch.delenv("FICHERO_TCP_TLS_ALSO", raising=False)
    assert _sharing_state(app_db).network_listener is False
    monkeypatch.setenv("FICHERO_TCP_TLS_ALSO", "1")
    assert _sharing_state(app_db).network_listener is True
