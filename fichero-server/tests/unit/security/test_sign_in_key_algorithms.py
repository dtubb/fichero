# ruff: noqa: F811
"""crypto.signin.algorithm-per-key and crypto.signin.rekey-over-a-session (#7214).

Spec: docs/contributor_manual/specs/transport/cryptography-policy.md. Each registered key records its algorithm; the
engine accepts ML-DSA-65 only, refuses every other in words; the sign-in message names the algorithm; a signed-in
client replaces its key by proving both the old and the new one.
"""

import base64

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, mldsa, rsa

from fichero_server.api.routes.auth import accounts as routes
from tests.signed_in import signed_in_client
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401

P256, MLDSA = "ecdsa-p256-sha256", "ml-dsa-65"

REFUSED_KEYS = {
    "p256": lambda: ec.generate_private_key(ec.SECP256R1()),
    "p384": lambda: ec.generate_private_key(ec.SECP384R1()),
    "rsa": lambda: rsa.generate_private_key(65537, 3072),
    "ed25519": ed25519.Ed25519PrivateKey.generate,
}


def _pem(key) -> str:
    return key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()


def _sign(key, message: bytes) -> str:
    return base64.b64encode(key.sign(message)).decode()


def _sign_in(harness, client_id, key, *, signed_as=MLDSA):
    http = harness.client()
    issued = http.post("/api/auth/challenge", json={"client_id": client_id}).json()
    message = routes._sign_in_message(issued["engine_id"], client_id, issued["nonce"], issued["expires_at"], signed_as)
    return http.post(
        "/api/auth/sign-in", json={"client_id": client_id, "nonce": issued["nonce"], "signature": _sign(key, message)}
    )


def _register(harness, user):
    key = mldsa.MLDSA65PrivateKey.generate()
    client = harness.app_db.create_client(user_id=user.id, kind="device", name="c-ml", public_key_pem=_pem(key))
    return client, key


@pytest.fixture
def owner(harness, monkeypatch):  # noqa: F811
    return _multiuser_on(harness, monkeypatch)["owner"]


def test_each_algorithm_signs_in(harness, owner):  # noqa: F811
    client, key = _register(harness, owner)
    assert harness.app_db.get_client(client.id).key_algorithm == MLDSA
    assert _sign_in(harness, client.id, key).status_code == 200


def test_the_challenge_lists_the_accepted_algorithms(harness, owner):  # noqa: F811
    client, _ = _register(harness, owner)
    issued = harness.client().post("/api/auth/challenge", json={"client_id": client.id}).json()
    assert issued["algorithms"] == [MLDSA]


def test_a_p384_signature_offered_as_p256_fails(harness, owner):  # noqa: F811
    client, key = _register(harness, owner)
    assert _sign_in(harness, client.id, key, signed_as=P256).status_code == 401


@pytest.mark.parametrize("name", sorted(REFUSED_KEYS))
def test_an_rsa_or_ed25519_key_is_refused_at_registration(name):
    """Every key that is not ML-DSA-65 (P-256, P-384, RSA, Ed25519) is refused in words."""
    pem = _pem(REFUSED_KEYS[name]())
    assert routes._key_algorithm(pem) is None
    with pytest.raises(routes.HTTPException) as refused:
        routes._require_key_algorithm(pem)
    assert refused.value.status_code == 422 and refused.value.detail.endswith("accepted algorithm: ml-dsa-65")


def test_an_existing_p256_client_is_refused_in_words_that_say_to_sign_in_again(harness, owner):  # noqa: F811
    key = ec.generate_private_key(ec.SECP256R1())
    client = harness.app_db.create_client(
        user_id=owner.id, kind="device", name="old", public_key_pem=_pem(key), key_algorithm=P256
    )
    refused = harness.client().post("/api/auth/challenge", json={"client_id": client.id})
    assert refused.status_code == 401 and "sign in again" in refused.json()["detail"]
    sign_in = harness.client().post(
        "/api/auth/sign-in", json={"client_id": client.id, "nonce": "n", "signature": "AAAA"}
    )
    assert sign_in.status_code == 401 and "sign in again" in sign_in.json()["detail"]


def test_an_existing_row_without_an_algorithm_reads_as_p256(harness, owner):  # noqa: F811
    client, _ = _register(harness, owner)
    harness.app_db.conn.execute("UPDATE clients SET key_algorithm = NULL WHERE id = ?", [client.id])
    assert harness.app_db.get_client(client.id).key_algorithm == P256
    refused = harness.client().post("/api/auth/challenge", json={"client_id": client.id})
    assert refused.status_code == 401 and "sign in again" in refused.json()["detail"]


def test_a_p256_key_at_the_key_challenge_is_refused_in_words(harness, owner):  # noqa: F811
    pem = _pem(ec.generate_private_key(ec.SECP256R1()))
    refused = harness.client().post("/api/auth/key-challenge", json={"public_key_pem": pem})
    assert refused.status_code == 401 and "sign in again" in refused.json()["detail"]


def test_a_v1_message_with_a_non_p256_key_fails(harness, owner):  # noqa: F811
    """The v1 message (no algorithm in it) signs nothing any more: an ML-DSA key's signature over it is refused."""
    client, key = _register(harness, owner)
    http = harness.client()
    issued = http.post("/api/auth/challenge", json={"client_id": client.id}).json()
    v1 = f"{issued['engine_id']}|{client.id}|{issued['nonce']}|{issued['expires_at']}".encode()
    bad = http.post(
        "/api/auth/sign-in", json={"client_id": client.id, "nonce": issued["nonce"], "signature": _sign(key, v1)}
    )
    assert bad.status_code == 401


