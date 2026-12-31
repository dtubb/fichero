"""Per-device pairing routes for multi-user auth."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re
from datetime import datetime, timedelta, timezone
from fichero_server.core.timeutil import ensure_utc, utc_now
import logging
import os
from pathlib import Path
import secrets
import threading
import sys

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field
from typing import Literal

from fichero_server.security.multiuser import MultiuserOff
from fichero_server.security import accounts
from fichero_server.actions import ActionContext, ChangeSpec, action, registry
from fichero_server.actions.registry import ActionRefused
from fichero_server.api.auth import app_action_context, _has_proxy_origin_headers, _rate_limit_scope_from_request, _use_multiuser_auth, actor_from_request, ensure_owner_account
from fichero_server.api.routes.auth.accounts import _audit, _current_session_user, _engine_id
from fichero_server.db import Database
from fichero_server.db.app import AppDatabase, get_app_db
from fichero_server.models import AccountUser, ActionAudit, Device
from fichero_server.security.remote_access_tls import validate_spki_pin, validate_tailnet_url

logger = logging.getLogger(__name__)

PAIRING_CODE_TTL = timedelta(minutes=10)
# An invitation to a named person (multiuser.person-bound-invite, owner's rulings 2026-10-20): a viewer by default; an
# unused one lasts 7 days by default and the owner may set it per invitation, up to never expiring.
INVITE_DEFAULT_ROLE = "viewer"
INVITE_DEFAULT_DAYS = 7
INVITE_MAX_DAYS = 3650
NEVER_EXPIRES = datetime(9999, 12, 31, tzinfo=timezone.utc)
MIN_NEW_PASSWORD = 8
_USERNAME = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
PAIRING_RATE_LIMIT = 5
PAIRING_RATE_WINDOW = timedelta(minutes=1)
_PAIRING_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


class _PairingValidationRoute(APIRoute):
    """Route-local validation scrub for pairing secrets.

    Keep FastAPI's default 422 shape everywhere else; only /api/pair* gets a
    scrubbed response so malformed pairing submissions never reflect the code.
    """

    def get_route_handler(self):
        original = super().get_route_handler()

        async def custom_route_handler(request: Request):
            try:
                return await original(request)
            except RequestValidationError:
                return JSONResponse(
                    status_code=422,
                    content={"detail": "invalid pairing request"},
                )

        return custom_route_handler


router = APIRouter(
    prefix="/pair",
    tags=["pairing"],
    route_class=_PairingValidationRoute,
)


@dataclass
class _PairingCode:
    code: str
    user_id: str
    expires_at: datetime
    used: bool = False
    paired_by_device_id: str | None = None  # the paired device that minted it (#5351)
    ambient: bool = False  # minted by the host app (no signed-in person): the device must say who it is
    person: str | None = None  # the username this code was minted FOR (multiuser.person-bound-invite)
    minted_by: str = ""  # who minted it: a username, or "host app" (audited on redeem)
    new_person: bool = False  # no account yet: the person makes it, and sets their own password, at the redeem
    display_name: str = ""
    role: str = INVITE_DEFAULT_ROLE  # on `library`, for a NEW person (an existing person keeps the role they have)
    library: str | None = None
    also_libraries: tuple[str, ...] = ()  # more projects a plain link gives (the which-projects dialog's set, #6366)
    folder_id: str | None = None  # a folder of `library` the invitation shares, not the whole project (#5967)
    never_expires: bool = False
    claimed: bool = False  # a redeem is under way: only one at a time may spend the code

    @property
    def invite_id(self) -> str:
        """What the owner's list and Revoke name it by: never the code itself (the code is the secret)."""
        return hashlib.sha256(self.code.encode()).hexdigest()[:16]

    def __post_init__(self) -> None:
        # This table is a store, so it gets the same hydration seam as a DB row
        # (#4347): whatever a caller hands us is normalized to aware UTC once,
        # here, so every later comparison against ``utc_now()`` is type-consistent.
        self.expires_at = ensure_utc(self.expires_at)


# Pairing codes and rate-limit attempts are intentionally process-local.
# The engine manager clamps uvicorn to one worker, so one in-memory table is
# authoritative. If the API is launched outside that path with multiple workers,
# codes minted in one process will not be visible to another.
_PAIRING_CODES: dict[str, _PairingCode] = {}
_REDEEM_LOCK = threading.Lock()  # the claim of a code: two redeems of one code can never both go through
#: A typed hint for a client on what to ask the person next, in a response header, so no client matches prose.
PAIR_NEXT_HEADER = "X-Fichero-Pair-Next"
NEXT_PERSON = "person-required"
NEXT_NEW_PASSWORD = "choose-password"
_PAIRING_ATTEMPTS: dict[str, list[datetime]] = {}
_PAIRING_RENEW_ATTEMPTS: dict[str, list[datetime]] = {}
_PAIRING_WORKER_WARNING_EMITTED = False
_LOCAL_PAIRING_CLIENT_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient", "testserver"}


class PairCodeRequest(BaseModel):
    # Mint the code FOR this person (multiuser.person-bound-invite): an existing person proves who they are with their
    # password; a NEW name makes the account at the redeem, and the person sets their own password then.
    username: str | None = None
    display_name: str | None = None
    role: Literal["viewer", "editor"] = INVITE_DEFAULT_ROLE
    library: str | None = Field(default=None, description="the library the role is granted on, for a new person")
    libraries: list[str] = Field(default_factory=list, description=(
        "more projects a plain link (no person) gives the paired device, beside `library`: the which-projects dialog's ONE link "
        "for a set (#6366); a path that is no project on this Mac is left out"))
    folder_id: str | None = Field(default=None, description=(
        "share one folder of that project instead of the whole project: the person reaches that folder and what is under "
        "it, nothing beside it (`sharing.share-sheet-chooses-what`)"))
    expires_in_days: int | None = Field(default=None, ge=1, le=INVITE_MAX_DAYS, description="default 7")
    never_expires: bool = False


class PairCodeResponse(BaseModel):
    code: str
    person: str | None = None
    invite_id: str | None = None
    role: str | None = None
    never_expires: bool = False
    expires_at: datetime | None = Field(default=None, description="none when the invitation never expires")
    tailnet_url: str | None = None
    spki_pin: str | None = None


class TailnetOfferResponse(BaseModel):
    tailnet_url: str | None = None


class SharingStateResponse(BaseModel):
    multiuser_enabled: bool
    # The host's addresses, in one place (`sharing.state-names-every-address`): the sharing address the engine was
    # started with, its LAN IP, the tailnet name, and who holds the tailnet forward: "ours" | "foreign" | "none" |
    # "unknown" (Tailscale is installed but this engine could not ask it: a sandboxed build, #5317).
    public_base_url: str | None = None
    lan_ip: str | None = None
    tailnet_url: str | None = None
    tailnet_forward: Literal["ours", "foreign", "none", "unknown"] = "none"
    # The one command to paste in Terminal when this engine cannot make the tailnet forward itself
    # (a sandboxed app cannot run the Tailscale CLI, #5317); None when nothing is missing.
    tailnet_serve_command: str | None = None
    # A tailnet forward Fichero did not make (`sharing.stale-forward-says-so`): {"holds", "free_with"}; the generic command
    # above is withheld while it stands, since it fails the same way.
    tailnet_serve_conflict: dict[str, str] | None = None
    paired_device_count: int
    # How many of this Mac's projects someone can open (`sharing.host.asks-which-projects-when-nothing-is-shared`, #6366):
    # 0 makes the app ask which projects to share.
    shared_library_count: int = 0
    # False when this engine bound no TCP listener (socket only; `transport_diagnostics.tcp_listeners()`): no pairing link or
    # remote connection can reach it (`sharing.share.says-why-no-link`, #9434).
    network_listener: bool = True
    # Why Multi-user cannot be turned on yet (no owner password chosen), else None: the pane reads this, not a guess.
    multiuser_blocker: str | None = None
    # The audit row of a change this answer follows (PUT /multiuser): what ⌘Z takes back.
    audit_id: str | None = None


