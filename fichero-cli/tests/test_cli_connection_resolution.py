"""Which server the CLI dials, and which credential it sends (#4227).

Everything here goes through a real `FicheroClient` over an
`httpx.MockTransport`, so the assertions are about the request the CLI would
actually put on the wire — base URL, `Authorization`, and the
`X-Fichero-Library-Path` header — with no live server involved.

Transport note verified against the code, not assumed: this client has exactly
one transport, an HTTP(S) base URL. There is no Unix-domain-socket client path
here — `engine_manager.start` can *launch* the server on a UDS
(`FICHERO_UDS_PATH`, see `test_cli_engine_transport.py`), and the Swift app
dials one, but `FicheroClient` always speaks HTTP(S) to `base_url`.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from fichero_cli import FicheroClient
from fichero_cli import __main__ as cli_main
from fichero_cli import client as client_module

runner = CliRunner()


def _capturing_transport(requests: list[httpx.Request]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"status": "ok"})

    return httpx.MockTransport(handler)


@pytest.fixture
def captured_requests(monkeypatch):
    """Route every CLI-built client through a recording mock transport."""
    requests: list[httpx.Request] = []
    transport = _capturing_transport(requests)
    real_client = FicheroClient

    def factory(**kwargs):
        return real_client(transport=transport, **kwargs)

    monkeypatch.setattr(cli_main, "FicheroClient", factory)
    return requests


# -- base URL selection ----------------------------------------------------


def test_default_base_url_is_https_loopback_8765():
    """#4468: the engine mandates TLS on TCP, so an http:// default could
    never work against the engine we ship — a default that cannot work is a
    trap. Fail-closed loopback/HTTPS is the standing transport rule."""
    with FicheroClient(token="", transport=httpx.MockTransport(lambda r: httpx.Response(200))) as client:
        assert client.base_url == "https://127.0.0.1:8765"
        assert client.base_url == client_module.DEFAULT_BASE_URL


def test_env_api_url_overrides_the_default(monkeypatch):
    monkeypatch.setenv("FICHERO_API_URL", "https://engine.example:9443")

    with FicheroClient(token="") as client:
        assert client.base_url == "https://engine.example:9443"


def test_explicit_base_url_beats_the_env(monkeypatch):
    monkeypatch.setenv("FICHERO_API_URL", "https://from-env.example:9443")

    with FicheroClient(base_url="https://explicit.example:8765", token="") as client:
        assert client.base_url == "https://explicit.example:8765"


def test_trailing_slash_is_stripped_so_paths_do_not_double_up(captured_requests):
    result = runner.invoke(
        cli_main.app, ["--base-url", "https://remote.example:8765/", "health"]
    )

    assert result.exit_code == 0, result.output
    assert str(captured_requests[0].url) == "https://remote.example:8765/api/health"


def test_cli_dials_the_selected_base_url(captured_requests):
    result = runner.invoke(
        cli_main.app, ["--base-url", "https://remote.example:8765", "health"]
    )

    assert result.exit_code == 0, result.output
    assert captured_requests[0].url.host == "remote.example"
    assert captured_requests[0].url.scheme == "https"


# -- auth token sourcing ---------------------------------------------------


def test_token_flag_is_sent_as_bearer(captured_requests):
    result = runner.invoke(cli_main.app, ["--token", "flag-token", "health"])

    assert result.exit_code == 0, result.output
    assert captured_requests[0].headers["Authorization"] == "Bearer flag-token"


def test_session_token_env_is_used_when_no_flag(monkeypatch, captured_requests):
    monkeypatch.setenv("FICHERO_SESSION_TOKEN", "session-env-token")

    result = runner.invoke(cli_main.app, ["health"])

    assert result.exit_code == 0, result.output
    assert captured_requests[0].headers["Authorization"] == "Bearer session-env-token"


def test_bootstrap_key_file_is_used_on_loopback(isolated_cli_env, captured_requests):
    isolated_cli_env.write_text("key-file-token\n", encoding="utf-8")

    result = runner.invoke(cli_main.app, ["health"])

    assert result.exit_code == 0, result.output
    assert captured_requests[0].headers["Authorization"] == "Bearer key-file-token"


def test_remote_base_url_never_sends_the_loopback_bootstrap_key(
    isolated_cli_env, captured_requests
):
    """A loopback-only bootstrap secret must not leak to a remote host."""
    isolated_cli_env.write_text("loopback-only-secret\n", encoding="utf-8")

    result = runner.invoke(
        cli_main.app, ["--base-url", "https://remote.example:8765", "health"]
    )

    assert result.exit_code == 0, result.output
    assert "Authorization" not in captured_requests[0].headers


def test_no_credential_anywhere_sends_no_authorization_header(
    monkeypatch, captured_requests, tmp_path
):
    from fichero_cli import client as client_module

    # Hermetic: this machine may have a real key file at either search
    # location (the plain path or the sandboxed app's container).
    monkeypatch.setattr(client_module, "_TOKEN_PATH", tmp_path / "absent-key")
    monkeypatch.setattr(
        client_module, "_CONTAINER_TOKEN_PATH", tmp_path / "absent-container-key"
    )
    result = runner.invoke(cli_main.app, ["health"])

    assert result.exit_code == 0, result.output
    assert "Authorization" not in captured_requests[0].headers


# -- library scoping -------------------------------------------------------


def test_library_flag_becomes_the_library_path_header(captured_requests, tmp_path):
    library = tmp_path / "Marshall Diaries.fichero"
    result = runner.invoke(cli_main.app, ["--library", str(library), "health"])

    assert result.exit_code == 0, result.output
    header = captured_requests[0].headers["X-Fichero-Library-Path"]
    assert "Marshall%20Diaries.fichero" in header


def test_library_env_var_is_honoured(monkeypatch, captured_requests, tmp_path):
    library = tmp_path / "FromEnv.fichero"
    monkeypatch.setenv("FICHERO_LIBRARY_PATH", str(library))

    result = runner.invoke(cli_main.app, ["health"])

    assert result.exit_code == 0, result.output
    assert captured_requests[0].headers["X-Fichero-Library-Path"].endswith(
        "FromEnv.fichero"
    )


class TestLoopbackTrustFailsClosed:
    """#4468: loopback https anchors the engine's OWN cert; a missing cert
    is a refusal that NAMES the path searched — never a silent fallback to
    unverified, never verify=False."""

    def test_missing_material_fails_closed_naming_the_path(self, monkeypatch, tmp_path):
        from fichero_cli import client as client_module
        from fichero_cli.client import FicheroError

        import fichero_server.security.remote_access_tls as tls

        monkeypatch.delenv("SSL_CERT_FILE", raising=False)
        monkeypatch.setattr(tls, "DEFAULT_STORAGE_ROOT", tmp_path / "Remote Access")
        # Hermetic: the second search root (the app container) may hold real
        # certs on a developer machine.
        monkeypatch.setattr(client_module, "_CONTAINER_SUPPORT", tmp_path / "Container")
        with pytest.raises(FicheroError) as caught:
            client_module._loopback_trust("https://127.0.0.1:8765")
        message = str(caught.value)
        assert "Remote Access" in message and "server.crt" in message, (
            "the refusal must name the path it looked for"
        )
        assert "unverified" in message

    def test_existing_material_becomes_a_trust_anchor(self, monkeypatch, tmp_path):
        """A real self-signed cert on disk loads as an anchor (no
        verify=False anywhere).

        `_loopback_trust` deliberately DIALS the host:port to read what the
        engine actually serves, then matches it byte-for-byte against
        candidate files on disk (#4468's same-subject/wrong-anchor fix,
        2026-08-27) — a real network call by design, for production use.
        A unit test calling it directly against the literal default port
        8765 must not let that dial reach whatever is actually listening
        there: on a dev machine that is the maintainer's own running app,
        and the test's outcome must never depend on whether that happens
        to be up (found live, undialed: this repro'd against the real
        app). Mock `ssl.get_server_certificate` to return the SAME material
        this test just generated — "the engine serves this exact cert" is
        precisely the scenario under test, without dialing anything.
        """
        import ssl

        from fichero_cli import client as client_module

        import fichero_server.security.remote_access_tls as tls

        root = tmp_path / "Remote Access"
        material = tls.prepare_remote_access_tls(
            "https://127.0.0.1:8765", storage_root=root, allow_loopback=True
        )
        monkeypatch.setattr(tls, "DEFAULT_STORAGE_ROOT", root)
        # Hermetic: the second search root (the app container) may hold real
        # certs on a developer machine.
        monkeypatch.setattr(client_module, "_CONTAINER_SUPPORT", tmp_path / "Container")
        from pathlib import Path as _Path

        served_pem = _Path(material.certificate_path).read_text(encoding="utf-8")
        monkeypatch.setattr(
            client_module.ssl, "get_server_certificate", lambda *_a, **_k: served_pem
        )
        context = client_module._loopback_trust("https://127.0.0.1:8765")
        assert isinstance(context, ssl.SSLContext)
        assert context.verify_mode == ssl.CERT_REQUIRED
        stats = context.cert_store_stats()
        assert stats["x509_ca"] >= 1 or stats["x509"] >= 1, (
            f"the engine cert at {material.certificate_path} did not load "
            "as a trust anchor"
        )

    def test_explicit_ssl_cert_file_env_bypasses_discovery(self, monkeypatch):
        """FICHERO_API_URL/SSL_CERT_FILE overrides still win (additive)."""
        import httpx

        from fichero_cli.client import FicheroClient

        monkeypatch.setenv("SSL_CERT_FILE", "/tmp/nonexistent.pem")
        # Construction must not call _loopback_trust (which would raise on a
        # machine with no material); it defers to httpx's env handling. Use a
        # mock transport so no real dial happens either.
        client = FicheroClient(
            token="", transport=httpx.MockTransport(lambda r: httpx.Response(200))
        )
        client.close()

    def test_uds_env_bypasses_loopback_trust(self, monkeypatch):
        """FICHERO_UDS=<path> dials the socket and must NOT read a loopback cert.

        Regression: the loopback-trust block ran before the UDS check, so
        setting FICHERO_UDS still tried to read a TLS cert from :8765 and
        aborted every call when the engine was UDS-only (the running app).
        """
        from fichero_cli import client as client_module
        from fichero_cli.client import FicheroClient

        monkeypatch.setenv("FICHERO_UDS", "/tmp/fichero-uds-test.sock")

        def _boom(*_a, **_k):
            raise AssertionError(
                "_loopback_trust must not be called for a UDS connection"
            )

        monkeypatch.setattr(client_module, "_loopback_trust", _boom)
        # token="" skips disk discovery; no transport passed so the client
        # builds its own UDS transport. Construction must not raise.
        client = FicheroClient(token="")
        try:
            assert client._uds_path == "/tmp/fichero-uds-test.sock"
            assert client.base_url == "http://fichero-app"
        finally:
            client.close()


def _long_home(monkeypatch, tmp_path):
    long_home = tmp_path / ("a" * 60) / ("b" * 40)
    long_home.mkdir(parents=True)
    monkeypatch.setattr(client_module.Path, "home", classmethod(lambda cls: long_home))
    for var in ("FICHERO_UDS", "FICHERO_API_URL"):
        monkeypatch.delenv(var, raising=False)


def test_long_home_without_a_private_fallback_directory_never_dials(monkeypatch, tmp_path):
    """Over 104 bytes the socket moves to /tmp/fichero-<uid>; a missing directory is never dialled."""
    _long_home(monkeypatch, tmp_path)
    monkeypatch.setattr(client_module.os, "getuid", lambda: 4242424)  # no such /tmp/fichero-4242424
    assert client_module._app_socket_to_dial("https://127.0.0.1:8765", base_url_was_explicit=False) is None


def test_long_home_fallback_directory_owned_by_someone_else_is_refused(monkeypatch, tmp_path):
    """A /tmp/fichero-<uid> whose owner is not the caller is not ours: never dial a socket in it."""
    _long_home(monkeypatch, tmp_path)
    fake_uid = 4242425  # the directory below belongs to the real uid, so its owner differs from this one
    fallback = Path(f"/tmp/fichero-{fake_uid}")
    fallback.mkdir(mode=0o700, exist_ok=True)
    try:
        monkeypatch.setattr(client_module.os, "getuid", lambda: fake_uid)
        assert client_module._app_socket_to_dial("https://127.0.0.1:8765", base_url_was_explicit=False) is None
    finally:
        fallback.rmdir()


def test_the_cli_attaches_to_the_test_apps_own_engine_socket(monkeypatch, tmp_path):
    """#8322 item 3: FICHERO_APP_BUNDLE_ID names the app whose container holds the engine socket, so the CLI and the test
    app share one engine; the owner's app, and a TCP engine on 8765, are never the answer for it."""
    import socket as socket_module
    import tempfile

    home = Path(tempfile.mkdtemp(prefix="h", dir="/tmp"))
    sockets = {}
    for bundle in ("app.fichero.fichero", "app.fichero.fichero.test"):
        folder = home / "Library" / "Containers" / bundle / "Data" / "tmp"
        folder.mkdir(parents=True)
        listener = socket_module.socket(socket_module.AF_UNIX, socket_module.SOCK_STREAM)
        listener.bind(str(folder / "fichero.sock"))
        sockets[bundle] = (listener, str(folder / "fichero.sock"))
    try:
        monkeypatch.setattr(client_module.Path, "home", classmethod(lambda cls: home))
        for var in ("FICHERO_UDS", "FICHERO_API_URL"):
            monkeypatch.delenv(var, raising=False)
        monkeypatch.setenv("FICHERO_APP_BUNDLE_ID", "app.fichero.fichero.test")
        answer = client_module._app_socket_to_dial("https://127.0.0.1:8765", base_url_was_explicit=False)
        assert answer == sockets["app.fichero.fichero.test"][1] and answer != sockets["app.fichero.fichero"][1]
    finally:
        for listener, _ in sockets.values():
            listener.close()
        shutil.rmtree(home, ignore_errors=True)
