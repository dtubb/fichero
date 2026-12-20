"""`crypto.cert.rotation-with-pin-rollover`: a device keeps the host's announced next pin beside the current one, accepts
either, and after it connects on the next one makes it the current pin and drops the old."""
from __future__ import annotations

import base64

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from fichero_cli import pairing
from fichero_cli.client import FicheroError
from test_pairing_pins_a_p384_host import p384_server  # noqa: F401  (registers the fixture: a TLS host and its key's SPKI)


def _pin(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _other_spki() -> bytes:
    return ec.generate_private_key(ec.SECP384R1()).public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


@pytest.fixture
def served(request):
    return request.getfixturevalue("p384_server")


@pytest.fixture(autouse=True)
def store(monkeypatch, tmp_path):
    monkeypatch.setattr(pairing, "DEVICES_PATH", tmp_path / "paired-devices.json")


def _paired(url: str, spki: str) -> str:
    key = pairing.engine_key(url, None)
    pairing._write_store({key: {"device_token": "t", "device_id": "d", "name": "n", "host": "h", "spki": spki}})
    return key


def test_the_current_pin_still_connects_and_nothing_is_rewritten(served):
    url, spki = served
    key = _paired(url, _pin(spki))
    pairing.store_next_pin(url, _pin(_other_spki()))
    assert pairing.pinned_context(url) is not None
    entry = pairing._read_store()[key]
    assert entry["spki"] == _pin(spki) and "spki_next" in entry


def test_a_host_on_the_next_pin_connects_and_the_next_becomes_current(served):
    url, spki = served
    key = _paired(url, _pin(_other_spki()))  # the old certificate's pin; the host now serves another key
    pairing.store_next_pin(url, _pin(spki))
    assert pairing.pinned_context(url) is not None
    entry = pairing._read_store()[key]
    assert entry["spki"] == _pin(spki)
    assert "spki_next" not in entry


def test_a_key_that_is_neither_is_refused_and_says_to_pair_again(served):
    url, _ = served
    key = _paired(url, _pin(_other_spki()))
    pairing.store_next_pin(url, _pin(_other_spki()))
    before = pairing._read_store()[key]
    with pytest.raises(FicheroError, match="pair this device again"):
        pairing.pinned_context(url)
    assert pairing._read_store()[key] == before


def test_a_next_pin_is_refused_for_a_host_not_paired_by_a_pin(tmp_path):
    with pytest.raises(FicheroError, match="pair it again"):
        pairing.store_next_pin("https://nowhere.local:8765", _pin(b"x"))
