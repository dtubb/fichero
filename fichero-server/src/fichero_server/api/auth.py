"""
Local-host shared-secret authentication for the embedded backend.

The engine and the Fichero.app are co-tenants on the same Mac. The backend
binds to 127.0.0.1, which keeps it off the network — but does NOT prevent
other apps running as the same user from hitting the API. This module adds
a per-launch shared secret that the Swift app reads from a 0600-permissioned
file in Application Support, and the engine requires it as a Bearer token on
every request. (#742)

When ``FICHERO_MULTIUSER`` is ON, that shared secret remains a standing
bootstrap superuser: any process that can read the 0600 ``.api-key`` file can
list users, reset passwords, disable accounts, and mint owner accounts. That
is the embedded-local bootstrap trust model, scoped to the same Unix user.
The multi-user account/session layer is attribution and convenience, not a
security boundary against same-user local processes.

Defense in depth: the middleware also rejects requests where the client host
isn't 127.0.0.1.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
from fichero_server.core.timeutil import utc_now
import asyncio
import hashlib
import logging
import os
import re
import secrets
import stat
from pathlib import Path
import uuid

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from fichero_server.security import accounts
from fichero_server.api import client_presence
from fichero_server.api.library_header import optional_library_path, require_library_path
from fichero_server.actions import ActionContext
from fichero_server.db.app import AppDatabaseBusy, get_app_db
from fichero_server.security.multiuser import multiuser_enabled

logger = logging.getLogger(__name__)

_LAST_SEEN_THROTTLE_SECONDS = 60
_SESSION_SLIDING_EXTENSION_TTL = timedelta(days=30)

# Endpoints that don't require auth. Health is unauthenticated so the Swift
# app can poll readiness before it has a chance to read the token file.
# OpenAPI docs are static metadata with no library data.
_UNAUTHENTICATED_PATHS = frozenset(
    {
        "/api/health",
        "/api/auth/login",
        "/api/auth/challenge",
        "/api/auth/sign-in",
        "/api/auth/key-challenge",
        "/api/auth/sign-in-by-key",
        "/api/auth/first-run",
        "/api/auth/migrate-owner",
        "/api/auth/local-clients/request",
        "/api/auth/local-clients/register",
        "/api/auth/invites/redeem",
        "/api/pair",
        "/api/pair/sign-in",
        "/api/pair/enroll",
        "/openapi.json",
        "/docs",
        "/redoc",
    }
)
_UNAUTHENTICATED_PREFIXES = ("/docs/", "/redoc/")
_LOOPBACK_HOSTS = {"127.0.0.1", "::1"}
_TESTCLIENT_HOSTS = {"localhost", "testserver", "testclient"}
_FORWARDED_HEADERS = ("forwarded", "x-forwarded-for", "x-forwarded-host", "x-real-ip")
_TAILSCALE_PROXY_HEADERS = (
    "tailscale-user-login",
    "tailscale-user-name",
    "tailscale-app-capabilities",
)


def _token_file_path() -> Path:
    """Resolve the per-user token file location.

    macOS convention: ~/Library/Application Support/Fichero/.api-key.

    FICHERO_TOKEN_DIR relocates it — for TEST engines only. Hosted Swift
    suites spawn real engines whose boot rewrote the USER's token files,
    silently 401ing every live engine until restart (2026-08-24, a full
    afternoon of phantom "stale_bootstrap_token"s). An isolated dir keeps a
    test engine's credentials out of the user's. Not a security boundary:
    whoever sets this env owns the process anyway.
    """
    override = os.environ.get("FICHERO_TOKEN_DIR", "").strip()
    if override:
        return Path(override) / ".api-key"
    base = Path.home() / "Library" / "Application Support" / "Fichero"
    return base / ".api-key"


def _sandbox_token_file_path(app_id: str) -> Path:
    """Sandbox container token path for the local macOS app bundle."""
    override = os.environ.get("FICHERO_TOKEN_DIR", "").strip()
    if override:
        # Same isolation as _token_file_path: a test engine must never write
        # the real container copy either.
        return Path(override) / f"sandbox-{app_id}.api-key"
    return (
        Path.home()
        / "Library"
        / "Containers"
        / app_id
        / "Data"
        / "Library"
        / "Application Support"
        / "Fichero"
        / ".api-key"
    )


def _sandbox_bootstrap_bundle_ids() -> list[str]:
    """Bundle ids whose sandbox token copies may be present locally."""
    seen: list[str] = []
    for value in (
        os.environ.get("FICHERO_APP_BUNDLE_ID"),
        os.environ.get("FICHERO_DEBUG_APP_BUNDLE_ID"),
        "app.fichero.fichero",
    ):
        bundle_id = (value or "").strip()
        if bundle_id and bundle_id not in seen:
            seen.append(bundle_id)
    return seen


def _sandbox_containers_root() -> Path:
    return Path.home() / "Library" / "Containers"


def _uuid_sandbox_token_paths() -> list[Path]:
    # FICHERO_TOKEN_DIR isolates a test or scratch engine from every real token copy: the user's `.api-key`, the bundle-id
    # container's (`_sandbox_token_file_path`) and these UUID containers' (a scratch run's token was otherwise mirrored into each).
    if os.environ.get("FICHERO_TOKEN_DIR", "").strip():
        return []
    root = _sandbox_containers_root()
    try:
        container_dirs = list(root.iterdir())
    except OSError:
        return []

    token_paths: list[Path] = []
    for container_dir in container_dirs:
        try:
            if not container_dir.is_dir():
                continue
        except OSError:
            continue
        try:
            uuid.UUID(container_dir.name)
        except ValueError:
            continue
        support_dir = (
            container_dir
            / "Data"
            / "Library"
            / "Application Support"
            / "Fichero"
        )
        try:
            if not support_dir.is_dir():
                continue
        except OSError:
            continue
        token_paths.append(support_dir / ".api-key")
    return token_paths


def _is_account_or_device_token(token: str) -> bool:
    """Return true when a token already belongs to a session/device row.

    The bootstrap loopback secret must stay distinct from remote-client
    credentials. If an older client overwrote ``.api-key`` with a paired-device
    token, reusing that file would silently downgrade owner bootstrap auth into
    a non-owner device session. Detect and rotate on the next backend restart.
    """
    if not token:
        return False
    token_hash = accounts.hash_token(token)
    app_db = get_app_db()
    return (
        app_db.get_session_by_token_hash(token_hash) is not None
        or app_db.get_device_by_token_hash(token_hash) is not None
    )


def _request_header_value(request: Request, header_names: tuple[str, ...]) -> str | None:
    headers = getattr(request, "headers", None)
    if headers is None:
        return None
    if isinstance(headers, dict):
        headers = {str(key).lower(): value for key, value in headers.items()}
    for name in header_names:
        value = headers.get(name)
        if value:
            trimmed = value.strip()
            if trimmed:
                return trimmed
    return None


def _has_proxy_origin_headers(request: Request) -> bool:
    return (
        _request_header_value(request, _FORWARDED_HEADERS) is not None
        or _request_header_value(request, _TAILSCALE_PROXY_HEADERS) is not None
    )


def _rate_limit_scope_from_request(request: Request) -> str:
    state = getattr(request, "state", None)
    device = getattr(state, "device", None) if state is not None else None
    device_id = getattr(device, "id", None)
    if device_id:
        return f"device:{device_id}"

    session = getattr(state, "session", None) if state is not None else None
    session_id = getattr(session, "id", None)
    if session_id:
        return f"session:{session_id}"

    user = getattr(state, "user", None) if state is not None else None
    user_id = getattr(user, "id", None)
    if user_id and not getattr(state, "bootstrap_auth", False):
        return f"user:{user_id}"

    # Tailscale's identity header is trusted only when it arrives on loopback, where `tailscale
    # serve` (which sets it, #5320) is the one that connects. From the LAN listener it is just a
    # header the caller wrote, and a fresh value per attempt was a fresh bucket (#5350).
    client_host = request.client.host if request.client else None
    if client_host in _LOOPBACK_HOSTS:
        proxy_identity = _request_header_value(request, _TAILSCALE_PROXY_HEADERS)
        if proxy_identity is not None:
            return f"proxy:{proxy_identity.lower()}"

    return client_host or "unknown"


def _write_token_file(path: Path, token: str) -> None:
    """Write ``token`` to ``path`` with 0600 perms, overwriting any existing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, token.encode("utf-8"))
    finally:
        os.close(fd)
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def _token_file_needs_sync(path: Path, token: str) -> bool:
    try:
        current_token = path.read_text()
    except OSError:
        return True
    try:
        current_mode = stat.S_IMODE(path.stat().st_mode)
    except OSError:
        return True
    return current_token != token or current_mode != 0o600


