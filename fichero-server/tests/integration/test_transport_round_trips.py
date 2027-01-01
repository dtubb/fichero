"""Live round trips over every transport the engine serves (#4176).

*"We need to make sure that things work via socket, via HTTPS, and via
memory. We've been testing via UDS socket, not sure if HTTPS still works or
memory python kit ever worked."* All three worked when probed by hand on
2026-07-28 — but NOTHING guarded them. `test_bind_host.py`, the closest thing,
only asserts argument construction and never binds a socket, so any of the
three could rot silently.

These bind real listeners and drive real requests. Each transport asserts the
same three things, because "the transport works" and "auth works over the
transport" are different claims and only the second one caught the CRITICAL-1
regression:

    /api/health          no token -> 200   (unauthenticated path is reachable)
    /api/actions/registry no token -> 401  (auth IS enforced)
    /api/actions/registry + token -> 200   (loopback-owner bootstrap grant works)

`/api/actions/registry` is deliberate: it needs a valid token but neither a
selected library nor request params, so a pass is an unambiguous 200 rather
than a 400 that has to be argued about.

Recovered from the stranded `transport-tests/` harness (3a638470f), which was
written as standalone assets for a manager to integrate later and never was.
That directory is gone; its profiling half lives on as
`fichero-server/scripts/profile_transports.py`.
"""

from __future__ import annotations

import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

AUTH_ENDPOINT = "/api/actions/registry"
HEALTH = "/api/health"
REPO_ROOT = Path(__file__).resolve().parents[3]
ENGINE_SRC = REPO_ROOT / "fichero-server" / "src"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _child_env(base_path: Path, token: str) -> dict[str, str]:
    from tests.integration._engine_wait import _share_real_model_cache

    # The engine's OWN home (#5187): with the real one, the engine's startup library discovery
    # walks the maintainer's libraries (`_cli_live`'s reason for its fake HOME, #4434). Only the
    # models cache is shared.
    home = base_path / "home"
    model_store = _share_real_model_cache(home)
    env = dict(os.environ)
    env.update(
        HOME=str(home),
        FICHERO_MODEL_STORE_ROOT=str(model_store),
        # Each engine gets its OWN base path: app.duckdb takes an EXCLUSIVE
        # lock, so a shared one silently prevents the second engine booting.
        FICHERO_BASE_PATH=str(base_path),
        # Pin the secret instead of scraping the user's 0600 .api-key, which
        # lives in ~/Library/Application Support and not under BASE_PATH.
        FICHERO_BOOTSTRAP_TOKEN=token,
        # The engine PERSISTS an app-supplied token to `.api-key`. Without a
        # relocated token dir that is the USER's real file: every run of this
        # module replaced it and left the live engine answering
        # `stale_bootstrap_token` to the CLI and MCP (found 2026-09-19).
        FICHERO_TOKEN_DIR=str(base_path / "token"),
        FICHERO_MULTIUSER="0",
        FICHERO_FEATURE_TIER="dev",
        FICHERO_SKIP_DEFAULT_WORKFLOWS="1",
        PYTHONPATH=str(ENGINE_SRC),
    )
    # These tests are ABOUT auth behaviour per transport, so the suite-wide
    # auth bypass must not leak in from conftest.
    env.pop("FICHERO_DISABLE_AUTH", None)
    return env


class _Engine:
    def __init__(self, proc: subprocess.Popen, token: str, client_kwargs: dict):
        self.proc = proc
        self.token = token
        self.client_kwargs = client_kwargs

    @property
    def auth_header(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"}

    def wait_ready(self) -> None:
        """Ready when /api/health answers 200 over this transport; bounded by the engine's own
        CPU progress, not the wall clock (#5187, `tests/integration/_engine_wait.py`)."""
        from tests.integration._engine_wait import wait_for_engine

        def answers() -> bool:
            with httpx.Client(timeout=5, **self.client_kwargs) as c:
                return c.get(HEALTH).status_code == 200

        why = wait_for_engine(answers, self.proc)
        if why:
            raise RuntimeError(f"engine never became ready: {why}")

    def stop(self) -> None:
        self.proc.terminate()
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)


def _spawn(args: list[str], env: dict[str, str], token: str, client_kwargs: dict) -> _Engine:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", *args],
        env=env,
        # DEVNULL, not PIPE: an undrained pipe fills and deadlocks the child on
        # shutdown, which reads as a hung teardown rather than a server problem.
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    engine = _Engine(proc, token, client_kwargs)
    try:
        engine.wait_ready()
    except Exception:
        engine.stop()
        raise
    return engine


