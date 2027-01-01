from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import importlib

import pytest
from fastapi.testclient import TestClient

from fichero_server.core.timeutil import utc_now
from fichero_server.security import accounts
from fichero_server.actions import registry
from fichero_server.api.auth import initialize_token
from fichero_server.api.routes.auth import accounts as auth_accounts
from fichero_server.api.routes.auth import pairing


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, username: str, password: str) -> str:
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return response.json()["session_token"]


def _enable_multiuser(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FICHERO_MULTIUSER", "1")


def _disable_multiuser(monkeypatch: pytest.MonkeyPatch) -> None:
    # multiuser is default-ON (fichero/multiuser.py), so `delenv` is a no-op —
    # it would leave multiuser enabled. Set the explicit off-switch instead.
    # (Mirrors the 6be649fd fix to test_authz_acl.py for the same class.)
    monkeypatch.setenv("FICHERO_MULTIUSER", "0")


@pytest.fixture(autouse=True)
def clear_pairing_state():
    auth_accounts._LOGIN_ATTEMPTS_BY_IP.clear()
    auth_accounts._LOGIN_ATTEMPTS_BY_ACCOUNT.clear()
    pairing._PAIRING_CODES.clear()
    pairing._PAIRING_ATTEMPTS.clear()
    yield
    auth_accounts._LOGIN_ATTEMPTS_BY_IP.clear()
    auth_accounts._LOGIN_ATTEMPTS_BY_ACCOUNT.clear()
    pairing._PAIRING_CODES.clear()
    pairing._PAIRING_ATTEMPTS.clear()


@contextmanager
def _client_for_address(app_db, client_addr: tuple[str, int] = ("testclient", 50000)):
    import fichero_server.api.main as api_main

    api_main = importlib.reload(api_main)
    from fichero_server.api.routes.ai.providers import get_app_database

    api_main.app.dependency_overrides[get_app_database] = lambda: app_db
    with TestClient(api_main.app, client=client_addr) as test_client:
        yield test_client
    api_main.app.dependency_overrides.clear()


@pytest.fixture
def client(app_db, monkeypatch):
    monkeypatch.setenv("FICHERO_DISABLE_AUTH", "0")
    import fichero_server.api.main as api_main

    api_main = importlib.reload(api_main)
    from fichero_server.api.routes.ai.providers import get_app_database

    api_main.app.dependency_overrides[get_app_database] = lambda: app_db
    with TestClient(api_main.app) as test_client:
        yield test_client
    api_main.app.dependency_overrides.clear()
    monkeypatch.setenv("FICHERO_DISABLE_AUTH", "1")
    importlib.reload(api_main)


def test_bootstrap_first_user_creates_owner(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)

    response = client.post(
        "/api/users",
        headers=_bearer(initialize_token()),
        json={
            "username": "owner",
            "display_name": "Owner",
            "password": "password-1",
            "is_owner": False,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "owner"
    assert data["is_owner"] is True
    assert app_db.get_user_by_username("owner").is_owner is True


def test_fresh_local_bootstrap_identity_creates_owner_without_onboarding(
    client, app_db, monkeypatch
):
    monkeypatch.delenv("FICHERO_MULTIUSER", raising=False)

    response = client.get("/api/auth/identity", headers=_bearer(initialize_token()))

    assert response.status_code == 200
    assert response.json()["auth_kind"] == "bootstrap"
    assert response.json()["user"] == {
        "id": app_db.get_user_by_username("owner").id,
        "username": "owner",
        "display_name": "Owner",
        "is_owner": True,
    }
    assert response.json()["is_owner_access"] is True


def test_login_success_returns_session_and_me(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("correct horse battery staple"),
        is_owner=True,
    )
    app_db.create_user(
        username="bob",
        display_name="Bob",
        password_hash=accounts.hash_password("correct horse battery staple"),
        is_owner=False,
    )

    response = client.post(
        "/api/auth/login",
        json={
            "username": "alice",
            "password": "correct horse battery staple",
            "device_label": "MacBook Pro",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["user"]["username"] == "alice"
    assert payload["session_token"]

    me = client.get("/api/auth/me", headers=_bearer(payload["session_token"]))
    assert me.status_code == 200
    assert me.json()["username"] == "alice"

    identity = client.get("/api/auth/identity", headers=_bearer(payload["session_token"]))
    assert identity.status_code == 200
    assert identity.json() == {
        "multiuser_enabled": True,
        "auth_kind": "session",
        "client": None,
        "user": {
            "id": app_db.get_user_by_username("alice").id,
            "username": "alice",
            "display_name": "Alice",
            "is_owner": True,
        },
        "is_owner_access": True,
    }


def test_login_unknown_user_and_bad_password_both_return_401(
    client, app_db, monkeypatch
):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("correct horse battery staple"),
        is_owner=True,
    )

    missing = client.post(
        "/api/auth/login",
        json={"username": "missing", "password": "whatever"},
    )
    wrong = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "wrong-password"},
    )

    assert missing.status_code == 401
    assert wrong.status_code == 401


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("alice", "wrong-password"),
        ("missing", "anything"),
    ],
)
def test_login_rejects_bad_credentials(client, app_db, monkeypatch, username, password):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("correct horse battery staple"),
        is_owner=True,
    )

    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )

    assert response.status_code == 401


