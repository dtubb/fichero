# ruff: noqa: F811
"""crypto.signin.algorithm-per-key and crypto.signin.rekey-over-a-session (#2403, #7214).

Spec: docs/contributor_manual/specs/transport/cryptography-policy.md, "Sign-in keys". Every registered key records its
algorithm (P-256, P-384 or ML-DSA-65); the sign-in message names it; a signed-in client replaces its key by proving
both the old key and the new one.
"""

import base64
import hashlib

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, mldsa, rsa

from tests.signed_in import uds_client
from tests.unit.security.test_sharing_probe_2026_10_01 import (  # noqa: F401
    _multiuser_on,
    harness,
)

SECRET = "cd" * 32
P256, P384, MLDSA = "ecdsa-p256-sha256", "ecdsa-p384-sha384", "ml-dsa-65"


def _pem(public_key) -> str:
    return public_key.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()


def _make(algorithm: str):
    """(sign(message: bytes) -> base64 str, public key PEM) for one algorithm."""
    if algorithm == P256:
        key = ec.generate_private_key(ec.SECP256R1())
        digest = hashes.SHA256()
    elif algorithm == P384:
        key = ec.generate_private_key(ec.SECP384R1())
        digest = hashes.SHA384()
    else:
        key = mldsa.MLDSA65PrivateKey.generate()
        digest = None

    def sign(message: bytes) -> str:
        raw = key.sign(message) if digest is None else key.sign(message, ec.ECDSA(digest))
        return base64.b64encode(raw).decode()

    return sign, _pem(key.public_key())


def _message(prefix: str, issued: dict, client_id: str, *extra: str) -> bytes:
    return "\x00".join([prefix, *extra, issued["engine_id"], client_id, issued["nonce"], str(issued["expires_at"])]).encode()


def _v2(algorithm: str, issued: dict, client_id: str) -> bytes:
    return _message("fichero-sign-in-v2", issued, client_id, algorithm)


def _register(harness, monkeypatch, algorithm: str):
    users = _multiuser_on(harness, monkeypatch)
    sign, pem = _make(algorithm)
    client = harness.app_db.create_client(user_id=users["alice"].id, kind="device", name="Phone", host="p", public_key_pem=pem)
    return sign, pem, client


def _challenge(harness, client_id) -> dict:
    return harness.client().post("/api/auth/challenge", json={"client_id": client_id}).json()


def _sign_in(harness, client_id, issued, signature):
    return harness.client().post(
        "/api/auth/sign-in", json={"client_id": client_id, "nonce": issued["nonce"], "signature": signature}
    )


@pytest.mark.parametrize("algorithm", [P256, P384, MLDSA])
def test_each_algorithm_signs_in(harness, monkeypatch, algorithm):
    sign, _pem_text, client = _register(harness, monkeypatch, algorithm)
    assert harness.app_db.get_client(client.id).algorithm == algorithm
    issued = _challenge(harness, client.id)
    signed = _sign_in(harness, client.id, issued, sign(_v2(algorithm, issued, client.id)))
    assert signed.status_code == 200, signed.text


def test_the_challenge_says_which_algorithms_the_engine_accepts(harness, monkeypatch):
    _sign, _pem_text, client = _register(harness, monkeypatch, P256)
    assert _challenge(harness, client.id)["algorithms"] == [MLDSA, P384, P256]


def test_a_p256_key_still_signs_in_with_the_v1_message(harness, monkeypatch):
    sign, _pem_text, client = _register(harness, monkeypatch, P256)
    issued = _challenge(harness, client.id)
    signed = _sign_in(harness, client.id, issued, sign(_message("fichero-sign-in-v1", issued, client.id)))
    assert signed.status_code == 200, signed.text


@pytest.mark.parametrize("algorithm", [P384, MLDSA])
def test_a_v1_message_with_a_non_p256_key_fails(harness, monkeypatch, algorithm):
    sign, _pem_text, client = _register(harness, monkeypatch, algorithm)
    issued = _challenge(harness, client.id)
    assert _sign_in(harness, client.id, issued, sign(_message("fichero-sign-in-v1", issued, client.id))).status_code == 401


def test_a_p384_signature_offered_as_p256_fails(harness, monkeypatch):
    sign, _pem_text, client = _register(harness, monkeypatch, P384)
    issued = _challenge(harness, client.id)
    # The message names P-256 while the key is P-384: a signature for one algorithm is never checked as another.
    assert _sign_in(harness, client.id, issued, sign(_v2(P256, issued, client.id))).status_code == 401
    # And the right message, signed with the wrong digest, fails too.
    other = ec.generate_private_key(ec.SECP384R1())
    wrong = base64.b64encode(other.sign(_v2(P384, issued, client.id), ec.ECDSA(hashes.SHA256()))).decode()
    assert _sign_in(harness, client.id, _challenge(harness, client.id), wrong).status_code == 401