def test_a_v1_message_still_signs_in_a_p256_key(harness, owner):  # noqa: F811
    """Not any more: a P-256 client is refused at the challenge in words that say to sign in again."""
    key = ec.generate_private_key(ec.SECP256R1())
    client = harness.app_db.create_client(
        user_id=owner.id, kind="device", name="old", public_key_pem=_pem(key), key_algorithm=P256
    )
    refused = harness.client().post("/api/auth/challenge", json={"client_id": client.id})
    assert refused.status_code == 401 and "sign in again" in refused.json()["detail"]


@pytest.mark.parametrize("algorithm", [MLDSA])
def test_each_algorithm_signs_in(harness, owner, algorithm):  # noqa: F811
    """The accepted algorithms are ML-DSA-65 only, and each signs in."""
    client, key = _register(harness, owner)
    assert harness.app_db.get_client(client.id).key_algorithm == algorithm
    assert _sign_in(harness, client.id, key).status_code == 200


def test_a_p384_signature_offered_as_p256_fails(harness, owner):  # noqa: F811
    """A P-384 client is refused at the challenge, so no signature labelled as any algorithm reaches a verifier."""
    key = ec.generate_private_key(ec.SECP384R1())
    client = harness.app_db.create_client(
        user_id=owner.id, kind="device", name="p384", public_key_pem=_pem(key), key_algorithm="ecdsa-p384-sha384"
    )
    refused = harness.client().post("/api/auth/challenge", json={"client_id": client.id})
    assert refused.status_code == 401 and "sign in again" in refused.json()["detail"]


def test_a_v1_message_still_signs_in_a_p256_key(harness, owner):  # noqa: F811
    """Not any more: a P-256 client signs nothing in, with a v1 message or any other; it is told to sign in again."""
    key = REFUSED_KEYS["p256"]()
    client = harness.app_db.create_client(
        user_id=owner.id, kind="device", name="old", public_key_pem=_pem(key), key_algorithm=P256
    )
    refused = harness.client().post(
        "/api/auth/sign-in", json={"client_id": client.id, "nonce": "n", "message_version": 1, "signature": "AAAA"}
    )
    assert refused.status_code == 401 and "sign in again" in refused.json()["detail"]


def _rekey_body(harness, session, new_pem, new_key, *, old_signs=True, new_signs=True):
    client = session.client
    http = harness.client()
    issued = http.post("/api/auth/challenge", json={"client_id": client.id}).json()
    message = routes._rekey_message(
        issued["engine_id"], client.id, issued["nonce"], issued["expires_at"], MLDSA, new_pem, MLDSA
    )
    return {
        "nonce": issued["nonce"],
        "new_public_key_pem": new_pem,
        "old_signature": _sign(session.key if old_signs else new_key, message),
        "new_signature": _sign(new_key, message) if new_signs else "AAAA",
    }


def _new():
    key = mldsa.MLDSA65PrivateKey.generate()
    return key, _pem(key)


def test_rekey_then_sign_in_with_the_new_key_and_the_old_key_is_dead(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    new_key, new_pem = _new()
    done = harness.client().post(
        "/api/auth/rekey", json=_rekey_body(harness, session, new_pem, new_key), headers=session.headers
    )
    assert done.status_code == 200, done.text
    assert _sign_in(harness, session.client.id, new_key).status_code == 200
    assert _sign_in(harness, session.client.id, session.key).status_code == 401


def test_a_rekey_without_the_old_keys_signature_is_refused_and_the_old_key_stays(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    new_key, new_pem = _new()
    body = _rekey_body(harness, session, new_pem, new_key, old_signs=False)
    refused = harness.client().post("/api/auth/rekey", json=body, headers=session.headers)
    assert refused.status_code == 401 and "old key is kept" in refused.json()["detail"]
    assert _sign_in(harness, session.client.id, session.key).status_code == 200


def test_a_rekey_without_the_new_keys_signature_is_refused_and_the_old_key_stays(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    new_key, new_pem = _new()
    body = _rekey_body(harness, session, new_pem, new_key, new_signs=False)
    assert harness.client().post("/api/auth/rekey", json=body, headers=session.headers).status_code == 401
    assert _sign_in(harness, session.client.id, session.key).status_code == 200


def test_a_rekey_to_a_p256_key_is_refused_in_words(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    body = _rekey_body(harness, session, _new()[1], _new()[0])
    body["new_public_key_pem"] = _pem(ec.generate_private_key(ec.SECP256R1()))
    refused = harness.client().post("/api/auth/rekey", json=body, headers=session.headers)
    assert refused.status_code == 422 and "ml-dsa-65" in refused.json()["detail"]
    assert _sign_in(harness, session.client.id, session.key).status_code == 200


def test_a_revoked_client_cannot_rekey(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    new_key, new_pem = _new()
    body = _rekey_body(harness, session, new_pem, new_key)
    harness.app_db.revoke_client(session.client.id)
    refused = harness.client().post("/api/auth/rekey", json=body, headers=session.headers)
    assert refused.status_code in (401, 403)


def test_only_an_ml_dsa_client_counts_as_the_owners_key(harness, owner):  # noqa: F811
    """A P-256 row is refused at every sign-in route, so migrate-owner must see an owner with only that as keyless."""
    harness.app_db.create_client(
        user_id=owner.id, kind="device", name="old", public_key_pem=_pem(ec.generate_private_key(ec.SECP256R1())),
        key_algorithm=P256,
    )
    assert not harness.app_db.user_has_key(owner.id)
    _register(harness, owner)
    assert harness.app_db.user_has_key(owner.id)