class MultiuserRequest(BaseModel):
    enabled: bool


def _tailnet_serve_command() -> str | None:
    import shlex
    import subprocess

    from fichero_server.security import tailscale_serve  # lazy: app-import budget (#3950)

    # The name the engine knows without asking Tailscale (#6554): a sandboxed engine cannot run the CLI, so the person is
    # shown the one command that makes the forward rather than nothing.
    if not tailscale_serve.known_tailnet_url():
        return None
    from fichero_server.security.bind_host import listen_port

    port = listen_port()
    cli = tailscale_serve.tailscale_cli()
    want = tailscale_serve.wanted_target(port)
    try:
        already_serving = bool(cli) and tailscale_serve.forward_target(tailscale_serve.serve_status(cli), port) == want
    except (OSError, subprocess.SubprocessError, ValueError):
        already_serving = False  # CLI refused, timed out or printed no JSON: we cannot tell, so show the command
    if already_serving:
        return None
    return shlex.join([cli or "tailscale", "serve", "--bg", f"--https={port}", want])


def _shared_library_count(app_db: AppDatabase, *, multiuser: bool) -> int:
    """The projects at least one person other than the owner holds a role on; with no accounts, a paired device reaches
    this Mac's known projects, so they count once a device is paired (#6366). Each project once."""
    shared = set()
    for user in app_db.list_users():
        if not user.is_owner and user.active:
            shared.update(role.library_path for role in app_db.list_library_roles_for_user(user.id))
    if not multiuser and any(not device.revoked for device in app_db.list_devices()):
        from fichero_server.api.routes.library.registry import get_global_database  # lazy: routes import each other
        from fichero_server.models import KnownLibrary

        shared.update(row.path for row in get_global_database().query(KnownLibrary))
    return len(shared)


def _sharing_state(app_db: AppDatabase) -> SharingStateResponse:
    from fichero_server.security import tailscale_serve  # lazy: app-import budget (#3950)
    from fichero_server.security.multiuser import multiuser_enabled, owner_password_gap

    from fichero_server.api import transport_diagnostics
    from fichero_server.security import bind_host

    try:
        lan_ip = bind_host.primary_lan_ip() or None
    except OSError:  # no network: no address, never a failed read of the pane
        lan_ip = None
    enabled = multiuser_enabled()
    conflict = tailscale_serve.forward_conflict(bind_host.listen_port())
    return SharingStateResponse(
        multiuser_enabled=enabled,
        network_listener=transport_diagnostics.tcp_listeners() != [],  # None: this engine did not say, so not judged
        multiuser_blocker=None if enabled else owner_password_gap(app_db),
        public_base_url=(os.environ.get("FICHERO_PUBLIC_BASE_URL") or "").strip() or None,
        lan_ip=lan_ip,
        tailnet_url=tailscale_serve.detected_tailnet_url() or None,
        tailnet_forward=tailscale_serve.forward_state(bind_host.listen_port()),
        tailnet_serve_command=None if conflict else _tailnet_serve_command(),
        tailnet_serve_conflict=conflict,
        paired_device_count=sum(1 for d in app_db.list_devices() if not d.revoked),
        shared_library_count=_shared_library_count(app_db, multiuser=enabled),
    )


class PairRequest(BaseModel):
    code: str = Field(min_length=1)
    device_name: str = Field(min_length=1)
    # Multi-user on: the device chooses and authenticates a person; it is bound to them, not to
    # whoever minted the code (sharing.device-chooses-person, #2403).
    username: str | None = None
    password: str | None = None
    # An invitation to a NEW person: the password they choose for their account (the owner never sees or sets it).
    new_password: str | None = None


class PairingInviteResponse(BaseModel):
    """An unused invitation, as the owner's list shows it (never the code)."""

    id: str
    person: str
    new_person: bool
    role: str | None = Field(default=None, description="the role it gives; none: the person keeps the role they have")
    library: str | None = None
    folder_id: str | None = Field(default=None, description="the folder of the project it shares; none: the whole project")
    minted_by: str
    expires_at: datetime | None = Field(default=None, description="none when it never expires")
    never_expires: bool = False


class PairingInviteListResponse(BaseModel):
    """The owner's unused invitations: `{items, count}`, like every list endpoint."""

    items: list[PairingInviteResponse]
    count: int


class EnrollmentRequest(BaseModel):
    enrollment_secret: str = Field(min_length=1)
    device_name: str = Field(min_length=1)


class PairResponse(BaseModel):
    device_id: str
    device_token: str
    expires_at: datetime


class DeviceResponse(BaseModel):
    id: str
    name: str
    user_id: str
    #: The signed-in person's name, filled by the device list only (the host's Inspector reads "<person> on <device>", #5738).
    username: str | None = None
    created_at: datetime
    last_seen: datetime
    expires_at: datetime
    revoked: bool
    paired_by_device_id: str | None = None


class DeviceListResponse(BaseModel):
    items: list[DeviceResponse]
    count: int


class StatusResponse(BaseModel):
    status: str


class DeviceListParams(BaseModel):
    pass


class DeviceRevokeParams(BaseModel):
    device_id: str = Field(min_length=1)


def get_app_database() -> AppDatabase:
    return get_app_db()


def _multiuser_disabled() -> None:
    if not _use_multiuser_auth():
        raise MultiuserOff()


def _to_public_device(device: Device, paired_by: str | None = None) -> DeviceResponse:
    return DeviceResponse(
        paired_by_device_id=paired_by,
        id=device.id,
        name=device.name,
        user_id=device.user_id,
        created_at=device.created_at,
        last_seen=device.last_seen,
        expires_at=device.expires_at,
        revoked=device.revoked,
    )


def _to_pair_response(device: Device, raw_token: str) -> PairResponse:
    return PairResponse(
        device_id=device.id,
        device_token=raw_token,
        expires_at=device.expires_at,
    )


