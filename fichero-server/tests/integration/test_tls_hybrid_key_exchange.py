"""`crypto.tls.engine-negotiates-hybrid`: the engine's TLS speaks the X25519MLKEM768 hybrid key exchange.

Python 3.12's `ssl` has no `set_groups` and `set_ecdh_curve` refuses the hybrid name, so nothing here sets a group: the
hybrid comes from the OpenSSL the interpreter links (3.5 or newer) and its defaults. A test below the floor fails, it does
not skip: that is the defect `crypto.tls.engine-openssl-floor` exists to catch. Only the missing client tool skips.
"""

from __future__ import annotations

import re
import shutil
import socket
import ssl
import subprocess
import threading
import urllib.request

import pytest

from fichero_server.core import tls
from fichero_server.security.remote_access_tls import prepare_remote_access_tls

HYBRID = "X25519MLKEM768"


def _openssl_cli() -> str:
    path = shutil.which("openssl")
    if path is None:
        pytest.skip("the openssl command-line tool is not installed; the hybrid handshake cannot be probed")
    banner = subprocess.run([path, "version"], capture_output=True, text=True, check=True).stdout
    match = re.search(r"OpenSSL (\d+)\.(\d+)", banner)
    if match is None or (int(match[1]), int(match[2])) < (3, 5):
        pytest.skip(f"the openssl command-line tool is {banner.strip()!r}; the hybrid group needs 3.5 or newer")
    return path


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _material(tmp_path, port):
    return prepare_remote_access_tls(f"https://127.0.0.1:{port}", storage_root=tmp_path, allow_loopback=True)


def test_engine_server_negotiates_the_hybrid_with_a_hybrid_only_client(tmp_path):
    cli = _openssl_cli()
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    material = _material(tmp_path, port)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(material.certificate_path, material.key_path)

    def serve():
        try:
            conn, _ = listener.accept()
            with context.wrap_socket(conn, server_side=True) as tls_conn:
                tls_conn.recv(1)
        except (ssl.SSLError, OSError):
            pass  # a failed handshake shows in the client's output below

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    done = subprocess.run(
        [cli, "s_client", "-connect", f"127.0.0.1:{port}", "-tls1_3", "-groups", HYBRID, "-brief"],
        input="",
        capture_output=True,
        text=True,
        timeout=30,
    )
    listener.close()
    output = done.stdout + done.stderr
    assert "TLSv1.3" in output, output
    assert HYBRID in output, output


def test_engine_https_context_connects_to_a_server_that_offers_only_the_hybrid(tmp_path, monkeypatch):
    cli = _openssl_cli()
    port = _free_port()
    material = _material(tmp_path, port)
    monkeypatch.setattr("certifi.where", lambda: material.certificate_path)  # trust the engine's own certificate
    tls.https_context.cache_clear()
    server = subprocess.Popen(
        [cli, "s_server", "-accept", f"127.0.0.1:{port}", "-cert", material.certificate_path,
         "-key", material.key_path, "-tls1_3", "-groups", HYBRID, "-www"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        for _ in range(100):
            with socket.socket() as probe:
                if probe.connect_ex(("127.0.0.1", port)) == 0:
                    break
            import time

            time.sleep(0.1)
        with urllib.request.urlopen(f"https://127.0.0.1:{port}/", context=tls.https_context(), timeout=20) as reply:
            body = reply.read().decode("utf-8", "replace")
        assert "TLSv1.3" in body, body[:400]  # the server offers no other group, so success is the hybrid
    finally:
        server.terminate()
        server.wait(timeout=10)
        tls.https_context.cache_clear()