def sync_app_bootstrap_token(
    token: str,
    *,
    app_id: str = "app.fichero.fichero",
) -> Path:
    """Mirror the bootstrap token into the sandboxed local app container."""
    path = _sandbox_token_file_path(app_id)
    target_paths = [path, *_uuid_sandbox_token_paths()]
    seen_paths: set[Path] = set()
    for target_path in target_paths:
        if target_path in seen_paths:
            continue
        seen_paths.add(target_path)
        if not _token_file_needs_sync(target_path, token):
            continue
        try:
            _write_token_file(target_path, token)
        except OSError:
            logger.warning("Failed to sync bootstrap token to sandbox container %s", target_path)
    return path


def sync_debug_bootstrap_token(
    token: str,
    *,
    app_id: str = "app.fichero.fichero",
) -> Path:
    """Backward-compatible alias for the sandbox token sync helper."""
    return sync_app_bootstrap_token(token, app_id=app_id)


def prepare_app_bootstrap_token_for_launch(
    *,
    app_id: str = "app.fichero.fichero",
) -> str | None:
    """Prepare the sandbox token copy without clobbering a running engine token.

    The app may spawn a second backend process with a fresh
    ``FICHERO_BOOTSTRAP_TOKEN`` while an older loopback engine is still serving.
    If the launcher rewrites ``.api-key`` before the new process binds, the app
    starts sending the fresh token to the still-running engine and hits a 401
    loop. Preserve the existing bootstrap token in that pre-bind window; the
    real server startup will adopt the app-supplied token once it actually
    serves.
    """
    env_token = os.environ.get("FICHERO_BOOTSTRAP_TOKEN", "").strip()
    if env_token:
        try:
            existing = _token_file_path().read_text().strip()
        except OSError:
            existing = ""
        if existing and not _is_account_or_device_token(existing):
            sync_app_bootstrap_token(existing, app_id=app_id)
            return existing
        return None

    token = initialize_token()
    sync_app_bootstrap_token(token, app_id=app_id)
    return token