def _owner_for_pairing(request: Request, app_db: AppDatabase) -> AccountUser:
    if not _use_multiuser_auth():
        session_owner = getattr(request.state, "user", None)
        if getattr(request.state, "session", None) is not None and isinstance(session_owner, AccountUser) and session_owner.is_owner:
            return session_owner  # the owner's own key session (the middleware lets one through only for the Multi-user switch)
        if getattr(request.state, "bootstrap_auth", False):
            owner_accounts = [candidate for candidate in app_db.list_users() if candidate.is_owner]
            active_owners = [candidate for candidate in owner_accounts if candidate.active]
            if active_owners:
                # Single-user mode authenticates the local bootstrap owner. Old
                # account rows must not make local device pairing impossible.
                return active_owners[0]
            if len(owner_accounts) == 0:
                return _single_user_pairing_owner(app_db)
        raise HTTPException(status_code=403, detail="owner access required")
    user = _current_session_user(request)
    if user is not None and user.is_owner:
        return user
    if getattr(request.state, "bootstrap_auth", False):
        owners = [candidate for candidate in app_db.list_users() if candidate.is_owner and candidate.active]
        if len(owners) == 1:
            return owners[0]
    raise HTTPException(status_code=403, detail="owner access required")


def _pairing_user(request: Request, app_db: AppDatabase) -> AccountUser:
    if not _use_multiuser_auth():
        return _owner_for_pairing(request, app_db)
    user = _current_session_user(request)
    if user is None and getattr(request.state, "bootstrap_auth", False):
        # The host app is the owner (loopback + bootstrap, ruled), Multi-user on or off: it must be
        # able to list and revoke the devices it shared with, not only mint codes (#5346).
        return _owner_for_pairing(request, app_db)
    if user is None or not user.active:
        raise HTTPException(status_code=401, detail="missing or invalid Authorization header")
    return user


def _invited_person(request: Request, app_db: AppDatabase, username: str | None) -> AccountUser | None:
    """The EXISTING person a code is minted for, when one is named; None for no name or a NEW name (the account is
    made at the redeem). Only a signed-in owner may name anyone (multiuser.person-bound-invite)."""
    if not (username or "").strip():
        return None
    if not _use_multiuser_auth():
        raise HTTPException(status_code=409, detail="inviting a person needs Multi-user on")
    session_user = _current_session_user(request)
    if not (session_user and session_user.is_owner):
        # Not the ambient start-up key (loopback + bootstrap): inviting a person is an owner's act, signed in.
        raise HTTPException(status_code=403, detail="only a signed-in owner can invite a person")
    person = app_db.get_user_by_username(username.strip())
    if person is None:
        if not _USERNAME.match(username.strip()):
            raise HTTPException(status_code=400, detail="a username is letters, digits, . _ - (up to 64)")
        if app_db.username_taken(username):  # the same name in another case: not a new person, and not that one
            raise HTTPException(status_code=409, detail="a person with that name exists (it differs only in case): use their name exactly")
        return None
    if not person.active:
        raise HTTPException(status_code=403, detail="that person is disabled")
    return person


def _signed_in_owner(request: Request) -> AccountUser:
    """The signed-in owner: the same rule as minting an invitation. The ambient start-up key is not one."""
    session_user = _current_session_user(request)
    if not (session_user and session_user.is_owner):
        raise HTTPException(status_code=403, detail="only a signed-in owner can manage invitations")
    return session_user


def _can_manage_device(request: Request, device: Device) -> bool:
    if getattr(request.state, "bootstrap_auth", False):
        return True  # the host app, as above (#5346)
    user = _current_session_user(request)
    return bool(user and (user.is_owner or user.id == device.user_id))


def _single_user_pairing_owner(app_db: AppDatabase) -> AccountUser:
    """Compatibility name for the shared canonical owner resolver."""
    return ensure_owner_account(app_db)


def _new_pairing_code(groups: int = 2) -> str:
    """Two groups of four (40 bits) for the 10-minute code; four (80 bits) for an invitation, which lives for days."""
    return "-".join(
        "".join(secrets.choice(_PAIRING_ALPHABET) for _ in range(4))
        for _ in range(groups)
    )


def _prune_pairing_codes(now: datetime) -> None:
    now = ensure_utc(now)
    expired = [
        code
        for code, record in _PAIRING_CODES.items()
        if record.used or record.expires_at <= now
    ]
    for code in expired:
        _PAIRING_CODES.pop(code, None)


def _prune_attempt_table(attempts_by_host: dict[str, list[datetime]], now: datetime) -> None:
    window_start = ensure_utc(now) - PAIRING_RATE_WINDOW
    stale_hosts: list[str] = []
    for host, attempts in attempts_by_host.items():
        current = [attempt for attempt in attempts if attempt >= window_start]
        if current:
            attempts_by_host[host] = current
        else:
            stale_hosts.append(host)
    for host in stale_hosts:
        attempts_by_host.pop(host, None)


def _prune_pairing_attempts(now: datetime) -> None:
    _prune_attempt_table(_PAIRING_ATTEMPTS, now)


def _prune_pairing_renew_attempts(now: datetime) -> None:
    _prune_attempt_table(_PAIRING_RENEW_ATTEMPTS, now)


def _detect_configured_worker_count() -> int | None:
    for name in ("FICHERO_UVICORN_WORKERS", "UVICORN_WORKERS", "WEB_CONCURRENCY"):
        value = os.environ.get(name)
        if value:
            try:
                return int(value)
            except ValueError:
                return None

    argv = sys.argv[1:]
    for index, arg in enumerate(argv):
        if arg == "--workers" and index + 1 < len(argv):
            try:
                return int(argv[index + 1])
            except ValueError:
                return None
        if arg.startswith("--workers="):
            try:
                return int(arg.split("=", 1)[1])
            except ValueError:
                return None
    return None


def warn_pairing_single_process_invariant() -> None:
    """Log loudly if pairing is launched with a detectable multi-worker config."""
    global _PAIRING_WORKER_WARNING_EMITTED
    if _PAIRING_WORKER_WARNING_EMITTED:
        return
    _PAIRING_WORKER_WARNING_EMITTED = True
    workers = _detect_configured_worker_count()
    if workers is not None and workers != 1:
        logger.warning(
            "Pairing codes are process-local, but worker count appears to be %s. "
            "Run Fichero with one uvicorn worker or pairing codes may fail across workers.",
            workers,
        )


def _check_rate_limit(
    attempts_by_host: dict[str, list[datetime]],
    request: Request,
    now: datetime,
    *,
    detail: str,
    record_attempt: bool = True,
) -> None:
    _prune_attempt_table(attempts_by_host, now)
    host = _rate_limit_scope_from_request(request)
    attempts = attempts_by_host.get(host, [])
    if len(attempts) >= PAIRING_RATE_LIMIT:
        attempts_by_host[host] = attempts
        raise HTTPException(status_code=429, detail=detail)
    if record_attempt:
        attempts.append(ensure_utc(now))
        attempts_by_host[host] = attempts


def _record_rate_limit_attempt(
    attempts_by_host: dict[str, list[datetime]],
    request: Request,
    now: datetime,
) -> None:
    _prune_attempt_table(attempts_by_host, now)
    host = _rate_limit_scope_from_request(request)
    attempts = attempts_by_host.get(host, [])
    attempts.append(ensure_utc(now))
    attempts_by_host[host] = attempts


def _check_pair_rate_limit(
    request: Request,
    now: datetime,
    *,
    record_attempt: bool = True,
) -> None:
    _check_rate_limit(
        _PAIRING_ATTEMPTS,
        request,
        now,
        detail="pairing rate limit exceeded",
        record_attempt=record_attempt,
    )


def _record_pair_attempt(request: Request, now: datetime) -> None:
    _record_rate_limit_attempt(_PAIRING_ATTEMPTS, request, now)