def test_login_rate_limit_locks_sixth_attempt(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("correct horse battery staple"),
        is_owner=True,
    )

    for _ in range(auth_accounts.LOGIN_RATE_LIMIT):
        response = client.post(
            "/api/auth/login",
            json={"username": "alice", "password": "wrong-password"},
        )
        assert response.status_code == 401

    locked = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "wrong-password"},
    )

    assert locked.status_code == 429
    assert locked.headers["retry-after"].isdigit()


def test_successful_login_resets_rate_limit_counter(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )

    for _ in range(auth_accounts.LOGIN_RATE_LIMIT - 1):
        response = client.post(
            "/api/auth/login",
            json={"username": "alice", "password": "wrong-password"},
        )
        assert response.status_code == 401

    assert auth_accounts._LOGIN_ATTEMPTS_BY_ACCOUNT["alice"]

    success = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "password"},
    )

    assert success.status_code == 200
    assert "alice" not in auth_accounts._LOGIN_ATTEMPTS_BY_ACCOUNT

    follow_up = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "wrong-password"},
    )
    assert follow_up.status_code == 401


def test_login_lockout_applies_per_account_and_per_ip(app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    app_db.create_user(
        username="bob",
        display_name="Bob",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )

    with _client_for_address(app_db, ("198.51.100.10", 5000)) as ip_one:
        for _ in range(auth_accounts.LOGIN_RATE_LIMIT):
            response = ip_one.post(
                "/api/auth/login",
                json={"username": "alice", "password": "wrong-password"},
            )
            assert response.status_code == 401

        same_account_new_ip = None
        with _client_for_address(app_db, ("198.51.100.11", 5000)) as ip_two:
            same_account_new_ip = ip_two.post(
                "/api/auth/login",
                json={"username": "alice", "password": "wrong-password"},
            )
        assert same_account_new_ip.status_code == 429

        same_ip_other_account = ip_one.post(
            "/api/auth/login",
            json={"username": "bob", "password": "wrong-password"},
        )
        assert same_ip_other_account.status_code == 429


def test_login_rate_limit_window_expiry_frees_account(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    base_now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    class _Clock:
        """Movable stand-in for ``utc_now`` — the real clock seam (#4347)."""

        current = base_now

        def __call__(self) -> datetime:
            return self.current

    clock = _Clock()
    monkeypatch.setattr(auth_accounts, "utc_now", clock)

    for _ in range(auth_accounts.LOGIN_RATE_LIMIT):
        response = client.post(
            "/api/auth/login",
            json={"username": "alice", "password": "wrong-password"},
        )
        assert response.status_code == 401

    locked = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "wrong-password"},
    )
    assert locked.status_code == 429

    clock.current = base_now + auth_accounts.LOGIN_RATE_WINDOW + timedelta(seconds=1)
    freed = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "wrong-password"},
    )
    assert freed.status_code == 401


def test_expired_session_is_rejected(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    user = app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )
    raw_token = accounts.new_session_token()
    app_db.create_session(
        user_id=user.id,
        token_hash=accounts.hash_token(raw_token),
        device_label="test-device",
        ttl=timedelta(seconds=-1),
    )

    response = client.get("/api/auth/me", headers=_bearer(raw_token))

    assert response.status_code == 401


