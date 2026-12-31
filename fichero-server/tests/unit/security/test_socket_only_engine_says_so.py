"""`sharing.share.says-why-no-link` (#9434): an engine that bound no TCP listener says so in
`GET /api/pair/sharing`, so the Share sheet can name the setting instead of waiting for a link that cannot come."""
from __future__ import annotations

from fichero_server.api import transport_diagnostics
from tests.unit.transport.test_sharing_state_and_multiuser_switch_to_spec import _owner
from tests.unit.transport.test_two_macs_end_to_end_to_spec import two_macs  # noqa: F401

# ruff: noqa: F811  -- pytest fixtures are passed by name


def test_a_socket_only_engine_reports_no_network_listener(two_macs, monkeypatch):
    monkeypatch.setattr(transport_diagnostics, "_BOUND_TCP", [])
    body = two_macs["a"].get("/api/pair/sharing", headers=_owner(two_macs["a"])).json()
    assert body["network_listener"] is False


def test_an_engine_with_tcp_tls_also_reports_a_network_listener(two_macs, monkeypatch):
    monkeypatch.setattr(transport_diagnostics, "_BOUND_TCP", ["192.168.1.5"])
    body = two_macs["a"].get("/api/pair/sharing", headers=_owner(two_macs["a"])).json()
    assert body["network_listener"] is True


def test_an_engine_with_no_socket_reports_a_network_listener(two_macs, monkeypatch):
    monkeypatch.setattr(transport_diagnostics, "_BOUND_TCP", None)  # an engine that recorded nothing is not judged
    body = two_macs["a"].get("/api/pair/sharing", headers=_owner(two_macs["a"])).json()
    assert body["network_listener"] is True


def test_the_state_builder_reports_the_same_without_the_route(monkeypatch):
    from unittest.mock import MagicMock

    from fichero_server.api.routes.auth.pairing import _sharing_state

    app_db = MagicMock()
    app_db.list_users.return_value = []
    app_db.list_devices.return_value = []
    monkeypatch.setattr(transport_diagnostics, "_BOUND_TCP", [])
    assert _sharing_state(app_db).network_listener is False
    monkeypatch.setattr(transport_diagnostics, "_BOUND_TCP", ["127.0.0.1"])
    assert _sharing_state(app_db).network_listener is True