def _is_stale_sandbox_bootstrap_token(raw_token: str, expected_bootstrap_token: str) -> bool:
    """Detect the local app's stale sandbox token without widening 401 semantics."""
    if not raw_token or raw_token == expected_bootstrap_token:
        return False
    if _is_account_or_device_token(raw_token):
        return False
    for app_id in _sandbox_bootstrap_bundle_ids():
        path = _sandbox_token_file_path(app_id)
        try:
            sandbox_token = path.read_text().strip()
        except OSError:
            continue
        if sandbox_token and secrets.compare_digest(raw_token, sandbox_token):
            return True
    return False


def initialize_token(*, force_rotate: bool = False) -> str:
    """Return the auth token, generating + persisting a fresh one only if needed.

    Default behaviour reuses the existing token at the file path if present —
    this keeps concurrent app instantiations (live uvicorn + pytest's
    TestClient + a second uvicorn for development) on the same token so
    they don't kick each other into 401s (#1110). The file is written with
    mode 0600 so non-owner processes can't read it.

    **App-supplied token (#2862):** if ``FICHERO_BOOTSTRAP_TOKEN`` is set, the
    host app minted the bootstrap token and passed it to this spawn. Persist it
    (0600) and return it. This is authoritative for the spawn — it removes the
    old race where the engine minted the token and the app had to poll for the
    ``.api-key`` file, and it lets the app issue an *authenticated* readiness
    probe the instant we bind (no chicken-and-egg 401 window). The app never
    passes a device/session credential here, so no downgrade check is needed.

    Pass ``force_rotate=True`` (or set ``FICHERO_FORCE_ROTATE_AUTH=1``) to
    generate a new token regardless of whether one already exists — useful
    for "stale token from a crashed run shouldn't be replayable" hardening
    when the user explicitly opts in.
    """
    path = _token_file_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    env_token = os.environ.get("FICHERO_BOOTSTRAP_TOKEN", "").strip()
    if env_token:
        if _is_account_or_device_token(env_token):
            logger.warning(
                "Ignoring FICHERO_BOOTSTRAP_TOKEN because it matches a session/device credential"
            )
        else:
            _write_token_file(path, env_token)
            logger.info("Auth token adopted from FICHERO_BOOTSTRAP_TOKEN at %s (mode 0600)", path)
            return env_token

    rotate = force_rotate or os.environ.get(
        "FICHERO_FORCE_ROTATE_AUTH", ""
    ).lower() in {"1", "true", "yes"}

    if not rotate and path.exists():
        try:
            existing = path.read_text().strip()
        except OSError:
            existing = ""
        if existing:
            if _is_account_or_device_token(existing):
                logger.warning(
                    "Rotating bootstrap auth token because %s currently holds a session/device credential",
                    path,
                )
            else:
                logger.debug("Reusing existing auth token from %s", path)
                return existing

    token = secrets.token_urlsafe(32)
    # Atomic-ish write: open with restrictive mode, write, then chmod again
    # to handle umask quirks. Existing file is overwritten.
    _write_token_file(path, token)

    logger.info(
        "Auth token %s at %s (mode 0600)", "rotated" if rotate else "initialized", path
    )
    return token


