"""The engine completes a TLS 1.3 handshake limited to X25519MLKEM768, as server and as client.

Python 3.12's ssl has no set_groups and set_ecdh_curve refuses the hybrid name, so nothing here sets a group on the
engine: it relies on the OpenSSL 3.5 defaults. The peer is the openssl CLI (3.5 or newer), which is skipped with its
reason when absent. `test_the_engines_openssl_has_the_hybrid` never skips: on an OpenSSL below 3.5 it fails.

Spec: crypto.tls.engine-negotiates-hybrid.
"""

from __future__ import annotations

import re
import shutil
import socket
import ssl
import subprocess
import threading
from contextlib import closing, contextmanager

import pytest

from fichero_server.core.tls import https_context
from fichero_server.security.remote_access_tls import prepare_remote_access_tls

GROUP = "X25519MLKEM768"


def _openssl_cli() -> str | None:
    for candidate in (shutil.which("openssl"), "/opt/homebrew/bin/openssl", "/usr/local/bin/openssl"):
        if not candidate:
            continue
        out = subprocess.run([candidate, "version"], capture_output=True, text=True, check=False).stdout
        found = re.match(r"OpenSSL (\d+)\.(\d+)", out)
        if found and (int(found[1]), int(found[2])) >= (3, 5):
            return candidate
    return None


OPENSSL = _openssl_cli()
needs_cli = pytest.mark.skipif(OPENSSL is None, reason="no openssl CLI 3.5 or newer on PATH, /opt/homebrew or /usr/local")


def _free_port() -> int:
    with closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def material(tmp_path):
    return prepare_remote_access_tls("https://127.0.0.1:8765", storage_root=tmp_path, allow_loopback=True)


def test_the_engines_openssl_has_the_hybrid():
    assert ssl.OPENSSL_VERSION_INFO[:2] >= (3, 5), f"the engine's Python is on {ssl.OPENSSL_VERSION}: no ML-KEM"


@needs_cli
def test_the_engine_as_server_negotiates_the_hybrid(material):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    context.load_cert_chain(material.certificate_path, material.key_path)
    with closing(socket.socket()) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        served: list[str] = []

        def serve() -> None:
            try:
                conn, _ = listener.accept()
                with context.wrap_socket(conn, server_side=True) as tls:
                    served.append(tls.version())
            except ssl.SSLError as err:
                served.append(f"error: {err}")

        thread = threading.Thread(target=serve)
        thread.start()
        out = subprocess.run(
            [OPENSSL, "s_client", "-connect", f"127.0.0.1:{port}", "-tls1_3", "-groups", GROUP, "-CAfile",
             material.certificate_path, "-verify_hostname", "127.0.0.1"],
            input="", capture_output=True, text=True, timeout=30, check=False)
        thread.join(timeout=30)
    assert served == ["TLSv1.3"], out.stderr
    assert f"Negotiated TLS1.3 group: {GROUP}" in out.stdout, out.stdout


@contextmanager
def _hybrid_only_server(material):
    port = _free_port()
    proc = subprocess.Popen(
        [OPENSSL, "s_server", "-accept", f"127.0.0.1:{port}", "-tls1_3", "-groups", GROUP, "-www",
         "-cert", material.certificate_path, "-key", material.key_path],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.1).close()
                break
            except OSError:
                threading.Event().wait(0.1)
        yield port
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@needs_cli
def test_the_engines_https_context_connects_to_a_hybrid_only_server(material):
    https_context.cache_clear()
    try:
        context = https_context()
        context.load_verify_locations(material.certificate_path)
        with _hybrid_only_server(material) as port, socket.create_connection(("127.0.0.1", port), timeout=10) as raw:
            with context.wrap_socket(raw, server_hostname="127.0.0.1") as tls:
                assert tls.version() == "TLSv1.3"
    finally:
        https_context.cache_clear()  # the cached context now trusts the test certificate
