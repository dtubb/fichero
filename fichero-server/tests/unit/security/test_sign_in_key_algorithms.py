# ruff: noqa: F811
"""crypto.signin.algorithm-per-key and crypto.signin.rekey-over-a-session (#7214).

Spec: docs/contributor_manual/specs/transport/cryptography-policy.md. Each registered key records its algorithm; the
sign-in message v2 names it; a signed-in client replaces its key by proving both the old and the new one.
"""

import base64

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, mldsa, rsa

from fichero_server.api.routes.auth import accounts as routes
from tests.signed_in import signed_in_client
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401

P256, P384, MLDSA = "ecdsa-p256-sha256", "ecdsa-p384-sha384", "ml-dsa-65"


def _make(algorithm):
    if algorithm == P256:
        key = ec.generate_private_key(ec.SECP256R1())
    elif algorithm == P384:
        key = ec.generate_private_key(ec.SECP384R1())
    else:
        key = mldsa.MLDSA65PrivateKey.generate()
    return key, _pem(key)


def _pem(key) -> str:
    return key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode()


def _sign(key, algorithm, message: bytes) -> str:
    if algorithm == MLDSA:
        raw = key.sign(message)
    else:
        raw = key.sign(message, ec.ECDSA(hashes.SHA256() if algorithm == P256 else hashes.SHA384()))
    return base64.b64encode(raw).decode()


def _sign_in(harness, client_id, key, algorithm, *, version=2, signed_as=None):
    http = harness.client()
    issued = http.post("/api/auth/challenge", json={"client_id": client_id}).json()
    message = routes._sign_in_message(
        issued["engine_id"], client_id, issued["nonce"], issued["expires_at"],
        (signed_as or algorithm) if version == 2 else None,
    )
    return http.post(
        "/api/auth/sign-in",
        json={"client_id": client_id, "nonce": issued["nonce"], "message_version": version,
              "signature": _sign(key, algorithm, message)},
    )


def _register(harness, user, algorithm):
    key, pem = _make(algorithm)
    client = harness.app_db.create_client(
        user_id=user.id, kind="device", name=f"c-{algorithm}", public_key_pem=pem, key_algorithm=algorithm
    )
    return client, key


@pytest.fixture
def owner(harness, monkeypatch):  # noqa: F811
    return _multiuser_on(harness, monkeypatch)["owner"]


@pytest.mark.parametrize("algorithm", [P256, P384, MLDSA])
def test_each_algorithm_signs_in(harness, owner, algorithm):  # noqa: F811
    client, key = _register(harness, owner, algorithm)
    assert _sign_in(harness, client.id, key, algorithm).status_code == 200


def test_the_challenge_lists_the_accepted_algorithms(harness, owner):  # noqa: F811
    client, _ = _register(harness, owner, P256)
    issued = harness.client().post("/api/auth/challenge", json={"client_id": client.id}).json()
    assert issued["algorithms"] == [P256, P384, MLDSA]


def test_a_p384_signature_offered_as_p256_fails(harness, owner):  # noqa: F811
    client, key = _register(harness, owner, P384)
    # The key is P-384 and registered as P-384; a message that claims P-256 does not verify.
    assert _sign_in(harness, client.id, key, P384, signed_as=P256).status_code == 401
    # A P-384 key stored as P-256 never verifies either.
    wkey, wrong = _make(P384)
    row = harness.app_db.create_client(user_id=owner.id, kind="device", name="x", public_key_pem=wrong)
    assert _sign_in(harness, row.id, wkey, P384, signed_as=P256).status_code == 401


def test_a_v1_message_with_a_non_p256_key_fails(harness, owner):  # noqa: F811
    client, key = _register(harness, owner, P384)
    assert _sign_in(harness, client.id, key, P384, version=1).status_code == 401


def test_a_v1_message_still_signs_in_a_p256_key(harness, owner):  # noqa: F811
    client, key = _register(harness, owner, P256)
    assert _sign_in(harness, client.id, key, P256, version=1).status_code == 200


def test_an_existing_row_without_an_algorithm_reads_as_p256(harness, owner):  # noqa: F811
    client, _ = _register(harness, owner, P256)
    harness.app_db.conn.execute("UPDATE clients SET key_algorithm = NULL WHERE id = ?", [client.id])
    assert harness.app_db.get_client(client.id).key_algorithm == P256


@pytest.mark.parametrize("make", [lambda: rsa.generate_private_key(65537, 3072), ed25519.Ed25519PrivateKey.generate])
def test_an_rsa_or_ed25519_key_is_refused_at_registration(make):
    pem = _pem(make())
    assert routes._key_algorithm(pem) is None
    with pytest.raises(routes.HTTPException) as refused:
        routes._require_key_algorithm(pem)
    assert refused.value.status_code == 422 and "ml-dsa-65" in refused.value.detail


def _rekey_body(harness, session, new_alg, *, old_signs=True, new_signs=True):
    client = session.client
    old_alg = harness.app_db.get_client(client.id).key_algorithm
    new_key, new_pem = _make(new_alg)
    http = harness.client()
    issued = http.post("/api/auth/challenge", json={"client_id": client.id}).json()
    message = routes._rekey_message(
        issued["engine_id"], client.id, issued["nonce"], issued["expires_at"], old_alg, new_pem, new_alg
    )
    body = {
        "nonce": issued["nonce"],
        "new_public_key_pem": new_pem,
        "old_signature": _sign(session.key, old_alg, message) if old_signs else _sign(new_key, new_alg, message),
        "new_signature": _sign(new_key, new_alg, message) if new_signs else "AAAA",
    }
    return body, new_key


def test_rekey_then_sign_in_with_the_new_key_and_the_old_key_is_dead(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    body, new_key = _rekey_body(harness, session, MLDSA)
    done = harness.client().post("/api/auth/rekey", json=body, headers=session.headers)
    assert done.status_code == 200, done.text
    assert harness.app_db.get_client(session.client.id).key_algorithm == MLDSA
    assert _sign_in(harness, session.client.id, new_key, MLDSA).status_code == 200
    assert _sign_in(harness, session.client.id, session.key, P256, version=1).status_code == 401


def test_a_rekey_without_the_old_keys_signature_is_refused_and_the_old_key_stays(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    body, _ = _rekey_body(harness, session, P384, old_signs=False)
    refused = harness.client().post("/api/auth/rekey", json=body, headers=session.headers)
    assert refused.status_code == 401 and "old key is kept" in refused.json()["detail"]
    assert _sign_in(harness, session.client.id, session.key, P256, version=1).status_code == 200


def test_a_rekey_without_the_new_keys_signature_is_refused_and_the_old_key_stays(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    body, _ = _rekey_body(harness, session, P384, new_signs=False)
    assert harness.client().post("/api/auth/rekey", json=body, headers=session.headers).status_code == 401
    assert _sign_in(harness, session.client.id, session.key, P256, version=1).status_code == 200


def test_a_revoked_client_cannot_rekey(harness, owner):  # noqa: F811
    session = signed_in_client(harness, owner)
    body, _ = _rekey_body(harness, session, P384)
    harness.app_db.revoke_client(session.client.id)
    refused = harness.client().post("/api/auth/rekey", json=body, headers=session.headers)
    assert refused.status_code in (401, 403)
    assert harness.app_db.get_client(session.client.id).key_algorithm == P256