def _use_multiuser_auth() -> bool:
    """Feature flag for multi-user session auth."""
    return multiuser_enabled()


def _should_touch_last_seen(last_seen_at: datetime, now: datetime) -> bool:
    return (now - last_seen_at).total_seconds() >= _LAST_SEEN_THROTTLE_SECONDS


def _session_refresh_window() -> timedelta | None:
    raw = os.getenv("FICHERO_SESSION_SLIDING_REFRESH_WINDOW_SECONDS", "").strip()
    if not raw:
        return None
    try:
        seconds = int(raw)
    except ValueError:
        logger.warning(
            "Ignoring invalid FICHERO_SESSION_SLIDING_REFRESH_WINDOW_SECONDS=%r", raw
        )
        return None
    if seconds <= 0:
        return None
    return timedelta(seconds=seconds)


def _session_expiry_should_refresh(expires_at: datetime, now: datetime) -> bool:
    refresh_window = _session_refresh_window()
    if refresh_window is None:
        return False
    return expires_at - now <= refresh_window


_USER_PATH = re.compile(r"/api/users/[^/]+")  # users_router: prefix /users under /api (main.py), not /api/auth


def _owner_session_route_while_off(method: str, path: str) -> bool:
    """The routes an owner's key session may call while Multi-user is off: choose the owner's password, set the switch."""
    return (method == "PUT" and path == "/api/pair/multiuser") or (method == "PATCH" and _USER_PATH.fullmatch(path) is not None)


def _authenticate_session_token(token: str):
    """Resolve a bearer session token to a live user/session pair."""
    token_hash = accounts.hash_token(token)
    app_db = get_app_db()
    session = app_db.get_session_by_token_hash(token_hash)
    if session is None:
        return None, None
    if session.revoked or session.expires_at <= utc_now():
        return None, session
    user = app_db.get_user(session.user_id)
    if user is None or not user.active:
        return None, session
    now = utc_now()
    if _should_touch_last_seen(session.last_seen_at, now):
        expires_at = None
        if _session_expiry_should_refresh(session.expires_at, now):
            expires_at = now + _SESSION_SLIDING_EXTENSION_TTL
        app_db.touch_session(token_hash, when=now, expires_at=expires_at)
        session.last_seen_at = now
        if expires_at is not None:
            session.expires_at = expires_at
    return user, session


AUTH_DB_WAIT_SECONDS = 5.0


def _busy_response(request: Request, is_loopback: bool) -> JSONResponse:
    """The app database is held by background work: say so in words, quickly, instead of hanging the request."""
    return _refused(
        request, 503,
        {"detail": "Fichero is busy with background work and could not check your sign-in in time. "
                   "Try again in a moment.", "code": "app_db_busy"},
        "app_db_busy", is_loopback,
    )


def _authenticate_device_token(token: str):
    """Resolve a bearer device token to a live user/device pair."""
    token_hash = accounts.hash_token(token)
    app_db = get_app_db()
    device = app_db.get_device_by_token_hash(token_hash, wait=AUTH_DB_WAIT_SECONDS)
    if device is None:
        return None, None, "missing or invalid Authorization header"
    now = utc_now()
    if device.revoked:
        return None, device, "missing or invalid Authorization header"
    if device.expires_at <= now:
        return None, device, "device token expired"
    # Sharing on, Multi-user on or off: a paired device acts as the user it is BOUND to, never as the
    # owner by fallback (S1). The owner's own device is bound to the owner, so it stays owner by that
    # binding; a device with no binding is refused.
    if not device.user_id:
        return None, device, "this device is not tied to a person: pair it again"
    user = app_db.get_user(device.user_id, wait=AUTH_DB_WAIT_SECONDS)
    if user is None or not user.active:
        return None, device, "missing or invalid Authorization header"
    if not _use_multiuser_auth() and not user.is_owner:
        # Roles are only evaluated with Multi-user on, so a person's device acting "as that person"
        # with it off would carry no limits at all: refuse it until Multi-user is on again (#5344).
        return None, device, "this device was paired by someone other than the owner: turn Multi-user on to use it"
    if _should_touch_last_seen(device.last_seen, now):
        app_db.touch_device(token_hash, when=now)
    return user, device, None


def require_socket(request: Request, detail: str) -> None:
    """403 with `detail` unless the request came over the engine's Unix socket (the server-stamped transport, never a client's word)."""
    if request.scope.get("fichero.transport") != "uds":
        raise HTTPException(status_code=403, detail=detail)


