"""`sharing.multiuser-switch-only-from-the-socket` (#9441): the audited action `sharing.set_multiuser` is reached by
`POST /api/actions/invoke` and by the undo routes as well as by `PUT /api/pair/multiuser`; every one of them refuses
any transport but the engine's Unix socket (403), the start-up credential over TCP included."""
from __future__ import annotations

from fichero_server.security import accounts
from tests.signed_in import mac_app_client, tcp_app_client
from tests.unit.security.test_sharing_probe_2026_10_01 import harness  # noqa: F401  # the probe's fixture

# ruff: noqa: F811  -- pytest fixtures are passed by name

INVOKE = {"name": "sharing.set_multiuser", "params": {"enabled": False}}


def _owner(harness, monkeypatch):
    monkeypatch.delenv("FICHERO_MULTIUSER", raising=False)
    return harness.app_db.create_user(username="owner", display_name="Owner",
                                      password_hash=accounts.hash_password("random-" * 5), is_owner=True)


def test_invoke_over_tcp_is_refused_and_over_the_socket_is_allowed(harness, monkeypatch):
    _owner(harness, monkeypatch)
    over_tcp = tcp_app_client(harness).post("/api/actions/invoke", json=INVOKE)
    assert over_tcp.status_code == 403, over_tcp.text
    assert "this Mac's own app" in over_tcp.text
    assert harness.app_db.get_setting("multiuser.enabled") is None, "nothing was written"

    over_socket = mac_app_client(harness).post("/api/actions/invoke", json=INVOKE)
    assert over_socket.status_code == 200, over_socket.text
    assert harness.app_db.get_setting("multiuser.enabled") == "false"


def test_undo_and_redo_of_the_switch_over_tcp_are_refused(harness, monkeypatch):
    _owner(harness, monkeypatch)
    done = mac_app_client(harness).post("/api/actions/invoke", json=INVOKE)
    assert done.status_code == 200, done.text
    audit_id = done.json()["audit_id"]

    tcp = tcp_app_client(harness)
    assert tcp.post(f"/api/actions/audit/{audit_id}/undo").status_code == 403
    assert tcp.post("/api/actions/audit/undo", json={"audit_ids": [audit_id]}).status_code == 403
    undone = mac_app_client(harness).post(f"/api/actions/audit/{audit_id}/undo")
    assert undone.status_code == 200, undone.text
    assert tcp.post(f"/api/actions/audit/{undone.json()['audit_id']}/undo").status_code == 403, "the redo too"