@pytest.fixture(scope="module")
def uds_engine():
    token = secrets.token_urlsafe(24)
    base = Path(tempfile.mkdtemp(prefix="fichero-uds-"))
    # AF_UNIX sun_path caps near 104 bytes, so the socket goes in a SHORT tmp
    # dir rather than beside the (long) pytest tmp path.
    sock = Path(tempfile.mkdtemp(dir="/tmp", prefix="fsk-")) / "e.sock"
    engine = _spawn(
        # The PRODUCTION target: uds_transport wraps the app and stamps the
        # transport marker. Serving fichero_server.api.main directly over a socket
        # makes every request read as non-loopback and 403 — a false failure.
        ["fichero_server.api.uds_transport:app", "--uds", str(sock)],
        _child_env(base, token),
        token,
        {"transport": httpx.HTTPTransport(uds=str(sock)), "base_url": "http://localhost"},
    )
    yield engine
    engine.stop()
    shutil.rmtree(base, ignore_errors=True)
    shutil.rmtree(sock.parent, ignore_errors=True)


@pytest.fixture(scope="module")
def https_engine():
    from fichero_server.security.remote_access_tls import prepare_remote_access_tls

    token = secrets.token_urlsafe(24)
    base = Path(tempfile.mkdtemp(prefix="fichero-tls-"))
    port = _free_port()
    material = prepare_remote_access_tls(
        f"https://127.0.0.1:{port}", storage_root=base, allow_loopback=True
    )
    engine = _spawn(
        [
            "fichero_server.api.main:app",
            "--host", "127.0.0.1",
            "--port", str(port),
            "--ssl-certfile", material.certificate_path,
            "--ssl-keyfile", material.key_path,
        ],
        _child_env(base, token),
        token,
        # verify=False: the cert is a locally generated loopback identity, and
        # what is under test is that TLS TERMINATES and serves, not the PKI.
        {"verify": False, "base_url": f"https://127.0.0.1:{port}"},
    )
    yield engine
    engine.stop()
    shutil.rmtree(base, ignore_errors=True)


@pytest.mark.parametrize("fixture_name", ["uds_engine", "https_engine"])
def test_health_is_reachable_without_a_token(fixture_name, request):
    engine = request.getfixturevalue(fixture_name)
    with httpx.Client(timeout=15, **engine.client_kwargs) as client:
        response = client.get(HEALTH)

    assert response.status_code == 200, response.text
    assert response.json().get("status") in {"healthy", "ok"}, response.text


@pytest.mark.parametrize("fixture_name", ["uds_engine", "https_engine"])
def test_auth_is_enforced_without_a_token(fixture_name, request):
    engine = request.getfixturevalue(fixture_name)
    with httpx.Client(timeout=15, **engine.client_kwargs) as client:
        response = client.get(AUTH_ENDPOINT)

    assert response.status_code == 401, f"expected 401, got {response.status_code}: {response.text}"


@pytest.mark.parametrize("fixture_name", ["uds_engine", "https_engine"])
def test_bootstrap_token_grants_access(fixture_name, request):
    """The CRITICAL-1 shape: the loopback-owner grant must work per transport."""
    engine = request.getfixturevalue(fixture_name)
    with httpx.Client(timeout=15, **engine.client_kwargs) as client:
        response = client.get(AUTH_ENDPOINT, headers=engine.auth_header)

    assert response.status_code == 200, f"got {response.status_code}: {response.text}"


@pytest.mark.transport
@pytest.mark.anyio
async def test_in_memory_asgi_round_trip():
    """In-process ASGI — the Python side of the "via memory" transport.

    spec: transport-http-uds (transport.inmemory-contract). This covers the ASGI
    in-memory REACHABILITY claim only; the real Swift/PythonKit in-process transport
    and putting in-memory into the full equivalence sweep are tracked gaps in the spec.

    Only REACHABILITY is asserted here. `tests/conftest.py` sets
    FICHERO_DISABLE_AUTH=1 at import time for the whole session, so an app
    running in THIS process cannot demonstrate auth enforcement — it would
    assert the bypass, not the behaviour. Enforcement is covered by the UDS and
    HTTPS legs above, which run in subprocesses with the bypass removed.

    The Swift/PythonKit in-process transport is a separate claim this cannot
    reach; it needs an Xcode run with FICHERO_TEST_* set (#4176).
    """
    from fichero_server.api.main import app

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://asgi.local") as client:
        health = await client.get(HEALTH)
        registry = await client.get(AUTH_ENDPOINT)

    assert health.status_code == 200, health.text
    assert health.json().get("status") in {"healthy", "ok"}, health.text
    # A real routed response, not a 404/500 that happens to be non-empty.
    assert registry.status_code == 200, registry.text
    assert isinstance(registry.json().get("items"), list), registry.text[:200]