def _check_pair_renew_rate_limit(request: Request, now: datetime) -> None:
    _check_rate_limit(
        _PAIRING_RENEW_ATTEMPTS,
        request,
        now,
        detail="pairing renew rate limit exceeded",
    )


def _current_paired_device(request: Request) -> Device:
    device = getattr(request.state, "device", None)
    if device is None:
        raise HTTPException(status_code=401, detail="missing or invalid Authorization header")
    return device


def _require_secure_pairing_transport(request: Request) -> None:
    # The app's own private Unix socket: stamped by uds_transport, no client
    # IP, plaintext by design (no network listener exists on it). Without
    # this, Sharing ON showed "HTTP 400: remote pairing requires https" the
    # moment the app minted a QR over UDS (found live 2026-08-27).
    if request.scope.get("fichero.transport") == "uds":
        return
    host = ((request.client.host if request.client else "") or "").lower()
    if host in _LOCAL_PAIRING_CLIENT_HOSTS and not _has_proxy_origin_headers(request):
        return
    if request.url.scheme != "https":
        raise HTTPException(status_code=400, detail="remote pairing requires https")
    # Sharing at a .ts.net name means Tailscale's publicly trusted certificate: system trust, no pin
    # (#5753). Decided by what this engine shares at, not by the caller-supplied Host header.
    if _shares_at_ts_net():
        return
    try:
        validate_spki_pin(os.environ.get("FICHERO_TLS_SPKI_HASH", ""))
    except ValueError as exc:
        raise HTTPException(
            status_code=503,
            detail="remote pairing unavailable without configured SPKI pin",
        ) from exc


def _record_device_audit(
    *,
    action_name: str,
    actor: str,
    params: dict,
    device_id: str,
    before: dict | None = None,
    after: dict | None = None,
) -> ActionAudit:
    audit = ActionAudit(
        action_name=action_name,
        actor=actor,
        target_ids=[device_id],
        params=params,
        before=before,
        after=after,
        created_at=utc_now(),
    )
    get_app_db().save_action_audit(audit)
    return audit


def _owner_only(request: Request, app_db: AppDatabase) -> None:
    if not _pairing_user(request, app_db).is_owner:
        raise HTTPException(status_code=403, detail="only the owner can change Sharing settings")


@router.get("/sharing", response_model=SharingStateResponse)
def sharing_state(request: Request, app_db: AppDatabase = Depends(get_app_database)) -> SharingStateResponse:
    """Read Sharing state: Multi-user, the detected tailnet address, paired device count (#5751)."""
    _owner_only(request, app_db)
    return _sharing_state(app_db)


class AddressRowResponse(BaseModel):
    kind: Literal["tailnet", "local-name", "lan"]
    url: str
    label: str
    listening: bool
    reason: str | None = Field(default=None, description="why this row cannot work, in one line; none when nothing is known against it")


class AddressListResponse(BaseModel):
    items: list[AddressRowResponse]
    count: int


class CertificatePinResponse(BaseModel):
    spki_pin: str = Field(description="the pin of this host's certificate key: the next one when announced, the new current one after a switch")


def _tls_material_paths() -> tuple[str, str]:
    certificate, key = os.environ.get("FICHERO_TLS_CERTFILE", ""), os.environ.get("FICHERO_TLS_KEYFILE", "")
    if not certificate or not key:
        raise HTTPException(status_code=409, detail="this engine is not serving a sharing certificate, so there is none to replace")
    return certificate, key


@router.post("/certificate/next", response_model=CertificatePinResponse)
def announce_next_certificate(request: Request, app_db: AppDatabase = Depends(get_app_database)) -> CertificatePinResponse:
    """`crypto.cert.rotation-with-pin-rollover`: prepare the next certificate key beside the current one and return its
    pin, to be passed to paired devices before `/pair/certificate/switch`. The current certificate keeps serving."""
    _owner_only(request, app_db)
    from fichero_server.security.remote_access_tls import prepare_next_certificate

    return CertificatePinResponse(spki_pin=prepare_next_certificate(*_tls_material_paths()))


@router.post("/certificate/switch", response_model=CertificatePinResponse)
def switch_certificate(request: Request, app_db: AppDatabase = Depends(get_app_database)) -> CertificatePinResponse:
    """Make the announced next certificate the current one on disk and drop the old key; the engine serves it from its
    next start."""
    _owner_only(request, app_db)
    from fichero_server.security.remote_access_tls import switch_to_next_certificate

    try:
        return CertificatePinResponse(spki_pin=switch_to_next_certificate(*_tls_material_paths()))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/addresses", response_model=AddressListResponse)
def pair_addresses(request: Request, app_db: AppDatabase = Depends(get_app_database)) -> AddressListResponse:
    """Every address this Mac can be reached at, in the order to try (`sharing.address-choice`): the Share sheet draws it.
    Never a loopback address. The host cannot see client isolation, so a `.local` or IP row is "listening", never "works"."""
    _owner_only(request, app_db)
    from fichero_server.security.sharing_report import address_rows  # lazy: app-import budget (#3950)

    rows = address_rows()
    return AddressListResponse(items=[AddressRowResponse(**r.model_dump()) for r in rows], count=len(rows))


@router.put("/multiuser", response_model=SharingStateResponse)
def set_multiuser(
    request: Request,
    body: MultiuserRequest,
    app_db: AppDatabase = Depends(get_app_database),
    ctx: ActionContext = Depends(app_action_context),
) -> SharingStateResponse:
    """Set the persisted Multi-user switch through the audited action layer (#5751); the Settings
    switch, the CLI and MCP share this route. Only a request over the engine's Unix socket may (the Mac's own app, its
    start-up credential, no key session needed); any TCP request is refused, an owner session included
    (`multiuser.owner-session-sets-the-switch`, owner ruling 2026-11-12).
    App-wide, so no library header is needed (`sharing.multiuser-switch-needs-no-library`): the audit row goes to the
    global library package, as the known-library registry's actions do; the Settings window sends no library."""
    if request.scope.get("fichero.transport") != "uds":  # owner ruling 2026-11-12: only this Mac's own app, over its socket
        raise HTTPException(status_code=403, detail="only this Mac's own app can change Multi-user")
    _owner_only(request, app_db)
    from fichero_server.api.routes.library.registry import get_global_database  # lazy: routes import each other

    db: Database = get_global_database()  # after the refusals: a refused caller opens or creates nothing
    try:
        result = registry.invoke(db, "sharing.set_multiuser", body.model_dump(), ctx)
    except ActionRefused as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _sharing_state(app_db).model_copy(update={"audit_id": result.audit_id})


class MultiuserParams(BaseModel):
    enabled: bool


def _multiuser_invert(before: dict | None, after: dict | None, ctx: ActionContext) -> tuple[str, dict] | None:
    return ("sharing.set_multiuser", {"enabled": before["enabled"]}) if before else None


@action("sharing.set_multiuser", MultiuserParams, domains=["sharing"], undoable=True, invert=_multiuser_invert, owner_only=True,
        owner_scope="app")  # the switch is app-wide: an owner needs no role in this one library (## 797)