def test_session_last_seen_touch_is_throttled(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    user = app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )
    raw_token = accounts.new_session_token()
    token_hash = accounts.hash_token(raw_token)
    app_db.create_session(
        user_id=user.id,
        token_hash=token_hash,
        device_label="test-device",
        ttl=timedelta(days=1),
    )
    app_db.touch_session(token_hash, when=utc_now() - timedelta(minutes=5))
    original_touch = app_db.touch_session
    touches = []

    def touch_spy(*args, **kwargs):
        touches.append((args, kwargs))
        return original_touch(*args, **kwargs)

    monkeypatch.setattr(app_db, "touch_session", touch_spy)

    first = client.get("/api/auth/me", headers=_bearer(raw_token))
    after_first = app_db.get_session_by_token_hash(token_hash).last_seen_at
    second = client.get("/api/auth/me", headers=_bearer(raw_token))
    after_second = app_db.get_session_by_token_hash(token_hash).last_seen_at
    original_touch(token_hash, when=utc_now() - timedelta(minutes=5))
    third = client.get("/api/auth/me", headers=_bearer(raw_token))

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 200
    assert len(touches) == 2
    assert after_second == after_first




def test_revoked_session_is_rejected(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    user = app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )
    raw_token = accounts.new_session_token()
    token_hash = accounts.hash_token(raw_token)
    app_db.create_session(
        user_id=user.id,
        token_hash=token_hash,
        device_label="test-device",
        ttl=timedelta(days=1),
    )
    app_db.revoke_session(token_hash)

    response = client.get("/api/auth/me", headers=_bearer(raw_token))

    assert response.status_code == 401


def test_multiple_concurrent_sessions_per_user(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )

    first = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "password"},
    )
    second = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "password", "device_label": "iPad"},
    )

    assert first.status_code == 200
    assert second.status_code == 200
    first_token = first.json()["session_token"]
    second_token = second.json()["session_token"]
    assert first_token != second_token

    assert client.get("/api/auth/me", headers=_bearer(first_token)).status_code == 200
    assert client.get("/api/auth/me", headers=_bearer(second_token)).status_code == 200


def test_owner_only_admin_rejects_non_owner(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    app_db.create_user(
        username="member",
        display_name="Member",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )

    login = client.post(
        "/api/auth/login",
        json={"username": "member", "password": "password"},
    )
    assert login.status_code == 200

    response = client.get(
        "/api/users",
        headers=_bearer(login.json()["session_token"]),
    )

    assert response.status_code == 403


def test_multiuser_flag_off_leaves_shared_secret_behavior_unchanged(
    client,
    app_db,
    monkeypatch,
):
    _disable_multiuser(monkeypatch)
    user = app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    raw_token = accounts.new_session_token()
    app_db.create_session(
        user_id=user.id,
        token_hash=accounts.hash_token(raw_token),
        device_label="test-device",
        ttl=timedelta(days=1),
    )

    login = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "password"},
    )
    assert login.status_code == 409  # `sharing.multiuser-404-is-a-409-in-the-engine`

    session_auth = client.get("/api/providers", headers=_bearer(raw_token))
    assert session_auth.status_code == 401

    shared_secret = client.get("/api/providers", headers=_bearer(initialize_token()))
    assert shared_secret.status_code == 200
    identity = client.get("/api/auth/identity", headers=_bearer(initialize_token()))
    assert identity.status_code == 200
    identity_data = identity.json()
    assert identity_data["multiuser_enabled"] is False
    assert identity_data["auth_kind"] == "bootstrap"
    # ponytail: single-user bootstrap now resolves the owner account (#3331)
    assert identity_data["user"] is not None
    assert identity_data["user"]["username"] == "alice"
    assert identity_data["is_owner_access"] is True


def test_pairing_valid_code_returns_device_token_that_authenticates(
    client,
    app_db,
    monkeypatch,
):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    login = client.post(
        "/api/auth/login",
        json={"username": "owner", "password": "password"},
    )
    session_token = login.json()["session_token"]

    code_response = client.post("/api/pair/code", headers=_bearer(session_token))
    assert code_response.status_code == 200

    pair_response = client.post(
        "/api/pair",
        json={
            "code": code_response.json()["code"],
            "device_name": "Alice iPad",
        },
    )

    assert pair_response.status_code == 200
    device_token = pair_response.json()["device_token"]
    me = client.get("/api/auth/me", headers=_bearer(device_token))
    assert me.status_code == 200
    assert me.json()["username"] == "owner"
    identity = client.get("/api/auth/identity", headers=_bearer(device_token))
    assert identity.status_code == 200
    assert identity.json()["auth_kind"] == "device"
    assert identity.json()["user"]["username"] == "owner"