@pytest.mark.transport
@pytest.mark.anyio
async def test_registry_is_identical_across_uds_https_and_in_memory(uds_engine, https_engine):
    """spec: transport-http-uds (transport.same-result, #4789). The same read returns the same
    action registry over UDS, HTTPS and the in-process ASGI app: in-memory is in the sweep, not
    only reachable. Names, not the whole body, so a per-process field cannot fail it."""
    from fichero_server.api.main import app

    def names(body: dict) -> list[str]:
        return sorted(str(item.get("name") or item.get("id")) for item in body["items"])

    seen: dict[str, list[str]] = {}
    for label, engine in (("uds", uds_engine), ("https", https_engine)):
        with httpx.Client(timeout=15, **engine.client_kwargs) as client:
            response = client.get(AUTH_ENDPOINT, headers=engine.auth_header)
        assert response.status_code == 200, f"{label}: {response.text[:200]}"
        seen[label] = names(response.json())

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://asgi.local") as client:
        response = await client.get(AUTH_ENDPOINT)
    assert response.status_code == 200, response.text[:200]
    seen["in_memory"] = names(response.json())

    assert seen["uds"], "the registry came back empty over UDS"
    assert seen["uds"] == seen["https"] == seen["in_memory"], {k: len(v) for k, v in seen.items()}