def test_a_stored_p256_key_cannot_be_checked_as_another_algorithm(harness, monkeypatch):
    from fichero_server.security import signin_keys

    sign, pem, _client = _register(harness, monkeypatch, P256)
    message = b"m"
    assert signin_keys.verify(P256, pem, message, sign(message))
    assert not signin_keys.verify(P384, pem, message, sign(message))
    assert not signin_keys.verify(MLDSA, pem, message, sign(message))


def test_a_row_stored_before_the_column_existed_reads_as_p256(harness, monkeypatch):
    _sign, pem, client = _register(harness, monkeypatch, P256)
    harness.app_db.conn.execute("UPDATE clients SET algorithm = NULL WHERE id = ?", [client.id])
    assert harness.app_db.get_client(client.id).algorithm == P256


@pytest.fixture
def engine_secret():
    from fichero_server.security import launch_secret

    launch_secret.set_secret(SECRET)
    yield SECRET
    launch_secret.set_secret(None)


def _refused_keys():
    rsa_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    return {
        "rsa": _pem(rsa_key.public_key()),
        "ed25519": _pem(ed25519.Ed25519PrivateKey.generate().public_key()),
        "p521": _pem(ec.generate_private_key(ec.SECP521R1()).public_key()),
    }


@pytest.mark.parametrize("kind", ["rsa", "ed25519", "p521"])
def test_an_unaccepted_key_is_refused_at_registration_in_words(harness, engine_secret, kind):
    pem = _refused_keys()[kind]
    sent = uds_client(harness).post(
        "/api/auth/first-run",
        json={"display_name": "A", "client": {"kind": "app", "name": "F", "host": "h"}, "public_key_pem": pem},
        headers={"X-Fichero-Launch-Secret": SECRET},
    )
    assert sent.status_code == 422
    for name in (P256, P384, MLDSA):
        assert name in sent.json()["detail"]


@pytest.mark.parametrize("algorithm", [P384, MLDSA])
def test_a_p384_or_mldsa_owner_registers_and_signs_in(harness, engine_secret, algorithm):
    sign, pem = _make(algorithm)
    first = uds_client(harness).post(
        "/api/auth/first-run",
        json={"display_name": "A", "client": {"kind": "app", "name": "F", "host": "h"}, "public_key_pem": pem},
        headers={"X-Fichero-Launch-Secret": SECRET},
    )
    assert first.status_code == 200, first.text
    client_id = first.json()["client"]["id"]
    assert harness.app_db.get_client(client_id).algorithm == algorithm
    issued = _challenge(harness, client_id)
    assert _sign_in(harness, client_id, issued, sign(_v2(algorithm, issued, client_id))).status_code == 200


# --- crypto.signin.rekey-over-a-session -------------------------------------------------------------------------


def _session(harness, sign, client, algorithm=P256):
    issued = _challenge(harness, client.id)
    prefix = "fichero-sign-in-v1" if algorithm == P256 else "fichero-sign-in-v2"
    extra = () if algorithm == P256 else (algorithm,)
    signed = _sign_in(harness, client.id, issued, sign(_message(prefix, issued, client.id, *extra)))
    assert signed.status_code == 200, signed.text
    return {"Authorization": "Bearer " + signed.json()["session_token"], **harness.lib_header}


def _rekey_message(issued: dict, client_id: str, new_algorithm: str, new_pem: str) -> bytes:
    key_hash = hashlib.sha256(new_pem.encode()).hexdigest()
    return _message("fichero-rekey-v1", issued, client_id, new_algorithm, key_hash)


def _rekey(harness, headers, client, old_sign, new_sign, new_pem, new_algorithm, *, sign_old=True):
    http = harness.client()
    issued = http.post("/api/auth/rekey-challenge", headers=headers).json()
    message = _rekey_message(issued, client.id, new_algorithm, new_pem)
    return http.post(
        "/api/auth/rekey",
        headers=headers,
        json={
            "public_key_pem": new_pem,
            "nonce": issued["nonce"],
            "old_signature": old_sign(message) if sign_old else new_sign(b"not the message"),
            "new_signature": new_sign(message),
        },
    )


def test_rekey_then_sign_in_with_the_new_key_and_the_old_key_no_longer_signs_in(harness, monkeypatch):
    old_sign, _old_pem, client = _register(harness, monkeypatch, P256)
    headers = _session(harness, old_sign, client)
    new_sign, new_pem = _make(MLDSA)
    done = _rekey(harness, headers, client, old_sign, new_sign, new_pem, MLDSA)
    assert done.status_code == 200, done.text
    stored = harness.app_db.get_client(client.id)
    assert (stored.public_key_pem, stored.algorithm) == (new_pem, MLDSA)
    issued = _challenge(harness, client.id)
    assert _sign_in(harness, client.id, issued, new_sign(_v2(MLDSA, issued, client.id))).status_code == 200
    issued = _challenge(harness, client.id)
    old_try = old_sign(_message("fichero-sign-in-v1", issued, client.id))
    assert _sign_in(harness, client.id, issued, old_try).status_code == 401