def _is_loopback_request(request: Request) -> bool:
    """Return true only for direct loopback clients.

    Forwarding headers make a request proxy-originated for bootstrap-secret
    purposes; do not trust their values. TestClient uses synthetic host names,
    accepted only under pytest so auth middleware tests can exercise the path.
    """
    # A request delivered over the Unix-domain socket, or in-process via the
    # in-memory ASGI transport, counts as LOOPBACK. That is all this decides —
    # it is not authentication, and callers must not read it as owner-trust:
    # the bootstrap token is checked separately and is never waived (#4432).
    # Only those server-side transports stamp this positive marker (see
    # ``fichero_server.api.uds_transport`` and the in-memory client's scope builder);
    # the shared TCP+TLS app never sets it, so this can never grant a network
    # client — not even one where ``request.client is None`` (which we must NOT
    # key off, for safety).
    if request.scope.get("fichero.transport") in ("uds", "inmemory"):
        return True
    client_host = request.client.host if request.client else None
    if client_host in _LOOPBACK_HOSTS:
        return not _has_proxy_origin_headers(request)
    if client_host in _TESTCLIENT_HOSTS and os.environ.get("PYTEST_CURRENT_TEST"):
        return not _has_proxy_origin_headers(request)
    return False


def actor_from_request(request: Request) -> str:
    """Return the trusted audit actor for this request.

    The actor is derived only from middleware-populated ``request.state`` so a
    caller cannot forge another user through headers or request bodies.
    """
    user = getattr(request.state, "user", None)
    if user is None and getattr(request.state, "bootstrap_auth", False) is True:
        # Loopback + the bootstrap token is the owner (ruled), Multi-user on or off; the multi-user
        # path leaves ``user`` empty for authz, so attribution resolves the owner here (#5319).
        user = _resolve_single_user_owner()
    username = getattr(user, "username", None)
    if username:
        return str(username)
    user_id = getattr(user, "id", None)
    if user_id:
        return str(user_id)
    # A request with no user is refused; "system" is the actor of a background job only.
    raise HTTPException(status_code=401, detail="request has no authenticated user")


def request_actor(request: Request) -> str:
    """FastAPI dependency wrapper for ``actor_from_request``."""
    return actor_from_request(request)


def auth_kind_from_request(request: Request) -> str | None:
    """Return which authenticated credential path resolved this request."""
    state = getattr(request, "state", None)
    if state is None:
        return None
    if getattr(state, "bootstrap_auth", False):
        return "bootstrap"
    if getattr(state, "session", None) is not None:
        return "session"
    if getattr(state, "device", None) is not None:
        return "device"
    return None


def library_access_denial_payload(
    request: Request,
    library_path: str,
    *,
    required: str,
    detail: str,
) -> dict[str, str | None]:
    """Structured library denial payload for UI-readable 403s."""
    from fichero_server.security import authz

    user = getattr(getattr(request, "state", None), "user", None)
    username = getattr(user, "username", None) if user is not None else None
    normalized = authz.normalize_library_path(library_path) or library_path
    return {
        "detail": detail,
        "code": "agent_cannot_confirm" if required == authz.REQUIRED_PERSON else "library_access_denied",
        "library_path": normalized,
        "auth_kind": auth_kind_from_request(request),
        "username": str(username) if username else None,
        "required": required,
    }


def action_context(
    request: Request,
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    x_fichero_client: str | None = Header(default=None, alias="X-Fichero-Client"),
) -> ActionContext:
    """Build the canonical action context for user-initiated API requests.

    ``client`` (X-Fichero-Client) is attribution metadata ONLY — it records
    which surface (fichero-mcp, fichero-cli, …) used the credential so audit
    rows can distinguish an agent surface acting on the owner token from the
    owner in the app (#4469). The actor itself still comes exclusively from
    middleware-populated auth state; a header can never claim another user.
    """
    # Direct (non-FastAPI) callers pass no header and the `Header(None)`
    # default object arrives instead of a string — treat anything but a
    # non-empty str as absent.
    client = (
        x_fichero_client.strip()
        if isinstance(x_fichero_client, str) and x_fichero_client.strip()
        else None
    )
    return ActionContext(
        actor=actor_from_request(request),
        client=client,
        origin_window=x_fichero_origin_window,
        library_path=x_fichero_library_path,
        is_bootstrap=bool(getattr(request.state, "bootstrap_auth", False)),
        device=_device_attribution(request),
        may_read=_action_reader(request, x_fichero_library_path),
    )


def _action_reader(request: Request, library_path: str):
    """The caller's per-document read test for an action (None when every page is readable to them): the one reader
    chat also uses, so `/api/actions/invoke` and the chat tools filter alike (#6320)."""
    from fichero_server.api.main import document_reader

    return document_reader(request, library_path)


