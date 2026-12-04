"""`crypto.tls.sharing-reports-key-exchange`: the sharing report says whether this engine can negotiate the hybrid.

Python 3.12's `ssl` cannot read the group a connection negotiated, so the report carries the engine's capability, named
as one: the OpenSSL version it runs on and whether that version has ML-KEM (OpenSSL 3.5 or newer).
"""

from __future__ import annotations

import ssl

import pytest

from fichero_server.security import sharing_report


@pytest.mark.parametrize(
    ("info", "banner", "available"),
    [
        ((3, 0, 16, 0, 0), "OpenSSL 3.0.16 11 Feb 2025", False),
        ((3, 4, 9, 0, 0), "OpenSSL 3.4.9", False),
        ((3, 5, 0, 0, 0), "OpenSSL 3.5.0 8 Apr 2025", True),
        ((4, 0, 1, 0, 0), "OpenSSL 4.0.1", True),
    ],
)
def test_capability_follows_the_openssl_the_engine_runs_on(monkeypatch, info, banner, available):
    monkeypatch.setattr(ssl, "OPENSSL_VERSION_INFO", info)
    monkeypatch.setattr(ssl, "OPENSSL_VERSION", banner)
    assert sharing_report.key_exchange_capability() == {
        "engine_openssl_version": banner,
        "engine_hybrid_key_exchange_available": available,
    }


def test_the_health_model_carries_both_named_fields():
    from fichero_server.models import SharingHealth

    fields = SharingHealth.model_fields
    assert "engine_openssl_version" in fields
    assert "engine_hybrid_key_exchange_available" in fields
    assert not any("negotiated" in name for name in fields)  # nothing claims a per-connection reading
