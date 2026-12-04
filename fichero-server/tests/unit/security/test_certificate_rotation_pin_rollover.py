"""crypto.cert.rotation-with-pin-rollover, engine half: the next certificate is prepared and its pin announced
before the host switches to it; the old material is gone after the switch (#5049, #7214).

Spec: docs/contributor_manual/specs/transport/cryptography-policy.md, "The sharing certificate". The device side (accept
the old pin or the next one for a window) is the Swift and CLI half.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from fichero_server.security import remote_access_tls as tls

_URL = "https://192.168.1.20:8765"


def _material(root):
    return tls.prepare_remote_access_tls(_URL, storage_root=root, subject_alt_hosts=["127.0.0.1", "localhost"])


def test_preparing_the_next_certificate_announces_a_different_pin_and_leaves_the_current_one_serving(tmp_path):
    current = _material(tmp_path)
    cert, key = Path(current.certificate_path), Path(current.key_path)
    before = (cert.read_bytes(), key.read_bytes())
    announced = tls.prepare_next_certificate(cert, key)
    assert announced != current.spki_pin
    assert (cert.read_bytes(), key.read_bytes()) == before
    assert tls.next_certificate_pin(cert) == announced
    assert tls.prepare_next_certificate(cert, key) == announced  # asking again does not move the announced pin


def test_the_next_certificate_names_the_same_hosts(tmp_path):
    from cryptography import x509

    current = _material(tmp_path)
    cert, key = Path(current.certificate_path), Path(current.key_path)
    tls.prepare_next_certificate(cert, key)
    names = lambda path: sorted(map(str, x509.load_pem_x509_certificate(path.read_bytes()).extensions.get_extension_for_class(x509.SubjectAlternativeName).value))  # noqa: E731
    assert names(cert.with_name(cert.name + ".next")) == names(cert)


def test_switching_makes_the_next_pin_current_and_removes_the_old_material(tmp_path):
    current = _material(tmp_path)
    cert, key = Path(current.certificate_path), Path(current.key_path)
    announced = tls.prepare_next_certificate(cert, key)
    assert tls.switch_to_next_certificate(cert, key) == announced
    assert tls._spki_pin_from_certificate(cert) == announced
    assert tls.next_certificate_pin(cert) is None
    assert not cert.with_name(cert.name + ".next").exists() and not key.with_name(key.name + ".next").exists()
    assert _material(tmp_path).spki_pin == announced  # the next start reuses it, no third key


def test_switching_with_nothing_prepared_refuses(tmp_path):
    current = _material(tmp_path)
    with pytest.raises(ValueError, match="no next certificate"):
        tls.switch_to_next_certificate(Path(current.certificate_path), Path(current.key_path))


def test_a_certificate_for_another_address_under_the_shared_key_is_reissued_after_a_switch(tmp_path):
    first = _material(tmp_path)
    other = tls.prepare_remote_access_tls("https://10.0.0.5:8765", storage_root=tmp_path)
    assert first.key_path == other.key_path  # one key per Mac
    tls.prepare_next_certificate(Path(first.certificate_path), Path(first.key_path))
    announced = tls.switch_to_next_certificate(Path(first.certificate_path), Path(first.key_path))
    again = tls.prepare_remote_access_tls("https://10.0.0.5:8765", storage_root=tmp_path)
    assert again.spki_pin == announced  # not a certificate left on the retired key


def _route(monkeypatch, tmp_path, *, owner=True):
    from fichero_server.api.routes.auth import pairing

    current = _material(tmp_path)
    monkeypatch.setenv("FICHERO_TLS_CERTFILE", current.certificate_path)
    monkeypatch.setenv("FICHERO_TLS_KEYFILE", current.key_path)
    monkeypatch.setattr(pairing, "_pairing_user", lambda *_: SimpleNamespace(is_owner=owner, id="u"))
    return pairing, current


def test_the_routes_announce_then_switch_for_the_owner(monkeypatch, tmp_path):
    pairing, current = _route(monkeypatch, tmp_path)
    announced = pairing.announce_next_certificate(SimpleNamespace(), app_db=SimpleNamespace())
    assert announced.spki_pin != current.spki_pin
    switched = pairing.switch_certificate(SimpleNamespace(), app_db=SimpleNamespace())
    assert switched.spki_pin == announced.spki_pin


def test_the_routes_are_for_the_owner_only(monkeypatch, tmp_path):
    pairing, _ = _route(monkeypatch, tmp_path, owner=False)
    for call in (pairing.announce_next_certificate, pairing.switch_certificate):
        with pytest.raises(HTTPException) as refused:
            call(SimpleNamespace(), app_db=SimpleNamespace())
        assert refused.value.status_code == 403


def test_the_switch_route_says_so_when_nothing_was_announced(monkeypatch, tmp_path):
    pairing, _ = _route(monkeypatch, tmp_path)
    with pytest.raises(HTTPException) as refused:
        pairing.switch_certificate(SimpleNamespace(), app_db=SimpleNamespace())
    assert refused.value.status_code == 409