def app_action_context(
    request: Request,
    x_fichero_origin_window: str | None = Header(default=None, alias="X-Fichero-Origin-Window"),
    x_fichero_client: str | None = Header(default=None, alias="X-Fichero-Client"),
) -> ActionContext:
    """`action_context` for an APP-WIDE action (`owner_scope="app"`): the same actor, client, device and bootstrap
    reading, but the library header is optional. The Settings window's client sends none (its PairingService has no
    library), and an app-wide switch must not answer 400 "open a library first" for it
    (`sharing.multiuser-switch-needs-no-library`)."""
    client = (
        x_fichero_client.strip()
        if isinstance(x_fichero_client, str) and x_fichero_client.strip()
        else None
    )
    return ActionContext(
        actor=actor_from_request(request),
        client=client,
        origin_window=x_fichero_origin_window,
        library_path=optional_library_path(request),
        is_bootstrap=bool(getattr(request.state, "bootstrap_auth", False)),
        device=_device_attribution(request),
    )


def user_within_agent_limit(request: Request, library_path: str, *, write: bool):
    """The request's user, after holding an agent session to the owner's limit for it in this library: `none` answers 404,
    `read` refuses a write (`multiuser.agent-limited-per-library`, #9433)."""
    from fichero_server.api.main import LibraryAccessDeniedError
    from fichero_server.security import authz

    user = getattr(getattr(request, "state", None), "user", None)
    if not authz.multiuser_enabled():
        return user
    try:
        authz.assert_agent_limit(user, library_path, (_device_attribution(request) or {}).get("agent"), write=write)
    except authz.AuthorizationError as exc:
        if exc.required == "hidden":
            raise HTTPException(status_code=404, detail="Not found") from exc
        raise LibraryAccessDeniedError(
            library_access_denial_payload(request, library_path, required="write", detail=str(exc))) from exc
    return user


def _device_attribution(request: Request) -> dict | None:
    """The paired device or signed-in client behind this request, as the audit names it (#5319, #2403).

    A device token names {id, name}. A session signed in through a client names {id, name, kind}, so the row
    carries the person (actor) AND the client."""
    device = getattr(request.state, "device", None)
    device_id = getattr(device, "id", None)
    if device_id:
        return {"id": str(device_id), "name": getattr(device, "name", None)}
    session = getattr(request.state, "session", None)
    if session is None:
        return None
    client = get_app_db().session_client(session.token_hash)
    if client is None:
        return None
    return {"id": client.id, "name": client.name, "kind": client.kind, **({"agent": client.agent} if client.agent else {})}


CANONICAL_OWNER_USERNAME = "owner"


def ensure_owner_account(app_db=None):
    """Return the canonical owner, creating it only when none exists."""
    if app_db is None:
        from fichero_server.db.app import get_app_db

        app_db = get_app_db()

    canonical = app_db.get_user_by_username(CANONICAL_OWNER_USERNAME)
    if canonical is not None and canonical.is_owner:
        if not canonical.active:
            return app_db.set_active(canonical.id, True) or canonical
        return canonical

    active_owners = [
        user for user in app_db.list_users() if user.is_owner and user.active
    ]
    if active_owners:
        # Preserve an existing real owner; the paired-device migration handles
        # the only known duplicate identity when the canonical row also exists.
        return active_owners[0]

    bootstrap_token = initialize_token()
    return app_db.create_user(
        username=CANONICAL_OWNER_USERNAME,
        display_name="Owner",
        password_hash=accounts.hash_password(bootstrap_token),
        is_owner=True,
        active=True,
    )


def _resolve_single_user_owner():
    """Return the single-user owner account, creating it if needed.

    When multi-user is OFF, the loopback bootstrap token IS the owner
    credential. Resolve (or create) the owner account so request.state.user
    is populated — no login wall for the single-user local owner (#3331).
    """
    try:
        return ensure_owner_account()
    except Exception:
        # Degrade to bootstrap-only (user=None) — the same trust as before
        # #3331 — but never silently: a failure here means audit attribution
        # is missing, which we want to see in the logs (#3331 follow-up).
        logger.warning("single-user owner resolution failed", exc_info=True)
        return None


def _presented_key_is_the_files_not_ours(provided: str, expected_header: str) -> bool:
    """True when the presented bearer is the current key file's contents and not this engine's cached key."""
    try:
        on_disk = _token_file_path().read_text().strip()
    except OSError:
        return False
    return bool(on_disk) and secrets.compare_digest(provided, f"Bearer {on_disk}") and provided != expected_header