def test_the_rekey_is_audited(harness, monkeypatch):
    old_sign, _old_pem, client = _register(harness, monkeypatch, P256)
    headers = _session(harness, old_sign, client)
    new_sign, new_pem = _make(P384)
    assert _rekey(harness, headers, client, old_sign, new_sign, new_pem, P384).status_code == 200
    names = [a.action_name for a in harness.app_db.list_action_audits()]
    assert "client.rekey" in names


def test_a_rekey_without_the_old_keys_signature_is_refused_and_the_old_key_keeps_working(harness, monkeypatch):
    old_sign, old_pem, client = _register(harness, monkeypatch, P256)
    headers = _session(harness, old_sign, client)
    new_sign, new_pem = _make(P384)
    refused = _rekey(harness, headers, client, old_sign, new_sign, new_pem, P384, sign_old=False)
    assert refused.status_code == 401
    assert harness.app_db.get_client(client.id).public_key_pem == old_pem
    issued = _challenge(harness, client.id)
    assert _sign_in(harness, client.id, issued, old_sign(_message("fichero-sign-in-v1", issued, client.id))).status_code == 200


def test_a_rekey_without_the_new_keys_signature_is_refused(harness, monkeypatch):
    old_sign, old_pem, client = _register(harness, monkeypatch, P256)
    headers = _session(harness, old_sign, client)
    _new_sign, new_pem = _make(P384)
    http = harness.client()
    issued = http.post("/api/auth/rekey-challenge", headers=headers).json()
    message = _rekey_message(issued, client.id, P384, new_pem)
    refused = http.post(
        "/api/auth/rekey",
        headers=headers,
        json={"public_key_pem": new_pem, "nonce": issued["nonce"], "old_signature": old_sign(message), "new_signature": old_sign(message)},
    )
    assert refused.status_code == 401
    assert harness.app_db.get_client(client.id).public_key_pem == old_pem


def test_a_rekey_nonce_is_single_use(harness, monkeypatch):
    old_sign, _old_pem, client = _register(harness, monkeypatch, P256)
    headers = _session(harness, old_sign, client)
    new_sign, new_pem = _make(P384)
    http = harness.client()
    issued = http.post("/api/auth/rekey-challenge", headers=headers).json()
    message = _rekey_message(issued, client.id, P384, new_pem)
    body = {"public_key_pem": new_pem, "nonce": issued["nonce"], "old_signature": old_sign(message), "new_signature": new_sign(message)}
    assert http.post("/api/auth/rekey", headers=headers, json=body).status_code == 200
    other_sign, other_pem = _make(P384)
    other_message = _rekey_message(issued, client.id, P384, other_pem)
    replay = {"public_key_pem": other_pem, "nonce": issued["nonce"], "old_signature": new_sign(other_message), "new_signature": other_sign(other_message)}
    assert http.post("/api/auth/rekey", headers=headers, json=replay).status_code == 401


def test_a_rekey_to_an_unaccepted_key_is_refused_in_words(harness, monkeypatch):
    old_sign, old_pem, client = _register(harness, monkeypatch, P256)
    headers = _session(harness, old_sign, client)
    http = harness.client()
    issued = http.post("/api/auth/rekey-challenge", headers=headers).json()
    refused = http.post(
        "/api/auth/rekey",
        headers=headers,
        json={"public_key_pem": _refused_keys()["rsa"], "nonce": issued["nonce"], "old_signature": "AA==", "new_signature": "AA=="},
    )
    assert refused.status_code == 422
    assert MLDSA in refused.json()["detail"]
    assert harness.app_db.get_client(client.id).public_key_pem == old_pem


def test_a_revoked_client_cannot_rekey(harness, monkeypatch):
    old_sign, old_pem, client = _register(harness, monkeypatch, P256)
    headers = _session(harness, old_sign, client)
    new_sign, new_pem = _make(P384)
    harness.app_db.revoke_client(client.id)
    assert harness.client().post("/api/auth/rekey-challenge", headers=headers).status_code in (401, 403)
    assert harness.app_db.get_client(client.id).public_key_pem == old_pem


def test_rekey_needs_a_session(harness, monkeypatch):
    _register(harness, monkeypatch, P256)
    assert harness.client().post("/api/auth/rekey-challenge").status_code == 401
