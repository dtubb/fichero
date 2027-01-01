"""`sharing.multiuser-switch-only-from-the-socket` (#9441): the audited action `sharing.set_multiuser` is reached by
`POST /api/actions/invoke` and by the undo routes as well as by `PUT /api/pair/multiuser`; every one of them refuses
any transport but the engine's Unix socket (403), the start-up credential over TCP included."""
from __future__ import annotations

from fichero_server.security import accounts
from fichero_server.security.multiuser import OWNER_PASSWORD_SET_KEY
from tests.signed_in import mac_app_client, signed_in_client, tcp_app_client, uds_client
from tests.unit.security.test_sharing_probe_2026_10_01 import _login, _multiuser_on, harness  # noqa: F401  # the probe's fixture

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


def test_the_owners_password_is_set_only_over_the_socket(harness, monkeypatch):
    """`PATCH /api/users/{id}` with a password for an owner: the owner's own session over TCP is refused (403, nothing
    changed), the same session over the socket works; a non-owner's password is not held to the socket (test_new_password_length_is_the_engines_757.py)."""
    owner = _owner(harness, monkeypatch)
    who = signed_in_client(harness, owner)
    before = harness.app_db.get_user(owner.id).password_hash

    over_tcp = harness.client().patch(f"/api/users/{owner.id}", json={"password": "a chosen one"}, headers=who.headers)
    assert over_tcp.status_code == 403, over_tcp.text
    assert "this Mac's own app" in over_tcp.text
    assert harness.app_db.get_user(owner.id).password_hash == before, "nothing was written"

    over_socket = uds_client(harness).patch(f"/api/users/{owner.id}", json={"password": "a chosen one"}, headers=who.headers)
    assert over_socket.status_code == 200, over_socket.text
    assert harness.app_db.get_user(owner.id).password_hash != before


def _multiuser_owner(harness, monkeypatch):
    """Multi-user on, with an owner, alice and bob; the owner's bearer headers."""
    _multiuser_on(harness, monkeypatch)
    return {"Authorization": f"Bearer {_login(harness, 'owner')}"}


def _alice(harness):
    return next(u for u in harness.app_db.list_users() if u.username == "alice")


def test_making_someone_owner_and_setting_their_password_in_one_patch_is_socket_only(harness, monkeypatch):
    """A PATCH that sets `password` and `is_owner: true` on a non-owner makes an owner's password: same rule, same 403 over TCP."""
    headers = _multiuser_owner(harness, monkeypatch)
    alice = _alice(harness)
    body = {"password": "a chosen one", "is_owner": True}

    over_tcp = harness.client().patch(f"/api/users/{alice.id}", json=body, headers=headers)
    assert over_tcp.status_code == 403 and "can make someone an owner" in over_tcp.text, over_tcp.text
    after = harness.app_db.get_user(alice.id)
    assert after.password_hash == alice.password_hash and not after.is_owner, "nothing was written"

    over_socket = uds_client(harness).patch(f"/api/users/{alice.id}", json=body, headers=headers)
    assert over_socket.status_code == 200, over_socket.text
    assert harness.app_db.get_user(alice.id).is_owner


def test_promoting_someone_to_owner_is_socket_only_even_without_a_password(harness, monkeypatch):
    """Create a non-owner with a chosen password, then promote them: two requests must not do what one may not."""
    headers = _multiuser_owner(harness, monkeypatch)
    alice = _alice(harness)

    over_tcp = harness.client().patch(f"/api/users/{alice.id}", json={"is_owner": True}, headers=headers)
    assert over_tcp.status_code == 403 and "can make someone an owner" in over_tcp.text, over_tcp.text
    assert not harness.app_db.get_user(alice.id).is_owner, "nothing was written"

    over_socket = uds_client(harness).patch(f"/api/users/{alice.id}", json={"is_owner": True}, headers=headers)
    assert over_socket.status_code == 200, over_socket.text
    assert harness.app_db.get_user(alice.id).is_owner


def test_creating_an_owner_is_socket_only(harness, monkeypatch):
    headers = _multiuser_owner(harness, monkeypatch)
    body = {"username": "cy", "display_name": "Cy", "password": "a chosen one", "is_owner": True}

    over_tcp = harness.client().post("/api/users", json=body, headers=headers)
    assert over_tcp.status_code == 403 and "can make someone an owner" in over_tcp.text, over_tcp.text
    assert all(u.username != "cy" for u in harness.app_db.list_users()), "nothing was written"

    over_socket = uds_client(harness).post("/api/users", json=body, headers=headers)
    assert over_socket.status_code == 200, over_socket.text
    assert over_socket.json()["is_owner"]


def test_creating_a_non_owner_then_promoting_them_over_tcp_cannot_make_an_owner(harness, monkeypatch):
    headers = _multiuser_owner(harness, monkeypatch)
    made = harness.client().post("/api/users", json={"username": "cy", "display_name": "Cy", "password": "a chosen one"}, headers=headers)
    assert made.status_code == 200 and not made.json()["is_owner"], made.text

    promoted = harness.client().patch(f"/api/users/{made.json()['id']}", json={"is_owner": True}, headers=headers)
    assert promoted.status_code == 403, promoted.text
    assert not harness.app_db.get_user(made.json()["id"]).is_owner


def test_an_owner_made_with_a_password_over_the_socket_counts_as_having_chosen_one(harness, monkeypatch):
    """The combined request records the owner's password (`note_owner_password_set`), as the password-only one does."""
    headers = _multiuser_owner(harness, monkeypatch)
    alice = _alice(harness)
    before = harness.app_db.get_setting(OWNER_PASSWORD_SET_KEY)
    done = uds_client(harness).patch(f"/api/users/{alice.id}", json={"password": "a chosen one", "is_owner": True}, headers=headers)
    assert done.status_code == 200, done.text
    assert before is None and harness.app_db.get_setting(OWNER_PASSWORD_SET_KEY) == "true"