def _refused(
    request: Request, status: int, body: dict, branch: str, is_loopback: bool,
    *, detail: str | None = None,
) -> JSONResponse:
    """Refuse a request, and say WHICH check refused it, in one log line (2026-09-28).

    A live 401 on some requests over a socket where others got 200 took twenty minutes to trace
    to a rewritten bootstrap token; this line would have said "bootstrap_mismatch" at once. The
    response is exactly what each branch always returned; only the log is new. No token material
    beyond the first 6 hex characters of its SHA-256, enough to tell two tokens apart.
    """
    header = request.headers.get("authorization") or ""
    shape = "missing" if not header else ("bearer" if header.startswith("Bearer ") else "other-scheme")
    raw = header.removeprefix("Bearer ").strip() if shape == "bearer" else ""
    token = hashlib.sha256(raw.encode()).hexdigest()[:6] if raw else "-"
    client = request.headers.get("X-Fichero-Client")
    logger.warning(
        "auth refused %d branch=%s path=%s transport=%s loopback=%s header=%s token_sha256=%s "
        "client=%r%s",
        status, branch, request.scope.get("path") or request.url.path,
        request.scope.get("fichero.transport") or "tcp", is_loopback, shape, token,
        (client or "")[:64] or None, f" detail={detail!r}" if detail else "",
    )
    return JSONResponse(body, status_code=status)


def attach_auth_disabled_owner(app: FastAPI) -> None:
    """With auth disabled no middleware sets a user; every request is a bootstrap request.

    ``actor_from_request`` resolves a bootstrap request to the single-user owner.

    Without this, ``actor_from_request`` would refuse every request-bound action on an
    engine started with FICHERO_DISABLE_AUTH.
    """

    @app.middleware("http")
    async def _owner_when_auth_disabled(request: Request, call_next):
        request.state.bootstrap_auth = True
        return await call_next(request)


