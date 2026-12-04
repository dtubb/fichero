"""`crypto.cert.new-hosts-p384`: the CLI's pin check accepts a host serving a P-384 certificate and refuses another key."""
from __future__ import annotations

import socket
import ssl
import threading

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from datetime import datetime, timedelta, timezone

from fichero_cli import pairing
from fichero_cli.client import FicheroError


def _p384_pem(tmp_path):
    key = ec.generate_private_key(ec.SECP384R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1)).sign(key, hashes.SHA384())
    )
    crt, pem = tmp_path / "s.crt", tmp_path / "s.key"
    crt.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    spki = cert.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return crt, pem, spki


@pytest.fixture
def p384_server(tmp_path):
    crt, key, spki = _p384_pem(tmp_path)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(crt, key)
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    stop = threading.Event()

    def serve():
        while not stop.is_set():
            try:
                conn, _ = listener.accept()
            except OSError:
                return
            try:
                with context.wrap_socket(conn, server_side=True) as tls:
                    tls.recv(1)
            except (ssl.SSLError, OSError):
                pass

    threading.Thread(target=serve, daemon=True).start()
    yield f"https://127.0.0.1:{listener.getsockname()[1]}", spki
    stop.set()
    listener.close()


def test_pin_of_a_p384_spki_matches_in_every_accepted_form(p384_server):
    import base64
    import hashlib

    _, spki = p384_server
    assert pairing._pin_matches(base64.b64encode(spki).decode(), spki)
    assert pairing._pin_matches("sha256/" + base64.b64encode(hashlib.sha256(spki).digest()).decode(), spki)


def test_trust_served_pins_a_p384_host_and_refuses_a_different_key(p384_server):
    import base64

    url, spki = p384_server
    assert isinstance(pairing.trust_served(url, base64.b64encode(spki).decode()), ssl.SSLContext)
    other = ec.generate_private_key(ec.SECP384R1()).public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    with pytest.raises(FicheroError):
        pairing.trust_served(url, base64.b64encode(other).decode())
