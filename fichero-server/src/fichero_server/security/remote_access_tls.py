"""Remote-access TLS material for secure same-network pairing.

This module owns the local HTTPS identity used by the embedded engine when
Fichero is deliberately exposing a reachable private URL for QR pairing. The
QR still carries the SPKI pin; Bonjour remains discovery only.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import ipaddress
import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Mapping, Sequence
from urllib.parse import ParseResult, urlparse

from fichero_server.db.paths import server_state_dir

if TYPE_CHECKING:
    # cryptography is heavy (~30ms of engine import time) and is only needed by
    # the TLS-material helpers below, which run when remote sharing is set up at
    # runtime -- never at import. Keep it out of the startup path (#4038 lazy
    # pattern); import it function-locally. Annotations are stringized via
    # `from __future__ import annotations`, so signatures referencing x509 stay
    # valid without the runtime import.
    from cryptography import x509

DEFAULT_BIND_PORT = 8765
# Under the one engine state root (#5530): ~/Library/Application Support/Fichero in the app.
DEFAULT_STORAGE_ROOT = server_state_dir() / "Remote Access"
_MAX_CERT_AGE = timedelta(days=3650)


@dataclass(frozen=True)
class RemoteAccessTLSMaterial:
    bind_host: str
    certificate_path: str
    key_path: str
    spki_pin: str


def prepare_remote_access_tls(
    public_base_url: str,
    *,
    storage_root: Path | str | None = None,
    allow_loopback: bool = False,
    subject_alt_hosts: Sequence[str] = (),
) -> RemoteAccessTLSMaterial:
    """Create or reuse the local HTTPS identity for a reachable private URL."""

    parsed = _validate_public_base_url(public_base_url)
    host = parsed.hostname
    if host is None:
        raise ValueError("public_base_url must include a host name")

    if _is_loopback_host(host) and not allow_loopback:
        raise ValueError("public_base_url must not point at localhost")
    bind_host = _bind_host_for_public_host(host)

    port = parsed.port or DEFAULT_BIND_PORT
    root = Path(storage_root).expanduser() if storage_root is not None else DEFAULT_STORAGE_ROOT
    alt_hosts = tuple(_normalized_subject_alt_hosts(subject_alt_hosts, primary_host=host))
    material_dir = _material_directory(
        root,
        host=host,
        port=port,
        url=public_base_url,
        subject_alt_hosts=alt_hosts,
    )
    certificate_path = material_dir / "server.crt"
    own_key = material_dir / "server.key"
    # One key per Mac (`sharing.certificate-names-every-address`): a new name or LAN address re-issues the certificate under
    # the same key, so the pin and every link and paired device built on it stay valid. A folder made before the shared
    # key keeps the key it has, so no existing pin changes.
    key_path = own_key if own_key.exists() else root / "key.pem"

    if not certificate_path.exists() or not key_path.exists():
        _generate_material(
            certificate_path=certificate_path,
            key_path=key_path,
            hosts=(host, *alt_hosts),
        )

    spki_pin = _spki_pin_from_certificate(certificate_path)
    return RemoteAccessTLSMaterial(
        bind_host=bind_host,
        certificate_path=str(certificate_path),
        key_path=str(key_path),
        spki_pin=spki_pin,
    )


def material_manifest_json(material: RemoteAccessTLSMaterial) -> str:
    """Serialize a material manifest for the Swift launcher."""

    return json.dumps(asdict(material), sort_keys=True)


def uvicorn_ssl_kwargs_from_env(env: Mapping[str, str] | None = None) -> dict[str, str]:
    """Translate TLS env vars into uvicorn keyword arguments."""

    source = env if env is not None else os.environ
    certfile = source.get("FICHERO_TLS_CERTFILE", "").strip()
    keyfile = source.get("FICHERO_TLS_KEYFILE", "").strip()
    if not certfile and not keyfile:
        return {}
    if not certfile or not keyfile:
        raise ValueError("Both FICHERO_TLS_CERTFILE and FICHERO_TLS_KEYFILE are required")
    return {
        "ssl_certfile": certfile,
        "ssl_keyfile": keyfile,
    }


def _validate_public_base_url(raw: str) -> ParseResult:
    value = raw.strip()
    if not value:
        raise ValueError("public_base_url is required")

    parsed = urlparse(value)
    if parsed.scheme != "https":
        raise ValueError("public_base_url must use https")
    if parsed.hostname is None:
        raise ValueError("public_base_url must include a host name")
    if parsed.path not in ("", "/"):
        raise ValueError("public_base_url must not include a path")
    if parsed.query:
        raise ValueError("public_base_url must not include a query string")
    if parsed.fragment:
        raise ValueError("public_base_url must not include a fragment")
    return parsed


def validate_tailnet_url(raw: str) -> str:
    """Return a normalized tailscale-serve URL safe to advertise for pairing."""
    parsed = _validate_public_base_url(raw)
    host = (parsed.hostname or "").lower()
    if not host.endswith(".ts.net"):
        raise ValueError("tailnet_url must use a .ts.net host")
    if _is_loopback_host(host):
        raise ValueError("tailnet_url must not point at localhost")
    port = f":{parsed.port}" if parsed.port else ""
    return f"https://{host}{port}"


def validate_spki_pin(raw: str) -> str:
    """Return a normalized SPKI pin or raise for missing/invalid values."""
    value = raw.strip()
    if not value:
        raise ValueError("spki_pin is required")
    try:
        decoded = base64.b64decode(value, validate=True)
    except binascii.Error as exc:
        raise ValueError("spki_pin must be valid base64") from exc
    if not decoded:
        raise ValueError("spki_pin is required")
    return base64.b64encode(decoded).decode("ascii")


def _is_loopback_host(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _bind_host_for_public_host(host: str) -> str:
    """Return a safe local bind target for a reachable private URL.

    The engine bind stays loopback even when we advertise a reachable remote
    URL. Tailscale serve / the external transport is the network perimeter;
    sharing must not move the app's local listener off 127.0.0.1.
    """

    if _is_loopback_host(host):
        return host

    try:
        ipaddress.ip_address(host)
    except ValueError:
        # A `.ts.net` host is reached through `tailscale serve --tcp`, which forwards to this
        # loopback listener (#5311): the engine's own TLS, and the pin, hold end to end.
        if not host.lower().endswith((".local", ".ts.net")):
            raise ValueError(
                "public_base_url must use a literal IP address, .local or .ts.net host so "
                "the engine can bind to a real local Mac address or sit behind tailscale serve."
            )

    return "127.0.0.1"


def _normalized_subject_alt_hosts(
    subject_alt_hosts: Sequence[str],
    *,
    primary_host: str,
) -> list[str]:
    normalized: list[str] = []
    seen = {primary_host.lower()}
    for raw_host in subject_alt_hosts:
        host = raw_host.strip()
        if not host:
            continue
        key = host.lower()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(host)
    return normalized


def _material_directory(
    root: Path,
    *,
    host: str,
    port: int,
    url: str,
    subject_alt_hosts: Sequence[str] = (),
) -> Path:
    digest_input = json.dumps(
        {
            "url": url,
            "subject_alt_hosts": list(subject_alt_hosts),
        },
        sort_keys=True,
    )
    digest = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()[:16]
    safe_host = re.sub(r"[^A-Za-z0-9._-]+", "_", host).strip("._-") or "host"
    return root / f"{safe_host}-{port}-{digest}"


def _generate_material(*, certificate_path: Path, key_path: Path, hosts: Sequence[str]) -> None:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    certificate_path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(certificate_path.parent, 0o700)
    if key_path.parent != certificate_path.parent:  # the shared key lives in the folder above
        os.chmod(key_path.parent, 0o700)

    if key_path.exists():
        private_key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    else:
        private_key = ec.generate_private_key(ec.SECP384R1())
    subject = issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hosts[0])])
    certificate = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc) - timedelta(days=1))
        .not_valid_after(datetime.now(timezone.utc) + _MAX_CERT_AGE)
        .add_extension(_subject_alt_name(hosts), critical=False)
        .sign(private_key, hashes.SHA384())
    )

    certificate_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    if not key_path.exists():
        fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # owner-only from the first byte
        with os.fdopen(fd, "wb") as handle:
            handle.write(
                private_key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.TraditionalOpenSSL,
                    encryption_algorithm=serialization.NoEncryption(),
                )
            )
    os.chmod(certificate_path, 0o600)
    os.chmod(key_path, 0o600)


def _next_path(path: Path) -> Path:
    return path.with_name(path.name + ".next")


def next_certificate_pin(certificate_path: Path | str) -> str | None:
    """The pin of the prepared next certificate, or None when none is prepared."""
    next_certificate = _next_path(Path(certificate_path))
    return _spki_pin_from_certificate(next_certificate) if next_certificate.exists() else None


def prepare_next_certificate(certificate_path: Path | str, key_path: Path | str) -> str:
    """`crypto.cert.rotation-with-pin-rollover`: make a new key and a certificate for the same names beside the current
    ones and return its pin, so the host can announce it before switching. The current material is untouched; asking
    again returns the same pin."""
    from cryptography import x509

    certificate, key = Path(certificate_path), Path(key_path)
    announced = next_certificate_pin(certificate)
    if announced is not None:
        return announced
    names = x509.load_pem_x509_certificate(certificate.read_bytes()).extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    hosts = [str(name.value) for name in names]
    next_key = _next_path(key)
    next_key.unlink(missing_ok=True)  # a key left by an interrupted preparation is not trusted
    _generate_material(certificate_path=_next_path(certificate), key_path=next_key, hosts=hosts)
    return _spki_pin_from_certificate(_next_path(certificate))


def switch_to_next_certificate(certificate_path: Path | str, key_path: Path | str) -> str:
    """Make the prepared next certificate and key the current ones and return the new pin; the old material is replaced.
    A certificate kept for another address under the same shared key is removed, so it is re-issued under the new key."""
    certificate, key = Path(certificate_path), Path(key_path)
    if next_certificate_pin(certificate) is None or not _next_path(key).exists():
        raise ValueError("no next certificate is prepared: announce one first")
    os.replace(_next_path(key), key)
    os.replace(_next_path(certificate), certificate)
    if key.parent != certificate.parent:  # the shared key: every other folder's certificate was made under the old one
        for other in key.parent.glob("*/server.crt"):
            if other != certificate and not (other.parent / "server.key").exists():
                other.unlink()
    return _spki_pin_from_certificate(certificate)


def _subject_alt_name(hosts: Sequence[str]) -> x509.SubjectAlternativeName:
    from cryptography import x509

    names: list[x509.GeneralName] = []
    for host in hosts:
        try:
            names.append(x509.IPAddress(ipaddress.ip_address(host)))
        except ValueError:
            names.append(x509.DNSName(host))
    return x509.SubjectAlternativeName(names)


def _spki_pin_from_certificate(certificate_path: Path) -> str:
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization

    pem = certificate_path.read_text(encoding="utf-8")
    der = _pem_to_der(pem)
    certificate = x509.load_der_x509_certificate(der)
    spki = certificate.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return base64.b64encode(spki).decode("ascii")


def _pem_to_der(pem: str) -> bytes:
    body = "".join(
        line.strip()
        for line in pem.splitlines()
        if "BEGIN CERTIFICATE" not in line and "END CERTIFICATE" not in line
    )
    return base64.b64decode(body)