def _set_multiuser_action(_db, params: MultiuserParams, ctx: ActionContext):
    """Who sees every library: audited and undoable. Owner only at the route; the environment wins."""
    from fichero_server.security.authz import AuthorizationError
    from fichero_server.security.multiuser import MULTIUSER_SETTING_KEY, multiuser_enabled

    # Owner-only HERE, not only at the route: POST /api/actions/invoke, MCP and chat reach this action
    # with library WRITE alone, and an editor who turned Multi-user off would own every library (review 58).
    if not ctx.is_bootstrap:
        person = next((u for u in get_app_db().list_users() if u.username == ctx.actor), None)
        if not (person and person.active and person.is_owner):
            raise AuthorizationError("only the owner can change Multi-user", required="owner")
    if (os.environ.get("FICHERO_MULTIUSER") or "").strip():
        raise ActionRefused("Multi-user is set by FICHERO_MULTIUSER; unset it to change it here")
    app_db = get_app_db()
    if params.enabled:  # turning it on: someone must be able to sign in with a password (#5908)
        from fichero_server.security.multiuser import owner_password_gap

        if gap := owner_password_gap(app_db):
            raise ActionRefused(gap)  # the route answers 409 in these words
    before = {"enabled": multiuser_enabled()}
    app_db.set_setting(MULTIUSER_SETTING_KEY, "true" if params.enabled else "false")
    after = {"enabled": params.enabled}
    return after, ChangeSpec(domains=["sharing"], before=before, after=after)


def _shares_at_ts_net() -> bool:
    from urllib.parse import urlparse

    public = (os.environ.get("FICHERO_PUBLIC_BASE_URL") or "").strip()
    return (urlparse(public).hostname or "").lower().endswith(".ts.net")


@router.get("/tailnet", response_model=TailnetOfferResponse)
def detected_tailnet(
    request: Request,
    app_db: AppDatabase = Depends(get_app_database),
) -> TailnetOfferResponse:
    """This Mac's `.ts.net` address when Tailscale is running, for the share sheet to offer (#5318)."""
    _pairing_user(request, app_db)
    from fichero_server.security import tailscale_serve  # lazy: app-import budget (#3950)

    return TailnetOfferResponse(tailnet_url=tailscale_serve.detected_tailnet_url() or None)


def _register_link_library(package: str) -> bool:
    """Put the project a link was minted for on this Mac's known-library list if it is not there. False (logged) when it
    could not be written: the redeem then refuses with a 503 before anything is made (`pair_device`)."""
    from fichero_server.api.routes.library.registry import get_global_database  # lazy: routes import each other
    from fichero_server.models import KnownLibrary

    try:
        registry = get_global_database()
        if not registry.query(KnownLibrary, path=package):
            registry.save(KnownLibrary(path=package, name=Path(package).name))
    except Exception:
        logger.warning("Could not register %s for a paired device", package, exc_info=True)
        return False
    return True


def _library_a_link_is_for(request: Request, body: PairCodeRequest) -> str | None:
    """The project a plain pairing link is minted for (the one named, else the one open in the request), as the registry
    spells it, or None when it names no package on this Mac. A link minted for a project must reach it
    (`sharing.link-grants-its-project`, #6359): the redeem puts it on this Mac's known-library list."""
    from fichero_server.security import authz

    from fichero_server.api.library_header import optional_library_path  # the header is percent-encoded: a space or accent

    named = (body.library or optional_library_path(request) or "").strip()
    package = authz.normalize_library_path(named) if named else None
    if package is None or not os.path.isfile(os.path.join(package, "fichero.duckdb")):
        return None
    return package


def _projects_a_link_also_gives(body: PairCodeRequest | None) -> tuple[str, ...]:
    """The other projects a plain link names, as the registry spells them, each once; a path with no project is left out."""
    from fichero_server.security import authz

    out: list[str] = []
    for named in body.libraries if body else []:
        package = authz.normalize_library_path(named.strip()) if named.strip() else None
        if package and package not in out and os.path.isfile(os.path.join(package, "fichero.duckdb")):
            out.append(package)
    return tuple(out)


@router.post("/code", response_model=PairCodeResponse)
def create_pairing_code(
    request: Request,
    body: PairCodeRequest | None = None,
    app_db: AppDatabase = Depends(get_app_database),
) -> PairCodeResponse:
    """Mint a short-lived one-time pairing code for the authenticated caller."""
    _require_secure_pairing_transport(request)
    user = _pairing_user(request, app_db)
    body = body or PairCodeRequest()
    invited = _invited_person(request, app_db, body.username)
    named = (body.username or "").strip()
    new_name = named if named and invited is None else None
    person_name = invited.username if invited else new_name
    if person_name is None and (body.never_expires or body.expires_in_days is not None):
        raise HTTPException(status_code=400, detail="a lifetime is for an invitation to a named person")
    library_path = None
    folder_id = (body.folder_id or "").strip() or None
    if folder_id and person_name is None:
        raise HTTPException(status_code=400, detail="a folder is shared with a named person: name who it is for")
    granted_role = None  # the role this invitation really gives; the answer, the list and the audit all say this
    if person_name is not None:
        from fichero_server.security import authz

        # The library is the one the owner named, else the one open in the request (X-Fichero-Library-Path).
        from fichero_server.api.library_header import optional_library_path

        library = body.library or optional_library_path(request) or None
        if library is not None:
            try:
                authz.require_owner(_current_session_user(request), library)  # only the library's owner grants on it
            except authz.AuthorizationError as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            library_path = authz.normalize_library_path(library)
        if folder_id:
            if library_path is None:
                raise HTTPException(status_code=409, detail="a folder is shared from a project: open it (or name it) and share again")
            try:
                authz.folder_of_library(library_path, folder_id)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        if invited is None:
            if library_path is None:
                raise HTTPException(
                    status_code=409,
                    detail="a new person needs a library to be invited to: open one (or name it) and invite again",
                )
            granted_role = body.role
        elif folder_id:  # a folder shared to an existing person: the role asked, on that folder
            held = app_db.get_library_role(invited.id, library_path) if library_path else None
            if held is not None and (held.role in ("owner", "editor") or (held.role == "viewer" and body.role != "editor")):
                # No downgrade and no second grant: the owner is told, in words, that the person already reaches it all.
                raise HTTPException(
                    status_code=409,
                    detail=f"{invited.username} already has more access: {held.role} of the whole project. Nothing was shared.")
            granted_role = body.role
        elif library_path is not None:  # an existing person keeps the role they have; that is what is said
            held = app_db.get_library_role(invited.id, library_path)
            granted_role = held.role if held else None
    from fichero_server.api.transport_diagnostics import network_listener_gap, tcp_listeners
    from fichero_server.security import bind_host, tailscale_serve

    # A link never names an address nothing listens on (`sharing.link-names-a-listener`); a live Tailscale forward to
    # the loopback listener is somewhere to listen (t58).
    forward = tailscale_serve.forward_state(bind_host.listen_port()) == "ours"
    if gap := network_listener_gap(os.environ.get("FICHERO_PUBLIC_BASE_URL") or "", tcp_listeners(), tailnet_forward=forward):
        raise HTTPException(status_code=409, detail=gap)
    now = utc_now()
    _prune_pairing_codes(now)
    code = _new_pairing_code(4 if person_name else 2)
    if person_name is None:
        expires_at = now + PAIRING_CODE_TTL
    else:  # an invitation lives for days (7 by default), or until revoked when the owner says never expires
        expires_at = NEVER_EXPIRES if body.never_expires else now + timedelta(days=body.expires_in_days or INVITE_DEFAULT_DAYS)
    _PAIRING_CODES[code] = _PairingCode(
        code=code,
        user_id=(invited or user).id,
        expires_at=expires_at,
        paired_by_device_id=getattr(getattr(request.state, "device", None), "id", None),
        ambient=person_name is None and _use_multiuser_auth() and _current_session_user(request) is None,
        person=person_name,
        new_person=new_name is not None,
        display_name=(body.display_name or "").strip(),
        role=granted_role or "",
        library=library_path or _library_a_link_is_for(request, body),
        also_libraries=() if person_name else _projects_a_link_also_gives(body),
        folder_id=folder_id,
        never_expires=body.never_expires and person_name is not None,
        minted_by=(_current_session_user(request).username if _current_session_user(request) else "host app"),  # "host app": a code naming no person
    )
    # FICHERO_TAILNET_URL, else a `.ts.net` sharing address -- which is all the app sets (#2603).
    from fichero_server.security import tailscale_serve  # lazy: app-import budget (#3950)

    tailnet_url = tailscale_serve.tailnet_url()
    if tailnet_url:
        try:
            tailnet_url = validate_tailnet_url(tailnet_url)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc  # the host's own sharing address is not usable
    record = _PAIRING_CODES[code]
    if person_name:  # every mint is audited: who, for whom, what role on which library, until when (never the code)
        get_app_db().save_action_audit(ActionAudit(
            action_name="invite.mint", actor=record.minted_by, target_ids=[record.invite_id],
            params={"person": person_name, "new_person": record.new_person, "role": granted_role,
                    "library": library_path, "folder_id": folder_id, "never_expires": record.never_expires,
                    "expires_at": None if record.never_expires else expires_at.isoformat()},
            created_at=utc_now()))
    return PairCodeResponse(
        code=code,
        person=person_name,
        invite_id=record.invite_id if person_name else None,
        role=granted_role,
        never_expires=record.never_expires,
        expires_at=None if record.never_expires else expires_at,
        tailnet_url=tailnet_url or None,
        # By the sharing address the guest uses, not by whether Tailscale is up: .ts.net is system
        # trust (no pin), anything else (.local, an IP) is pinned (#5753).
        spki_pin=None if _shares_at_ts_net() else (os.environ.get("FICHERO_TLS_SPKI_HASH") or "").strip() or None,
    )


