"""multiuser.agent-identity (#9433 step 2.1): a cli/mcp client carries an `agent` label, unique among live clients;
Builder creates one per worker over the Unix socket and revokes it when the worker ends; revoking ends its sessions.

Spec: docs/contributor_manual/specs/transport/multiuser-always-on.md, section I.
"""

# ruff: noqa: F811  -- pytest fixtures are passed by name; the parameter shadows the imported fixture on purpose
import os

from tests.signed_in import new_key, signature_for, uds_client
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401

BASE = "/api/auth/local-clients/agents"
PEER = {"uid": os.getuid(), "pid": 4242, "token": "aa" * 32, "exe": "/usr/local/bin/builder", "signer": None}


def _bootstrap(harness):
    return {"Authorization": "Bearer " + harness.bootstrap}


def _sign_in(harness, key, client_id):
    http = harness.client()
    challenge = http.post("/api/auth/challenge", json={"client_id": client_id})
    if challenge.status_code != 200:
        return challenge  # a revoked client is refused before it can sign
    issued = challenge.json()
    return http.post(
        "/api/auth/sign-in",
        json={"client_id": client_id, "nonce": issued["nonce"], "signature": signature_for(key, client_id, issued)},
    )


def test_agent_label_unique_and_revoked_ends_session(harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    key, pem = new_key()
    uds = uds_client(harness, PEER)
    auth = _bootstrap(harness)

    made = uds.post(BASE, json={"agent": "worker:jesuits-2", "public_key_pem": pem}, headers=auth)
    assert made.status_code == 200, made.text
    client_id = made.json()["id"]
    stored = harness.app_db.get_client(client_id)
    assert (stored.agent, stored.kind, stored.user_id) == ("worker:jesuits-2", "cli", users["owner"].id)

    # The label is unique among live clients.
    _key2, pem2 = new_key()
    assert uds.post(BASE, json={"agent": "worker:jesuits-2", "public_key_pem": pem2}, headers=auth).status_code == 409

    # Only over the Unix socket, from a verified peer.
    other = {"agent": "worker:other", "public_key_pem": pem2}
    assert harness.client().post(BASE, json=other, headers=auth).status_code == 403
    assert uds_client(harness, None).post(BASE, json=other, headers=auth).status_code == 403
    assert harness.client().delete(f"{BASE}/worker:jesuits-2", headers=auth).status_code == 403
    # A local program with no credential is refused even on the socket.
    assert uds.post(BASE, json=other).status_code == 401

    # The agent signs in and its session works.
    signed = _sign_in(harness, key, client_id)
    assert signed.status_code == 200, signed.text
    headers = {"Authorization": f"Bearer {signed.json()['session_token']}"}
    assert harness.client().get("/api/auth/me", headers=headers).status_code == 200

    # Revoking ends the session at once and frees the label.
    assert uds.delete(f"{BASE}/worker:jesuits-2", headers=auth).status_code == 200
    assert harness.client().get("/api/auth/me", headers=headers).status_code == 401
    assert _sign_in(harness, key, client_id).status_code != 200
    assert uds.delete(f"{BASE}/worker:jesuits-2", headers=auth).status_code == 404
    assert uds.post(BASE, json={"agent": "worker:jesuits-2", "public_key_pem": pem2}, headers=auth).status_code == 200
