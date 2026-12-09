"""The sharing report says whether the engine's OpenSSL can do the hybrid key exchange.

Python 3.12 cannot read the negotiated group from an accepted connection, so the field names say "engine", not "device".
Spec: crypto.tls.sharing-reports-key-exchange.
"""

from __future__ import annotations

import ssl
from types import SimpleNamespace

import pytest

from fichero_server.security import multiuser, sharing_report


def _report(monkeypatch):
    monkeypatch.setattr(sharing_report, "_facts", lambda: (8765, "", False, "none", "", ["127.0.0.1:8765"]))
    monkeypatch.setattr(sharing_report, "address_rows", lambda facts=None: [])
    monkeypatch.setattr(sharing_report, "_certificate_names", lambda: [])
    monkeypatch.setattr(multiuser, "multiuser_enabled", lambda: False)
    return sharing_report.sharing_report(SimpleNamespace(list_devices=lambda: []))


@pytest.mark.parametrize(
    ("info", "version", "hybrid"),
    [((3, 0, 16, 0, 0), "3.0.16", False), ((3, 4, 9, 0, 0), "3.4.9", False), ((3, 5, 0, 0, 0), "3.5.0", True),
     ((3, 6, 1, 0, 0), "3.6.1", True)],
)
def test_the_report_names_the_engines_openssl_and_whether_it_has_the_hybrid(monkeypatch, info, version, hybrid):
    monkeypatch.setattr(ssl, "OPENSSL_VERSION_INFO", info)
    report = _report(monkeypatch)
    assert report.engine_openssl == version
    assert report.engine_hybrid_key_exchange_available is hybrid