def attach_auth_middleware(
    app: FastAPI,
    token: str | None = None,
    *,
    token_provider: Callable[[], str] | None = None,
) -> None:
    """Add a middleware that requires `Authorization: Bearer <token>` on
    every request not in `_UNAUTHENTICATED_PATHS`, and that the request
    came from 127.0.0.1.

    Pass a literal ``token`` (tests, embedded launch) to pin the expected
    secret eagerly. Pass ``token_provider`` instead to resolve the secret
    lazily on the FIRST authenticated request — this keeps merely importing
    the app (e.g. the CLI pulling route response models out of
    ``fichero_server.api``) from running ``initialize_token()`` and grabbing the
    ``app.duckdb`` lock at import time (#2388).
    """
    if token is None and token_provider is None:
        raise ValueError("attach_auth_middleware needs token or token_provider")

    # ponytail: single-slot cache; initialize_token() is idempotent so a
    # concurrent first-request race just resolves the same file twice.
    resolved: dict[str, str] = {}
    if token is not None:
        resolved["header"] = f"Bearer {token}"

    def _expected_header() -> str:
        header = resolved.get("header")
        if header is None:
            header = f"Bearer {token_provider()}"  # type: ignore[misc]
            resolved["header"] = header
        return header

    @app.middleware("http")
    async def _enforce_auth(request: Request, call_next):
        # Allow unauthenticated paths through.
        #
        # Use the routed ASGI ``scope["path"]`` (what FastAPI itself matches on)
        # rather than ``request.url.path``. The latter is derived from the Host
        # header, and Starlette falls back to ``scope["server"]`` when the Host
        # is not a valid hostname. Over the Unix-domain socket, uvicorn sets
        # ``scope["server"] = (<socket path>, None)``, and the AsyncHTTPClient
        # ``http+unix`` transport sends the percent-encoded socket path as the
        # Host header (not a valid hostname) -- so ``request.url.path`` becomes
        # ``<socket path>:None/api/health`` and no longer matches the allowlist,
        # 401ing genuinely public endpoints like ``/api/health``. ``scope["path"]``
        # is always the clean routed path, making this check Host-independent.
        routed_path = request.scope.get("path") or request.url.path
        # Presence, not authz: note which surface is talking (Sharing UI).
        client_presence.record(
            request.headers.get("X-Fichero-Client"),
            transport=request.scope.get("fichero.transport"),
        )
        if routed_path in _UNAUTHENTICATED_PATHS or any(
            routed_path.startswith(prefix) for prefix in _UNAUTHENTICATED_PREFIXES
        ):
            return await call_next(request)

        expected_header = _expected_header()
        is_loopback = _is_loopback_request(request)
        if not _use_multiuser_auth():
            provided = request.headers.get("authorization", "")
            if provided.startswith("Bearer "):
                raw_token = provided.removeprefix("Bearer ").strip()
                if raw_token:
                    try:
                        user, device, detail = await asyncio.get_running_loop().run_in_executor(None, _authenticate_device_token, raw_token)
                    except AppDatabaseBusy:
                        return _busy_response(request, is_loopback)
                    if device is not None and detail is None:
                        request.state.user = user
                        request.state.device = device
                        request.state.bootstrap_auth = False
                        return await call_next(request)
                    if is_loopback and _is_stale_sandbox_bootstrap_token(
                        raw_token, expected_header.removeprefix("Bearer ").strip()
                    ):
                        return _refused(
                            request, 401,
                            {
                                "detail": "local bootstrap token is stale",
                                "code": "stale_bootstrap_token",
                            },
                            "stale_bootstrap_token", is_loopback,
                        )
                    if detail == "device token expired" or device is not None:
                        return _refused(
                            request, 401,
                            {"detail": detail or "missing or invalid Authorization header"},
                            "device_token_expired" if detail == "device token expired" else "device_token_rejected",
                            is_loopback, detail=detail,
                        )
            if not is_loopback:
                client_host = request.client.host if request.client else None
                return _refused(request, 403, {"detail": "loopback only"}, "non_loopback",
                                is_loopback, detail=f"from {client_host}")
            if _owner_session_route_while_off(request.method, routed_path) and provided.startswith("Bearer "):
                # The owner signed in with their key (the app's own way in): the two steps that must work while Multi-user is off
                # (`multiuser.owner-session-sets-the-switch`, #5908). Another person's session falls through and is refused.
                session_user, session = _authenticate_session_token(provided.removeprefix("Bearer ").strip())
                if session_user is not None and session is not None and session_user.is_owner:
                    request.state.user = session_user
                    request.state.session = session
                    request.state.bootstrap_auth = False
                    return await call_next(request)
            if not secrets.compare_digest(provided, expected_header):
                if provided and _presented_key_is_the_files_not_ours(provided, expected_header):
                    # #6030: another engine rewrote the shared key file after this one cached its own;
                    # the app (reading the file fresh) holds the file's key. Say so with the code the
                    # app already maps to "restart the engine", not a bare mismatch it can only retry.
                    return _refused(
                        request, 401,
                        {
                            "detail": "this engine's key was replaced by another engine's; restart it",
                            "code": "stale_bootstrap_token",
                        },
                        "bootstrap_key_file_replaced", is_loopback,
                    )
                return _refused(
                    request, 401,
                    {"detail": "missing or invalid Authorization header"},
                    "missing_header" if not provided else "bootstrap_mismatch", is_loopback,
                )
            request.state.bootstrap_auth = True
            request.state.user = _resolve_single_user_owner()
            return await call_next(request)

        provided = request.headers.get("authorization", "")
        if secrets.compare_digest(provided, expected_header):
            if not is_loopback:
                return _refused(request, 401, {"detail": "bootstrap auth is loopback only"},
                                "bootstrap_not_loopback", is_loopback)
            # Bootstrap superuser path: the shared secret remains owner-capable
            # only for direct same-Mac loopback clients.
            request.state.bootstrap_auth = True
            request.state.user = None
            return await call_next(request)

        if not provided.startswith("Bearer "):
            return _refused(
                request, 401, {"detail": "missing or invalid Authorization header"},
                "missing_header" if not provided else "not_bearer", is_loopback,
            )

        raw_token = provided.removeprefix("Bearer ").strip()
        if not raw_token:
            return _refused(
                request, 401, {"detail": "missing or invalid Authorization header"},
                "empty_bearer", is_loopback,
            )

        user, session = _authenticate_session_token(raw_token)
        if user is not None and session is not None:
            request.state.user = user
            request.state.session = session
            request.state.bootstrap_auth = False
            return await call_next(request)
        if session is not None and not session.revoked and session.expires_at <= utc_now():
            return _refused(
                request, 401,
                {
                    "detail": "missing or invalid Authorization header",
                    "code": "session_expired",
                },
                "session_expired", is_loopback,
            )

        try:
            user, device, detail = await asyncio.get_running_loop().run_in_executor(None, _authenticate_device_token, raw_token)
        except AppDatabaseBusy:
            return _busy_response(request, is_loopback)
        if user is None or device is None:
            if is_loopback and _is_stale_sandbox_bootstrap_token(
                raw_token, expected_header.removeprefix("Bearer ").strip()
            ):
                return _refused(
                    request, 401,
                    {
                        "detail": "local bootstrap token is stale",
                        "code": "stale_bootstrap_token",
                    },
                    "stale_bootstrap_token", is_loopback,
                )
            return _refused(
                request, 401,
                {"detail": detail or "missing or invalid Authorization header"},
                "device_token_expired" if detail == "device token expired" else "token_unknown",
                is_loopback, detail=detail,
            )

        request.state.user = user
        request.state.device = device
        request.state.bootstrap_auth = False

        return await call_next(request)
