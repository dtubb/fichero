"""New sharing certificates are P-384 / SHA-384; existing P-256 material is reused with the same pin.

Spec: crypto.cert.new-hosts-p384.
"""

from __future__ import annotations

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from fichero_server.security.remote_access_tls import prepare_remote_access_tls

_URL = "https://192.168.1.20:8765"


def _material(root, **kwargs):
    return prepare_remote_access_tls(_URL, storage_root=root, **kwargs)


def test_new_material_is_secp384r1_signed_with_sha384(tmp_path):
    material = _material(tmp_path)
    certificate = x509.load_pem_x509_certificate(open(material.certificate_path, "rb").read())
    public_key = certificate.public_key()
    assert isinstance(public_key, ec.EllipticCurvePublicKey)
    assert public_key.curve.name == "secp384r1"
    assert isinstance(certificate.signature_hash_algorithm, hashes.SHA384)


def test_existing_p256_key_is_reused_and_pin_unchanged(tmp_path):
    first = _material(tmp_path)
    # Replace the generated material with a P-256 key and certificate, as an older install has it.
    key = ec.generate_private_key(ec.SECP256R1())
    key_path = tmp_path / "key.pem"
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    cert_path = first.certificate_path
    import os

    os.remove(cert_path)
    own_key = os.path.join(os.path.dirname(cert_path), "server.key")
    if os.path.exists(own_key):
        os.remove(own_key)
    old = _material(tmp_path)  # key exists, certificate missing: re-issued under the same key
    assert old.key_path == str(key_path)
    certificate = x509.load_pem_x509_certificate(open(old.certificate_path, "rb").read())
    assert certificate.public_key().curve.name == "secp256r1"

    again = _material(tmp_path)
    assert again.spki_pin == old.spki_pin
    assert open(again.certificate_path, "rb").read() == open(old.certificate_path, "rb").read()