@router.get("/invites", response_model=PairingInviteListResponse)
def list_invites(request: Request, app_db: AppDatabase = Depends(get_app_database)) -> PairingInviteListResponse:
    """The owner's list of unused invitations to named people, with their expiry (never the codes)."""
    _signed_in_owner(request)
    now = utc_now()
    _prune_pairing_codes(now)
    items = [
        PairingInviteResponse(
            id=r.invite_id, person=r.person, new_person=r.new_person, role=r.role or None, library=r.library, folder_id=r.folder_id,
            minted_by=r.minted_by, expires_at=None if r.never_expires else r.expires_at, never_expires=r.never_expires,
        )
        for r in _PAIRING_CODES.values()
        if r.person and not r.used
    ]
    return PairingInviteListResponse(items=items, count=len(items))


@router.delete("/invites/{invite_id}")
def revoke_invite(invite_id: str, request: Request, app_db: AppDatabase = Depends(get_app_database)) -> dict[str, str]:
    """Revoke an unused invitation at any time, a never-expiring one too: the link stops working at once."""
    _signed_in_owner(request)
    for code, record in list(_PAIRING_CODES.items()):
        if record.person and record.invite_id == invite_id:
            _PAIRING_CODES.pop(code, None)
            get_app_db().save_action_audit(ActionAudit(
                action_name="invite.revoke", actor=actor_from_request(request) or "owner", target_ids=[invite_id],
                params={"person": record.person, "minted_by": record.minted_by}, created_at=utc_now()))
            return {"status": "revoked"}
    raise HTTPException(status_code=404, detail="no such invitation")