@pytest.fixture(scope="module")
def dual_engine():
    """The EMBEDDED engine with Sharing ON: `python -m fichero_server` with
    FICHERO_UDS_PATH (the app's private socket) AND FICHERO_TCP_TLS_ALSO=1 —
    the Sharing/CLI/MCP path (Daniel, 2026-08-27). One process, two live
    listeners."""
    from fichero_server.security.remote_access_tls import prepare_remote_access_tls

    token = secrets.token_urlsafe(24)
    base = Path(tempfile.mkdtemp(prefix="fichero-dual-"))
    sock = Path(tempfile.mkdtemp(dir="/tmp", prefix="fsk-")) / "e.sock"
    port = _free_port()
    material = prepare_remote_access_tls(
        f"https://127.0.0.1:{port}", storage_root=base, allow_loopback=True
    )
    env = _child_env(base, token)
    env.update(
        FICHERO_UDS_PATH=str(sock),
        FICHERO_TCP_TLS_ALSO="1",
        FICHERO_ENV="test",
        FICHERO_TCP_PORT=str(port),
        FICHERO_TLS_CERTFILE=str(material.certificate_path),
        FICHERO_TLS_KEYFILE=str(material.key_path),
    )
    proc = subprocess.Popen(
        [sys.executable, "-m", "fichero_server"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    engine = _Engine(
        proc,
        token,
        {"transport": httpx.HTTPTransport(uds=str(sock)), "base_url": "http://localhost"},
    )
    try:
        engine.wait_ready()
    except Exception:
        engine.stop()
        raise
    yield engine, port
    engine.stop()
    shutil.rmtree(base, ignore_errors=True)
    shutil.rmtree(sock.parent, ignore_errors=True)


def test_sharing_dual_bind_serves_uds_and_https(dual_engine):
    """Both transports answer from ONE engine process, and auth still holds on
    the network listener: health open, registry 401 bare / 200 with token."""
    engine, port = dual_engine

    with httpx.Client(timeout=10, **engine.client_kwargs) as client:
        assert client.get(HEALTH).status_code == 200

    https_kwargs = {"verify": False, "base_url": f"https://127.0.0.1:{port}"}
    with httpx.Client(timeout=10, **https_kwargs) as client:
        assert client.get(HEALTH).status_code == 200
        assert client.get(AUTH_ENDPOINT).status_code == 401
        ok = client.get(AUTH_ENDPOINT, headers=engine.auth_header)
        assert ok.status_code == 200, f"got {ok.status_code}: {ok.text[:200]}"


NOTE_TITLE = "Round-trip note"
NOTE_BODY = "Written once over each transport, read back the same."


def _write_and_read_back(request, library: Path) -> dict[str, object]:
    """Create a library, write one note (a document row) into it, read the note back.

    `request` is a `(method, path, **kwargs) -> httpx.Response` callable bound to one transport
    and its auth. Returns only the fields the write set, so a per-process id or timestamp cannot
    differ between transports.
    """
    library_header = {"X-Fichero-Library-Path": str(library)}
    created = request("POST", "/api/library", json={"path": str(library)})
    assert created.status_code in {200, 201}, created.text[:300]

    note = request(
        "POST", "/api/notes", json={"title": NOTE_TITLE, "body": NOTE_BODY}, headers=library_header
    )
    assert note.status_code in {200, 201}, note.text[:300]

    read = request("GET", f"/api/notes/{note.json()['id']}", headers=library_header)
    assert read.status_code == 200, read.text[:300]
    return {"title": read.json()["title"], "body": read.json()["body"]}


@contextmanager
def _auth_on_in_process_app(token: str, token_dir: Path):
    """The in-process app with auth ON. `tests/conftest.py` imports api.main with auth off for the
    whole session, so this reloads it with auth on and restores the suite default after. The token
    file goes to a temp dir, never the user's real one."""
    import importlib

    import fichero_server.api.main as api_main

    env = pytest.MonkeyPatch()
    env.setenv("FICHERO_DISABLE_AUTH", "0")
    env.setenv("FICHERO_BOOTSTRAP_TOKEN", token)
    env.setenv("FICHERO_TOKEN_DIR", str(token_dir))
    try:
        reloaded = importlib.reload(api_main)
        yield reloaded.app
    finally:
        env.undo()
        # env.undo() restores whatever the caller had, which may be auth on (a preset
        # FICHERO_DISABLE_AUTH=0). Reload under the suite default, not the caller's value.
        suite = pytest.MonkeyPatch()
        try:
            suite.setenv("FICHERO_DISABLE_AUTH", "1")
            suite.delenv("FICHERO_BOOTSTRAP_TOKEN", raising=False)
            suite.delenv("FICHERO_TOKEN_DIR", raising=False)
            importlib.reload(api_main)
        finally:
            suite.undo()


def test_a_write_reads_back_the_same_over_each_transport(uds_engine, https_engine):
    """spec: transport-http-uds (transport.same-result, #8883). One note is written and read back
    over UDS, over HTTPS and over the in-process app with auth on. The three read-backs
    must be equal. "Document" here is a note row, the engine's own Document-table write."""
    from starlette.testclient import TestClient

    # The library must sit under an allowed root (main._is_allowed_library_path: /tmp, not the
    # checkout's tmp_path), so each leg's library goes under a short /tmp dir, removed after.
    root = Path(tempfile.mkdtemp(dir="/tmp", prefix="fichero-rt-"))
    try:
        seen: dict[str, dict[str, object]] = {}

        for label, engine in (("uds", uds_engine), ("https", https_engine)):
            with httpx.Client(timeout=15, **engine.client_kwargs) as client:
                def request(method, path, _client=client, _engine=engine, **kwargs):
                    headers = {**_engine.auth_header, **kwargs.pop("headers", {})}
                    return _client.request(method, path, headers=headers, **kwargs)

                seen[label] = _write_and_read_back(request, root / label / "round-trip.fichero")

        token = secrets.token_urlsafe(24)
        with _auth_on_in_process_app(token, root / "token") as app:
            with TestClient(app, base_url="http://localhost") as client:
                # Auth must really be on for this leg: without it the leg proves nothing.
                assert client.get(AUTH_ENDPOINT).status_code == 401

                def request(method, path, _client=client, **kwargs):
                    headers = {"Authorization": f"Bearer {token}", **kwargs.pop("headers", {})}
                    return _client.request(method, path, headers=headers, **kwargs)

                seen["in_process"] = _write_and_read_back(
                    request, root / "in_process" / "round-trip.fichero"
                )
    finally:
        shutil.rmtree(root, ignore_errors=True)

    assert seen["uds"] == {"title": NOTE_TITLE, "body": NOTE_BODY}, seen
    assert seen["uds"] == seen["https"] == seen["in_process"], seen
