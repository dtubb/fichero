"""Sign-in key algorithms (`crypto.signin.algorithm-per-key`, transport/cryptography-policy.md).

A registered public key has exactly one algorithm. It is read from the key itself, stored beside the key, and the
signature check dispatches on the stored name, so a signature made for one algorithm is never checked as another.
"""

from __future__ import annotations

import base64

P256 = "ecdsa-p256-sha256"
P384 = "ecdsa-p384-sha384"
ML_DSA_65 = "ml-dsa-65"

# Strongest first: the order the app picks from.
ACCEPTED_ALGORITHMS: tuple[str, ...] = (ML_DSA_65, P384, P256)

# The longest accepted public key (an ML-DSA-65 PEM is about 2.7 KB) and signature (3.3 KB, base64 about 4.5 KB).
MAX_PUBLIC_KEY_PEM_LENGTH = 4000
MAX_SIGNATURE_LENGTH = 6000

REFUSED_KEY_DETAIL = "public_key_pem must be a public key of an accepted algorithm: " + ", ".join(ACCEPTED_ALGORITHMS)


def algorithm_of(pem: str) -> str | None:
    """The algorithm of an accepted public key, or None for anything else (RSA, Ed25519, other curves, not a key)."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec, mldsa

    try:
        key = serialization.load_pem_public_key(pem.encode())
    except (ValueError, TypeError):
        return None
    if isinstance(key, mldsa.MLDSA65PublicKey):
        return ML_DSA_65
    if isinstance(key, ec.EllipticCurvePublicKey):
        return {"secp256r1": P256, "secp384r1": P384}.get(key.curve.name)
    return None


def sign_in_message_prefix(algorithm: str) -> str:
    """P-256 keys keep the original message name so existing clients still sign in; the others name their algorithm."""
    return "fichero-sign-in-v1" if algorithm == P256 else "fichero-sign-in-v2"


def verify(algorithm: str, public_key_pem: str, message: bytes, signature: str) -> bool:
    """True when `signature` (base64) is a valid signature of `message` by this key, checked as `algorithm`."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    if algorithm_of(public_key_pem) != algorithm:
        return False
    try:
        key = serialization.load_pem_public_key(public_key_pem.encode())
        raw = base64.b64decode(signature, validate=True)
        if algorithm == ML_DSA_65:
            key.verify(raw, message)
        else:
            key.verify(raw, message, ec.ECDSA(hashes.SHA256() if algorithm == P256 else hashes.SHA384()))
    except (InvalidSignature, ValueError, TypeError):
        return False
    return True