@router.post("", response_model=PairResponse)
def pair_device(
    request: Request,
    body: PairRequest,
    app_db: AppDatabase = Depends(get_app_database),
) -> PairResponse:
    """Exchange a valid one-time pairing code for a device token."""
    _require_secure_pairing_transport(request)
    now = utc_now()
    _prune_pairing_codes(now)
    _check_pair_rate_limit(request, now, record_attempt=False)

    claimed_here: _PairingCode | None = None
    try:
        code = body.code.strip().upper()
        record = _PAIRING_CODES.get(code)
        if record is None or record.used or record.expires_at <= now:
            raise HTTPException(status_code=401, detail="invalid or expired pairing code")
        with _REDEEM_LOCK:  # one redeem at a time may spend a code: the other is told, in words, and spends nothing
            if record.claimed:
                raise HTTPException(
                    status_code=409, detail="this code is being used right now: if that was not you, ask for a new one"
                )
            record.claimed = True
            claimed_here = record

        name = body.device_name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="device_name is required")

        user_id = record.user_id
        chosen = None
        if record.person and not _use_multiuser_auth():
            # Multi-user was turned off after the invite: nothing is bound, nothing is spent, and the answer is the
            # one a bad code gets (it does not say what the setting is).
            raise HTTPException(status_code=401, detail="invalid or expired pairing code")
        new_account = None
        if record.person:
            # The code was minted for this person: the device is theirs and no one else's, and they prove who they
            # are: an existing person with their password, a new person by choosing one (the owner never sets it).
            if body.username is not None and body.username.strip() != record.person:
                raise HTTPException(status_code=403, detail="this invitation is for another person")
            if record.new_person:
                if app_db.username_taken(record.person):
                    raise HTTPException(status_code=409, detail="that username is taken now: ask for a new invitation")
                if len(body.new_password or "") < MIN_NEW_PASSWORD:
                    raise HTTPException(
                        status_code=400,
                        detail=f"choose a password of at least {MIN_NEW_PASSWORD} characters to accept this invitation",
                        headers={PAIR_NEXT_HEADER: NEXT_NEW_PASSWORD},
                    )
            else:
                chosen = app_db.get_user_by_username(record.person)
                if chosen is None or not chosen.active:
                    _PAIRING_CODES.pop(code, None)
                    raise HTTPException(status_code=401, detail="invalid or expired pairing code")
                if body.password is None:
                    raise HTTPException(
                        status_code=401,
                        detail=f"person required: this invitation is for {record.person}; sign in as them with their password",
                        headers={PAIR_NEXT_HEADER: NEXT_PERSON},
                    )
                if not accounts.verify_password(body.password, chosen.password_hash):
                    raise HTTPException(status_code=401, detail="invalid username or password")
                user_id = chosen.id
            if record.new_person:
                new_account = True
        elif body.username is not None:
            if not _use_multiuser_auth():
                raise HTTPException(status_code=409, detail="choosing a person needs Multi-user on")
            chosen = app_db.get_user_by_username(body.username.strip())
            if chosen is None or not accounts.verify_password(
                body.password or "", chosen.password_hash if chosen else accounts.hash_password("x")
            ):
                raise HTTPException(status_code=401, detail="invalid username or password")
            if not chosen.active:
                raise HTTPException(status_code=403, detail="user is disabled")
            user_id = chosen.id
        # Before any account, grant or device exists: a registry that cannot be written refuses with nothing left behind.
        for package in [p for p in (record.library, *record.also_libraries) if p]:
            # The host's list of what a device may open names the project the link was minted for, even when it was never
            # put in the registry (a project the app made on first run): else the guest is told it was not given it.
            if not _register_link_library(package):
                raise HTTPException(
                    status_code=503, detail="this Mac could not record the shared project; try the link again",
                )
        if new_account:
            chosen = app_db.create_user(
                username=record.person,
                display_name=record.display_name or record.person,
                password_hash=accounts.hash_password(body.new_password or ""),
                is_owner=False,
                active=True,
            )
            user_id = chosen.id
            if record.library and not record.folder_id:  # the role the owner picked (a viewer unless they said editor), on the library they named
                app_db.set_library_role(user_id=chosen.id, library_path=record.library, role=record.role)
        if record.folder_id and record.library and chosen is not None:
            # A folder shared (`sharing.share-sheet-chooses-what`, #5967): the person reaches that folder and what is
            # under it, nothing beside it. The owner who minted the invitation was checked at the mint.
            from fichero_server.security import authz

            try:
                authz.apply_folder_grant(library_path=record.library, user_id=chosen.id, folder_id=record.folder_id,
                                         role=record.role or INVITE_DEFAULT_ROLE)
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=f"the shared folder is no longer there: {exc}") from exc
        if _use_multiuser_auth():
            if chosen is None and record.ambient:
                # The host owner is never ambient on a remote device: the device says who it is.
                raise HTTPException(
                    status_code=401, detail="person required: this library uses Multi-user, sign in as a person",
                    headers={PAIR_NEXT_HEADER: NEXT_PERSON},
                )
            user = chosen or app_db.get_user(record.user_id)
            if user is None or not user.active:
                record.used = True
                _PAIRING_CODES.pop(code, None)
                raise HTTPException(status_code=401, detail="invalid or expired pairing code")
            user_id = user.id

        raw_token = accounts.new_session_token()
        device = app_db.create_device(
            name=name,
            user_id=user_id,
            token_hash=accounts.hash_token(raw_token),
        )
        if record.paired_by_device_id:
            app_db.set_device_paired_by(device.id, record.paired_by_device_id)
        # Through `tailscale serve` (its identity headers) vs straight onto the .local/LAN listener.
        app_db.set_device_route(device.id, "tailnet" if _has_proxy_origin_headers(request) else "lan")
        record.used = True
        _PAIRING_CODES.pop(code, None)
        for package in [p for p in (record.library, *record.also_libraries) if p]:
            owner = app_db.get_user(user_id)
            if owner is not None and owner.is_owner and app_db.get_library_role(owner.id, package) is None:
                # The owner owns the project they minted a link for: a device that is theirs must reach it, whether or not
                # the project ever had a roles row (one the app made on first run did not).
                app_db.set_library_role(user_id=owner.id, library_path=package, role="owner")
        if record.person:
            _record_device_audit(
                action_name="device.pair_for_person",
                actor=f"invite:{record.minted_by}",
                params={"person": record.person, "minted_by": record.minted_by, "device_name": name,
                        "new_person": bool(new_account), "role": record.role if new_account else None,
                        "library": record.library if new_account else None, "folder_id": record.folder_id,
                        "never_expires": record.never_expires},
                device_id=device.id,
                after=_to_public_device(device).model_dump(mode="json"),
            )
        return _to_pair_response(device, raw_token)
    except HTTPException as exc:
        if exc.status_code != 503:  # this Mac's fault is not the guest's failed attempt
            _record_pair_attempt(request, now)
        raise
    finally:
        if claimed_here is not None and not claimed_here.used:
            claimed_here.claimed = False  # a refusal spends nothing: the code is good for the next try


class SignInDeviceRequest(BaseModel):
    """A person signs a device in with no code (`sharing.people.sign-in-without-a-code`): sent once over the pinned TLS
    connection, never stored or logged."""

    device_name: str = Field(min_length=1)
    username: str = Field(min_length=1)
    password: str


@router.post("/sign-in", response_model=PairResponse)
def sign_in_device(
    request: Request,
    body: SignInDeviceRequest,
    app_db: AppDatabase = Depends(get_app_database),
) -> PairResponse:
    """With accounts on, make a device bound to the person who signed in and hand back its token: the address, a username and
    a password, no pair code (Step 8.9). The pair code stays for a device with no person (accounts off)."""
    _require_secure_pairing_transport(request)
    now = utc_now()
    _check_pair_rate_limit(request, now, record_attempt=False)
    try:
        if not _use_multiuser_auth():
            raise HTTPException(status_code=409, detail="this Mac does not use accounts: ask for a pairing link")
        name = body.device_name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="device_name is required")
        person = app_db.get_user_by_username(body.username.strip())
        # An unknown name costs the same hash as a wrong password and reads the same: no one learns who has an account.
        matches = accounts.verify_password(body.password, person.password_hash if person else accounts.hash_password(" "))
        if person is None or not matches:
            raise HTTPException(status_code=401, detail="invalid username or password")
        if not person.active:
            raise HTTPException(status_code=403, detail="user is disabled")
        raw_token = accounts.new_session_token()
        device = app_db.create_device(name=name, user_id=person.id, token_hash=accounts.hash_token(raw_token))
        app_db.set_device_route(device.id, "tailnet" if _has_proxy_origin_headers(request) else "lan")
        _record_device_audit(
            action_name="device.sign_in",
            actor=f"user:{person.username}",
            params={"person": person.username, "device_name": name},
            device_id=device.id,
            after=_to_public_device(device).model_dump(mode="json"),
        )
        return _to_pair_response(device, raw_token)
    except HTTPException:
        _record_pair_attempt(request, now)
        raise


@router.post("/enroll", response_model=PairResponse)
def enroll_device(
    request: Request,
    body: EnrollmentRequest,
    app_db: AppDatabase = Depends(get_app_database),
) -> PairResponse:
    """Exchange one owner's synced enrollment secret for a new device token."""
    _require_secure_pairing_transport(request)
    now = utc_now()
    _check_pair_rate_limit(request, now, record_attempt=False)

    try:
        secret = app_db.get_enrollment_secret_by_token_hash(
            accounts.hash_token(body.enrollment_secret.strip())
        )
        if secret is None or secret.revoked:
            raise HTTPException(status_code=401, detail="invalid enrollment secret")
        user = app_db.get_user(secret.user_id)
        if user is None or not user.active:
            raise HTTPException(status_code=401, detail="invalid enrollment secret")

        name = body.device_name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="device_name is required")
        raw_token = accounts.new_session_token()
        device = app_db.create_device(
            name=name,
            user_id=user.id,
            token_hash=accounts.hash_token(raw_token),
        )
        app_db.set_device_route(device.id, "tailnet" if _has_proxy_origin_headers(request) else "lan")
        _record_device_audit(
            action_name="device.enroll",
            actor=f"enrollment:{secret.id}",
            params={"device_name": name},
            device_id=device.id,
            after=_to_public_device(device).model_dump(mode="json"),
        )
        logger.warning("Device enrolled for %s: %s", user.username, name)
        return _to_pair_response(device, raw_token)
    except HTTPException:
        _record_pair_attempt(request, now)
        raise