def test_identity_requires_authenticated_credential(client, monkeypatch):
    _enable_multiuser(monkeypatch)

    response = client.get("/api/auth/identity", headers=_bearer("not-a-real-token"))

    assert response.status_code == 401
    assert response.json() == {"detail": "missing or invalid Authorization header"}


def test_identity_without_credentials_leaks_nothing(client, monkeypatch):
    _enable_multiuser(monkeypatch)

    response = client.get("/api/auth/identity", headers={"Authorization": ""})

    assert response.status_code == 401
    assert response.json() == {"detail": "missing or invalid Authorization header"}


def test_identity_distinguishes_bootstrap_owner_account_user_and_unauthenticated(
    client, app_db, monkeypatch
):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    app_db.create_user(
        username="member",
        display_name="Member",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )

    owner_login = client.post(
        "/api/auth/login",
        json={"username": "owner", "password": "password"},
    )
    member_login = client.post(
        "/api/auth/login",
        json={"username": "member", "password": "password"},
    )

    bootstrap_identity = client.get(
        "/api/auth/identity",
        headers=_bearer(initialize_token()),
    )
    owner_identity = client.get(
        "/api/auth/identity",
        headers=_bearer(owner_login.json()["session_token"]),
    )
    member_identity = client.get(
        "/api/auth/identity",
        headers=_bearer(member_login.json()["session_token"]),
    )
    unauthenticated = client.get(
        "/api/auth/identity",
        headers=_bearer("not-a-real-token"),
    )

    assert bootstrap_identity.status_code == 200
    assert bootstrap_identity.json() == {
        "multiuser_enabled": True,
        "auth_kind": "bootstrap",
        "client": None,
        "user": None,
        "is_owner_access": True,
    }

    assert owner_identity.status_code == 200
    assert owner_identity.json()["auth_kind"] == "session"
    assert owner_identity.json()["user"]["username"] == "owner"
    assert owner_identity.json()["user"]["is_owner"] is True
    assert owner_identity.json()["is_owner_access"] is True

    assert member_identity.status_code == 200
    assert member_identity.json()["auth_kind"] == "session"
    assert member_identity.json()["user"]["username"] == "member"
    assert member_identity.json()["user"]["is_owner"] is False
    assert member_identity.json()["is_owner_access"] is False

    assert unauthenticated.status_code == 401
    assert unauthenticated.json() == {"detail": "missing or invalid Authorization header"}


def test_owner_can_change_password_for_role_holder_without_losing_acl_rows(
    client, app_db, monkeypatch
):
    _enable_multiuser(monkeypatch)
    owner = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("owner-password"),
        is_owner=True,
    )
    member = app_db.create_user(
        username="ann",
        display_name="Ann",
        password_hash=accounts.hash_password("old-password"),
        is_owner=False,
    )
    app_db.set_library_role(
        user_id=member.id,
        library_path="/tmp/ann-library.fichero",
        role="editor",
    )
    app_db.set_library_acl_override(
        user_id=member.id,
        library_path="/tmp/ann-library.fichero",
        target_id="documents/doc-1",
        effect="deny",
    )
    owner_token = client.post(
        "/api/auth/login",
        json={"username": owner.username, "password": "owner-password"},
    ).json()["session_token"]

    response = client.patch(
        f"/api/users/{member.id}",
        headers=_bearer(owner_token),
        json={"password": "new-password"},
    )

    assert response.status_code == 200
    assert len(app_db.list_library_roles_for_user(member.id)) == 1
    overrides = app_db.list_library_acl_overrides(
        member.id,
        "/tmp/ann-library.fichero",
    )
    assert len(overrides) == 1
    assert overrides[0].target_id == "documents/doc-1"
    old_login = client.post(
        "/api/auth/login",
        json={"username": "ann", "password": "old-password"},
    )
    new_login = client.post(
        "/api/auth/login",
        json={"username": "ann", "password": "new-password"},
    )
    assert old_login.status_code == 401
    assert new_login.status_code == 200