class OwnDevicesRequest(BaseModel):
    enabled: bool


class OwnDevicesResponse(BaseModel):
    enabled: bool
    engine_id: str = Field(description="this engine's id: the account of the Keychain item the Mac writes or deletes")
    enrollment_secret: str | None = Field(default=None, description="the new secret, shown once; none when turned off")


def _require_owner_over_uds(request: Request, app_db: AppDatabase) -> AccountUser:
    """The owner, asking over this Mac's own Unix socket; 403 for anyone else."""
    if request.scope.get("fichero.transport") != "uds":
        raise HTTPException(status_code=403, detail="only this Mac's own app can change sign-in options")
    owner = _pairing_user(request, app_db)
    if not owner.is_owner:
        raise HTTPException(status_code=403, detail="only the owner can change sign-in options")
    return owner


@router.put("/own-devices", response_model=OwnDevicesResponse)
def set_own_devices(
    request: Request,
    body: OwnDevicesRequest,
    app_db: AppDatabase = Depends(get_app_database),
) -> OwnDevicesResponse:
    """`signin.own.*` (#6568): on mints a NEW 32-byte enrollment secret for the owner (stored only as a hash) and
    retires every earlier one; off retires them all. Only this Mac's own app, over its Unix socket, may."""
    owner = _require_owner_over_uds(request, app_db)
    _audit(request, app_db, "pair.own_devices", owner.id, enabled=body.enabled)
    app_db.revoke_enrollment_secrets()
    engine_id = _engine_id(app_db)
    if not body.enabled:
        return OwnDevicesResponse(enabled=False, engine_id=engine_id)
    secret = secrets.token_urlsafe(32)
    app_db.create_enrollment_secret(user_id=owner.id, token_hash=accounts.hash_token(secret))
    return OwnDevicesResponse(enabled=True, engine_id=engine_id, enrollment_secret=secret)


@router.get("/devices", response_model=DeviceListResponse)
def list_devices(
    request: Request,
    app_db: AppDatabase = Depends(get_app_database),
) -> DeviceListResponse:
    """List paired devices for owners or one caller's own account."""
    user = _pairing_user(request, app_db)
    devices = app_db.list_devices()
    if not user.is_owner:
        devices = [device for device in devices if device.user_id == user.id]
    paired_by = app_db.device_paired_by()
    names = {account.id: account.username for account in app_db.list_users()}
    items = [
        _to_public_device(device, paired_by.get(device.id)).model_copy(update={"username": names.get(device.user_id)})
        for device in devices
    ]
    return DeviceListResponse(items=items, count=len(items))


@router.post("/devices/renew", response_model=PairResponse)
def renew_device_token(
    request: Request,
    app_db: AppDatabase = Depends(get_app_database),
) -> PairResponse:
    """Rotate one valid paired-device token and extend its expiry."""
    now = utc_now()
    _check_pair_renew_rate_limit(request, now)
    current = _current_paired_device(request)
    raw_token = accounts.new_session_token()
    renewed = app_db.renew_device(
        current.id,
        token_hash=accounts.hash_token(raw_token),
        when=now,
    )
    if renewed is None:
        raise HTTPException(status_code=401, detail="missing or invalid Authorization header")
    _record_device_audit(
        action_name="device.renew",
        actor=actor_from_request(request),
        params={"device_id": renewed.id},
        device_id=renewed.id,
        before=_to_public_device(current).model_dump(mode="json"),
        after=_to_public_device(renewed).model_dump(mode="json"),
    )
    return _to_pair_response(renewed, raw_token)


@router.post("/devices/revoke-self", response_model=StatusResponse)
def revoke_own_device(
    request: Request,
    app_db: AppDatabase = Depends(get_app_database),
) -> StatusResponse:
    """A paired device revokes its OWN pairing, authenticated by its own token (`m2p.ios.forget-revokes-on-the-mac`, #6133):
    the Mac stops listing it and the token stops working. The device is the caller's, never named in the request, so a
    device cannot revoke another. Audited like renew."""
    current = _current_paired_device(request)
    revoked = app_db.revoke_device(current.id)
    if revoked is None:
        raise HTTPException(status_code=401, detail="missing or invalid Authorization header")
    _record_device_audit(
        action_name="device.revoke_self",
        actor=actor_from_request(request),
        params={"device_id": current.id},
        device_id=current.id,
        before=_to_public_device(current).model_dump(mode="json"),
        after=_to_public_device(revoked).model_dump(mode="json"),
    )
    return StatusResponse(status="ok")


@router.post("/devices/{device_id}/revoke", response_model=StatusResponse)
def revoke_device(
    request: Request,
    device_id: str,
    app_db: AppDatabase = Depends(get_app_database),
) -> StatusResponse:
    """Revoke one paired device token."""
    _pairing_user(request, app_db)
    device = app_db.get_device(device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="device not found")
    if not _can_manage_device(request, device):
        raise HTTPException(status_code=403, detail="owner access required")
    device = app_db.revoke_device(device_id)
    if device is None:
        raise HTTPException(status_code=404, detail="device not found")
    return StatusResponse(status="ok")


def _ctx_may_manage(ctx: ActionContext, device: Device) -> bool:
    """The action twin of `_can_manage_device` (#5345). Reached through `/api/actions/invoke`, the
    device actions used to need only library write access, so any editor could list every device
    and revoke the owner's. The host app (bootstrap) may; with Multi-user on, so may an owner, or the
    person who paired this device. With Multi-user off only the host app may, as over REST."""
    if ctx.is_bootstrap:
        return True
    if not _use_multiuser_auth():
        return False
    user = next((u for u in get_app_db().list_users() if u.username == ctx.actor), None)
    return bool(user and user.active and (user.is_owner or user.id == device.user_id))


@action("device.list", DeviceListParams, domains=["device"], undoable=False)
def _device_list_action(_db, _params: DeviceListParams, ctx: ActionContext):
    """Registry read action for the app-wide paired-device list."""
    devices = [
        _to_public_device(device).model_dump(mode="json")
        for device in get_app_db().list_devices()
        if _ctx_may_manage(ctx, device)
    ]
    result = {"items": devices, "count": len(devices)}
    return (
        result,
        ChangeSpec(
            domains=["device"],
            after=result,
        ),
    )


@action("device.revoke", DeviceRevokeParams, domains=["device"], undoable=False)
def _device_revoke_action(_db, params: DeviceRevokeParams, ctx: ActionContext):
    """Registry mutation action for revoking an app-wide paired device."""
    app_db = get_app_db()
    before = app_db.get_device(params.device_id)
    if before is not None and not _ctx_may_manage(ctx, before):
        from fichero_server.security.authz import AuthorizationError

        raise AuthorizationError("only the owner, or the person who paired it, can revoke a device", required="owner")
    device = app_db.revoke_device(params.device_id)
    if device is None:
        raise ValueError("device not found")
    result = _to_public_device(device).model_dump(mode="json")
    return (
        result,
        ChangeSpec(
            domains=["device"],
            target_ids=[params.device_id],
            before=before.model_dump(mode="json") if before is not None else None,
            after=result,
            emit_type="device.revoked",
        ),
    )