def test_owner_can_rename_user_and_change_owner_status(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    owner = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    member = app_db.create_user(
        username="member",
        display_name="Member",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )
    owner_token = _login(client, owner.username, "password")

    refused = client.patch(
        f"/api/users/{member.id}",
        headers=_bearer(owner_token),
        json={"display_name": "Renamed Member", "is_owner": True},
    )
    assert refused.status_code == 403, refused.text  # making an owner is socket-only (#9441)

    async def over_the_socket(scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            scope["fichero.transport"] = "uds"
        await client.app(scope, receive, send)

    response = TestClient(over_the_socket, base_url="http://testserver").patch(
        f"/api/users/{member.id}",
        headers=_bearer(owner_token),
        json={"display_name": "Renamed Member", "is_owner": True},
    )

    assert response.status_code == 200
    assert response.json()["display_name"] == "Renamed Member"
    assert response.json()["is_owner"] is True


def test_update_user_refuses_to_demote_last_owner(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    owner = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    owner_token = _login(client, owner.username, "password")

    response = client.patch(
        f"/api/users/{owner.id}",
        headers=_bearer(owner_token),
        json={"is_owner": False},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "cannot demote the last owner"


def test_owner_can_delete_user_and_their_credentials_and_grants(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    owner = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    member = app_db.create_user(
        username="member",
        display_name="Member",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )
    app_db.create_session(
        user_id=member.id,
        token_hash=accounts.hash_token("member-session"),
        device_label="Member Mac",
        ttl=timedelta(days=1),
    )
    app_db.create_device(
        user_id=member.id,
        name="Member iPad",
        token_hash=accounts.hash_token("member-device"),
    )
    app_db.set_library_role(user_id=member.id, library_path="/tmp/library.fichero", role="editor")
    owner_token = _login(client, owner.username, "password")

    response = client.delete(f"/api/users/{member.id}", headers=_bearer(owner_token))

    assert response.status_code == 200
    assert app_db.get_user(member.id) is None
    assert app_db.list_library_roles_for_user(member.id) == []
    assert app_db.get_session_by_token_hash(accounts.hash_token("member-session")) is None
    assert app_db.get_device_by_token_hash(accounts.hash_token("member-device")) is None


def test_delete_user_refuses_self_and_last_owner(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    owner = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    other_owner = app_db.create_user(
        username="other-owner",
        display_name="Other Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    owner_token = _login(client, owner.username, "password")

    self_delete = client.delete(f"/api/users/{owner.id}", headers=_bearer(owner_token))
    last_owner = client.delete(
        f"/api/users/{other_owner.id}",
        headers=_bearer(owner_token),
    )

    assert self_delete.status_code == 409
    assert self_delete.json()["detail"] == "cannot delete your own account"
    assert last_owner.status_code == 200
    final_owner_delete = client.delete(f"/api/users/{owner.id}", headers=_bearer(initialize_token()))
    assert final_owner_delete.status_code == 409
    assert final_owner_delete.json()["detail"] == "cannot delete the last owner"


def test_set_active_preserves_acl_rows_for_role_holder(app_db):
    user = app_db.create_user(
        username="ann",
        display_name="Ann",
        password_hash=accounts.hash_password("password"),
        is_owner=False,
    )
    app_db.set_library_role(
        user_id=user.id,
        library_path="/tmp/ann-library.fichero",
        role="editor",
    )
    app_db.set_library_acl_override(
        user_id=user.id,
        library_path="/tmp/ann-library.fichero",
        target_id="documents/doc-1",
        effect="deny",
    )

    inactive = app_db.set_active(user.id, False)
    active = app_db.set_active(user.id, True)

    assert inactive is not None and inactive.active is False
    assert active is not None and active.active is True
    assert len(app_db.list_library_roles_for_user(user.id)) == 1
    overrides = app_db.list_library_acl_overrides(user.id, "/tmp/ann-library.fichero")
    assert len(overrides) == 1
    assert overrides[0].target_id == "documents/doc-1"


def test_pairing_flow_works_with_bootstrap_auth_when_multiuser_disabled(
    client,
    app_db,
    monkeypatch,
):
    _disable_multiuser(monkeypatch)

    code_response = client.post("/api/pair/code", headers=_bearer(initialize_token()))
    assert code_response.status_code == 200

    pair_response = client.post(
        "/api/pair",
        json={
            "code": code_response.json()["code"],
            "device_name": "Alice iPad",
        },
    )

    assert pair_response.status_code == 200
    device_token = pair_response.json()["device_token"]

    remote_client = TestClient(client.app, client=("192.0.2.10", 5000))
    remote_response = remote_client.get(
        "/api/providers",
        headers=_bearer(device_token),
    )
    list_response = client.get("/api/pair/devices", headers=_bearer(initialize_token()))

    assert remote_response.status_code == 200
    assert list_response.status_code == 200
    assert list_response.json()["count"] == 1


def test_pairing_code_surfaces_optional_tailnet_url(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    monkeypatch.setenv("FICHERO_TAILNET_URL", "https://fichero-demo.ts.net")
    monkeypatch.setenv("FICHERO_TLS_SPKI_HASH", "c3BraS1waW4=")
    app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    session_token = client.post(
        "/api/auth/login",
        json={"username": "owner", "password": "password"},
    ).json()["session_token"]

    response = client.post("/api/pair/code", headers=_bearer(session_token))

    assert response.status_code == 200
    assert response.json()["tailnet_url"] == "https://fichero-demo.ts.net"
    assert response.json()["spki_pin"] == "c3BraS1waW4="


def test_pairing_code_carries_a_ts_net_sharing_address_without_the_tailnet_env(
    client, app_db, monkeypatch
):
    """#2603: the app sets only FICHERO_PUBLIC_BASE_URL. Shared at a `.ts.net` address, its
    pairing codes still came back with tailnet_url null, so a device had no address to dial."""
    _enable_multiuser(monkeypatch)
    monkeypatch.delenv("FICHERO_TAILNET_URL", raising=False)
    monkeypatch.setenv("FICHERO_PUBLIC_BASE_URL", "https://fichero-demo.ts.net:8765")
    app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    session_token = client.post(
        "/api/auth/login",
        json={"username": "owner", "password": "password"},
    ).json()["session_token"]

    response = client.post("/api/pair/code", headers=_bearer(session_token))

    assert response.status_code == 200
    assert response.json()["tailnet_url"] == "https://fichero-demo.ts.net:8765"


@pytest.mark.parametrize(
    ("tailnet_url", "message"),
    [
        ("http://fichero-demo.ts.net", "public_base_url must use https"),
        ("https://127.0.0.1:8765", "tailnet_url must use a .ts.net host"),
    ],
)
def test_pairing_code_rejects_invalid_tailnet_url(
    client, app_db, monkeypatch, tailnet_url, message
):
    _enable_multiuser(monkeypatch)
    monkeypatch.setenv("FICHERO_TAILNET_URL", tailnet_url)
    app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    session_token = client.post(
        "/api/auth/login",
        json={"username": "owner", "password": "password"},
    ).json()["session_token"]

    response = client.post("/api/pair/code", headers=_bearer(session_token))

    assert response.status_code == 409
    assert response.json()["detail"] == message


def test_revoked_device_token_is_rejected(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    user = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    raw_token = accounts.new_session_token()
    device = app_db.create_device(
        name="Alice iPad",
        user_id=user.id,
        token_hash=accounts.hash_token(raw_token),
    )
    app_db.revoke_device(device.id)

    response = client.get("/api/auth/me", headers=_bearer(raw_token))

    assert response.status_code == 401


def test_device_token_expiry_and_revocation(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    user = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    fresh_token = accounts.new_session_token()
    expired_token = accounts.new_session_token()
    revoked_token = accounts.new_session_token()

    app_db.create_device(
        name="Fresh iPad",
        user_id=user.id,
        token_hash=accounts.hash_token(fresh_token),
        ttl=timedelta(days=1),
    )
    app_db.create_device(
        name="Expired iPad",
        user_id=user.id,
        token_hash=accounts.hash_token(expired_token),
        ttl=timedelta(seconds=-1),
    )
    revoked = app_db.create_device(
        name="Revoked iPad",
        user_id=user.id,
        token_hash=accounts.hash_token(revoked_token),
        ttl=timedelta(days=1),
    )
    app_db.revoke_device(revoked.id)

    fresh = client.get("/api/auth/me", headers=_bearer(fresh_token))
    expired = client.get("/api/auth/me", headers=_bearer(expired_token))
    revoked_response = client.get("/api/auth/me", headers=_bearer(revoked_token))

    assert fresh.status_code == 200
    assert expired.status_code == 401
    assert revoked_response.status_code == 401


def test_device_last_seen_touch_is_throttled(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    user = app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    raw_token = accounts.new_session_token()
    token_hash = accounts.hash_token(raw_token)
    app_db.create_device(
        name="Alice iPad",
        user_id=user.id,
        token_hash=token_hash,
        ttl=timedelta(days=1),
    )
    app_db.touch_device(token_hash, when=utc_now() - timedelta(minutes=5))
    original_touch = app_db.touch_device
    touches = []

    def touch_spy(*args, **kwargs):
        touches.append((args, kwargs))
        return original_touch(*args, **kwargs)

    monkeypatch.setattr(app_db, "touch_device", touch_spy)

    first = client.get("/api/auth/me", headers=_bearer(raw_token))
    after_first = app_db.get_device_by_token_hash(token_hash).last_seen
    second = client.get("/api/auth/me", headers=_bearer(raw_token))
    after_second = app_db.get_device_by_token_hash(token_hash).last_seen
    original_touch(token_hash, when=utc_now() - timedelta(minutes=5))
    third = client.get("/api/auth/me", headers=_bearer(raw_token))

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 200
    assert len(touches) == 2
    assert after_second == after_first


def test_pairing_rejects_reused_and_expired_codes(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="owner",
        display_name="Owner",
        password_hash=accounts.hash_password("password"),
        is_owner=True,
    )
    login = client.post(
        "/api/auth/login",
        json={"username": "owner", "password": "password"},
    )
    session_token = login.json()["session_token"]

    code = client.post("/api/pair/code", headers=_bearer(session_token)).json()["code"]
    first = client.post(
        "/api/pair",
        json={"code": code, "device_name": "Alice iPad"},
    )
    reused = client.post(
        "/api/pair",
        json={"code": code, "device_name": "Alice iPad"},
    )

    expired_code = client.post(
        "/api/pair/code",
        headers=_bearer(session_token),
    ).json()["code"]
    pairing._PAIRING_CODES[expired_code].expires_at = utc_now() - timedelta(
        seconds=1
    )
    expired = client.post(
        "/api/pair",
        json={"code": expired_code, "device_name": "Alice iPad"},
    )

    assert first.status_code == 200
    assert reused.status_code == 401
    assert expired.status_code == 401


def test_pairing_is_rate_limited(client, app_db, monkeypatch):
    _enable_multiuser(monkeypatch)

    statuses = [
        client.post(
            "/api/pair",
            json={"code": "NOPE", "device_name": "Alice iPad"},
        ).status_code
        for _ in range(pairing.PAIRING_RATE_LIMIT + 1)
    ]

    assert statuses[:-1] == [401] * pairing.PAIRING_RATE_LIMIT
    assert statuses[-1] == 429


def test_login_rate_limit_isolated_per_tailscale_identity_on_loopback_proxy(app_db, monkeypatch):
    _enable_multiuser(monkeypatch)
    app_db.create_user(
        username="alice",
        display_name="Alice",
        password_hash=accounts.hash_password("correct horse battery staple"),
        is_owner=True,
    )

    with _client_for_address(app_db, client_addr=("127.0.0.1", 50000)) as proxied_client:
        headers_a = {"Tailscale-User-Login": "alice@tail.example"}
        headers_b = {"Tailscale-User-Login": "bob@tail.example"}

        statuses_a = [
            proxied_client.post(
                "/api/auth/login",
                headers=headers_a,
                json={"username": "alice", "password": "wrong-password"},
            ).status_code
            for _ in range(auth_accounts.LOGIN_RATE_LIMIT + 1)
        ]
        status_b = proxied_client.post(
            "/api/auth/login",
            headers=headers_b,
            json={"username": "bob", "password": "wrong-password"},
        ).status_code

    assert statuses_a[:-1] == [401] * auth_accounts.LOGIN_RATE_LIMIT
    assert statuses_a[-1] == 429
    assert status_b == 401


def test_pairing_attempt_pruning_removes_stale_hosts():
    now = utc_now()
    stale = now - pairing.PAIRING_RATE_WINDOW - timedelta(seconds=1)
    current = now - timedelta(seconds=1)
    pairing._PAIRING_ATTEMPTS.update(
        {
            "stale.example": [stale],
            "mixed.example": [stale, current],
            "current.example": [current],
        }
    )

    pairing._prune_pairing_attempts(now)

    assert "stale.example" not in pairing._PAIRING_ATTEMPTS
    assert pairing._PAIRING_ATTEMPTS["mixed.example"] == [current]
    assert pairing._PAIRING_ATTEMPTS["current.example"] == [current]


def test_device_actions_are_registered():
    assert "device.list" in registry.names()
    assert "device.revoke" in registry.names()
