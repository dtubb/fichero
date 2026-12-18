"""FicheroClient — a thin synchronous HTTP wrapper around the Fichero backend.

The backend binds to 127.0.0.1:8765 and requires two things on most requests:

* ``Authorization: Bearer <token>`` — a per-launch shared secret the engine
  writes to ``~/Library/Application Support/Fichero/.api-key`` (mode 0600).
  See ``fichero/api/auth.py`` for the writer side.
* ``X-Fichero-Library-Path`` — the ``.fichero`` package the request operates on.

This client discovers the token automatically and attaches both headers. Where
a backend response shape is captured by an existing Pydantic model in
``fichero_server.models``, the method imports it and returns the validated typed
instance — so callers see ``Document`` / ``Workflow`` / ``Artifact`` rather
than ``Any``, and shape drift becomes a loud ``ValidationError`` at the
boundary instead of a silent ``KeyError`` deep in the formatter. The CLI and
the backend share the source-of-truth Pydantic types by direct import (no
codegen, no possibility of drift). Endpoints that return custom shapes still
return ``Any`` for now — they'll get typed in follow-up commits.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import ipaddress
import os
import secrets
import socket
import stat
import re
import ssl
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote
from urllib.parse import urlparse

from collections.abc import Iterator

import httpx

if TYPE_CHECKING:
    from fichero_server.api.routes.document.segments import (
        SegmentDetailResponse,
        SegmentReferenceResponse,
    )

from fichero_server.api.routes.system.activity import ActivityResponse
from fichero_server.api.routes.document.artifacts import ArtifactResponse
from fichero_server.api.routes.document.compare_readings import CompareReadingsResponse
from fichero_server.api.routes.ingest.core import IngestTaskResponse, IngestTaskStatus
from fichero_server.api.routes.document.inspector import (
    DocumentInspectorResponse,
    DocumentKnowledgeGraphResponse,
)
from fichero_server.api.routes.entity.entities import (
    EntityAuditResponse,
    EntityCoOccurrence,
    EntityDocumentLink,
    EntityDrillDownResponse,
    EntityResolutionResponse,
    TopEntityRow,
)
from fichero_server.api.routes.entity.inspector import EntityInspectorResponse
from fichero_server.api.routes.kg.graph import NeighborhoodResponse
from fichero_server.api.routes.kg.rebuild import RebuildResponse
from fichero_server.api.routes.kg.search import KGSearchResponse
from fichero_server.api.routes.ai.model_comparison import ComparisonResultResponse
from fichero_server.api.routes.ai.provider_models import ProviderResponse
from fichero_server.models.hermeneutics import Interpretation
from fichero_server.api.routes.search import SearchResponse
from fichero_server.api.routes.system.settings import AIDefaults
from fichero_server.api.routes.workflow.workflows import WorkflowResponse
from fichero_server.api.routes.workflow_execution.schemas import (
    ExecuteAcceptedResponse,
    ExecutionStatusResponse,
    ThreadListResponse,
)
from fichero_server.api.routes.workflow_execution.threads import (
    CancelResponse,
    ThreadDeletedResponse,
)
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity, Note, NoteKind
from fichero_server.models import (
    Artifact,
    ClaimListResponse,
    Document,
    KnownLibrary,
    LibraryCreateResponse,
    LibraryRegistryResponse,
    LibrarySnapshot,
    SegmentListResponse,
    SegmentVersion,
)

if TYPE_CHECKING:
    from fichero_server.api.routes.document.segments import (
        SegmentDetailResponse,
        SegmentReferenceResponse,
    )

# https, not http (#4468): the engine MANDATES TLS on TCP (engine_manager
# refuses to start without certs), so an http default could never work
# against the engine we ship — a default that cannot work is a trap, and
# Daniel's standing transport rule is fail-closed loopback/HTTPS.
DEFAULT_BASE_URL = "https://127.0.0.1:8765"
SPLIT_CHAPTERS_WORKFLOW_NAME = "Split Chapters"
TRANSLATE_WORKFLOW_NAME = "Translate"

# Matches fichero/api/auth.py::_token_file_path — the engine owns the writer,
# this is the reader.
_TOKEN_PATH = Path.home() / "Library" / "Application Support" / "Fichero" / ".api-key"
# The SANDBOXED app writes the same layout inside its container (#4222 class:
# two engines, two prefixes). The CLI must find the embedded engine's key and
# certs there too, or "Sharing on" still reads as "CLI broken".
_CONTAINER_SUPPORT = (
    Path.home()
    / "Library"
    / "Containers"
    / "app.fichero.fichero"
    / "Data"
    / "Library"
    / "Application Support"
    / "Fichero"
)
_CONTAINER_TOKEN_PATH = _CONTAINER_SUPPORT / ".api-key"
_CLI_SESSION_PATH = _TOKEN_PATH.with_name("cli-session.json")


def _is_loopback_base_url(base_url: str | None) -> bool | None:
    if not base_url:
        return None
    host = urlparse(base_url).hostname
    if not host:
        return None
    if host in {"localhost", "::1", "test", "testserver", "testclient"}:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class FicheroError(RuntimeError):
    """The backend was unreachable or returned a non-2xx response.

    ``status_code`` is the HTTP status when the failure came from a response;
    ``None`` for transport errors (connection refused, DNS, etc.). Callers that
    want to differentiate "not ready yet" (404) from "real error" should check
    this rather than parsing the message string.
    """

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class CloudRefusedError(FicheroError):
    """A run was refused by a cloud rule (a cap, or the images switch) and the engine served the typed refusal, so a caller can
    print its words and the way through (`cloud_refusal.words`). `refusal` is the engine's `detail.refusal`."""

    def __init__(self, message: str, refusal: dict, *, status_code: int = 400, detail: Any = None) -> None:
        super().__init__(message, status_code=status_code)
        self.refusal = refusal
        self.detail = detail  # the 400's whole `detail` (`{message, refusal}`), for a caller that passes it on (the MCP)


def _cloud_refusal_of(response: Any) -> dict | None:
    """The typed refusal a 400 carries (`detail.refusal`), else None."""
    try:
        detail = response.json().get("detail")
    except (ValueError, AttributeError):
        return None
    refusal = detail.get("refusal") if isinstance(detail, dict) else None
    return refusal if isinstance(refusal, dict) else None


def engine_key(base_url: str | None, uds_path: str | None) -> str:
    """Which engine a session belongs to: the Unix socket the CLI dials, else the engine's base URL (#5757)."""
    if uds_path:
        return f"uds:{uds_path}"
    return (base_url or "").rstrip("/").lower()


def _session_for(sessions: dict[str, Any], user: str, engine: str | None) -> dict[str, Any]:
    """The session of `user` made on `engine`, else one made before sessions were keyed by engine (it carries no
    engine and keeps working until the next login stamps one). A session made on another engine is never returned."""
    if engine:
        stamped = sessions.get(f"{user}@{engine}")
        if isinstance(stamped, dict):
            return stamped
    plain = sessions.get(user)
    if isinstance(plain, dict) and not plain.get("engine"):
        return plain
    return {}


def _drop_unstamped_session(token: str) -> None:
    """An engine refused a session saved before sessions were keyed by engine: forget it, so no other engine is
    offered it either (review 76). A session stamped with its engine is left alone."""
    try:
        if (_CLI_SESSION_PATH.stat().st_mode & 0o777) != 0o600:
            return
        payload = json.loads(_CLI_SESSION_PATH.read_text(encoding="utf-8"))
        sessions = payload.get("sessions")
        stale = [k for k, v in sessions.items()
                 if isinstance(v, dict) and not v.get("engine") and v.get("session_token") == token]
        if not stale:
            return
        for key in stale:
            del sessions[key]
        _CLI_SESSION_PATH.write_text(json.dumps(payload), encoding="utf-8")
    except (OSError, ValueError, AttributeError):
        return


def _read_cli_session_payload(as_user: str | None = None, engine: str | None = None) -> dict[str, Any]:
    """Read the selected CLI session payload from disk, if present, as made on `engine` when it is named."""
    try:
        if (_CLI_SESSION_PATH.stat().st_mode & 0o777) != 0o600:
            return {}
        payload = json.loads(_CLI_SESSION_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, AttributeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    if "session_token" in payload:
        return payload
    sessions = payload.get("sessions")
    if not isinstance(sessions, dict) or not sessions:
        return {}
    selected_user = (as_user or payload.get("current_user") or "").strip()
    if selected_user:
        return _session_for(sessions, selected_user, engine)
    first_session = next(iter(sessions.values()), {})
    return first_session if isinstance(first_session, dict) else {}


def _read_token(
    base_url: str | None = None,
    as_user: str | None = None,
    prefer_container: bool = False,
    refused: frozenset[str] = frozenset(),
    engine: str | None = None,
) -> str | None:
    """The credential to send. Loopback or the app socket: a person's session, the owner's own key, and only then
    the device this CLI was paired as (`fichero devices pair`). A remote host: session, then the device paired with
    that host, before anything this Mac's own key could add (reviews 583, 585)."""
    from fichero_cli.pairing import device_token

    if not as_user and _is_loopback_base_url(base_url) is False:
        # A REMOTE host: a person's session, then the device paired with it, and only then the old fallbacks. This
        # Mac's own key (FICHERO_API_KEY) is the owner's on THIS engine: it never outranks the host's own device
        # (review 585).
        env = os.environ.get("FICHERO_SESSION_TOKEN")
        session = _read_cli_session_payload(engine=engine).get("session_token")
        for candidate in (env, session, device_token(engine)):
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
    token = _read_token_without_device(base_url, as_user, prefer_container, refused, engine)
    if token or as_user:
        return token
    return device_token(engine)


def _read_token_without_device(
    base_url: str | None = None,
    as_user: str | None = None,
    prefer_container: bool = False,
    refused: frozenset[str] = frozenset(),
    engine: str | None = None,
) -> str | None:
    """Read the selected auth token, scoped to the actual backend host."""
    # An explicitly selected account must never fall back to the loopback
    # bootstrap credential: that would attribute an agent MCP action to owner.
    if as_user:
        payload = _read_cli_session_payload(as_user=as_user, engine=engine)
        token = payload.get("session_token")
        return token.strip() if isinstance(token, str) and token.strip() else None

    env = os.environ.get("FICHERO_SESSION_TOKEN")
    if env:
        return env.strip()

    loopback = _is_loopback_base_url(base_url)
    if loopback is False:
        payload = _read_cli_session_payload(as_user=as_user, engine=engine)
        token = payload.get("session_token")
        if isinstance(token, str) and token.strip():
            return token.strip()
        env = os.environ.get("FICHERO_API_KEY")
        if env:
            return env.strip()
        return None

    if loopback is None:
        payload = _read_cli_session_payload(as_user=as_user, engine=engine)
        token = payload.get("session_token")
        if isinstance(token, str) and token.strip():
            return token.strip()

    env = os.environ.get("FICHERO_API_KEY")
    if env:
        return env.strip()

    # Two key files can exist: the plain path (start_fichero_server engines) and the
    # app container (the sandboxed embedded engine — its Path.home() maps
    # there). Whichever engine is alive wrote ITS file last, so on loopback
    # the NEWEST file is the live credential; a stale sibling shadowing the
    # fresh one produced 401s against a healthy engine, twice, live
    # (2026-08-27). The socket path pins the container outright.
    if prefer_container:
        paths = (_CONTAINER_TOKEN_PATH, _TOKEN_PATH)
    else:
        paths = tuple(
            sorted(
                (_TOKEN_PATH, _CONTAINER_TOKEN_PATH),
                key=lambda p: p.stat().st_mtime if p.exists() else 0.0,
                reverse=True,
            )
        )
    for path in paths:
        try:
            token = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        # A key this engine already refused is the other engine's (#5419): never offer it again.
        if token and token not in refused:
            return token
    return None



def _key_file_keys() -> list[str]:
    """The distinct keys the two key files hold (plain path, app container)."""
    keys: list[str] = []
    for path in (_TOKEN_PATH, _CONTAINER_TOKEN_PATH):
        try:
            key = path.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if key and key not in keys:
            keys.append(key)
    return keys


def _connect_error(base_url: str, exc: httpx.ConnectError) -> "FicheroError":
    """Say what actually failed: TLS trust and connection-refused are different
    diagnoses (#4468). Reporting a certificate failure as "is the engine
    running?" sends the caller to check a process that is up.
    """
    text = f"{exc} {exc.__cause__ or ''}".lower()
    if "certificate" in text or "ssl" in text or "tls" in text:
        if _is_loopback_base_url(base_url) is False:
            # A pinned remote host whose certificate expired passes the pin (same key) and fails here (review 587).
            return FicheroError(
                f"{base_url} presented a certificate the system refused (expired or replaced). If this device was "
                "paired with it, ask the host for a new pairing link and run `fichero devices pair --link-file …` again."
            )
        return FicheroError(
            f"TLS certificate verification failed for {base_url}. The engine is "
            "likely RUNNING; its loopback certificate is self-signed. Trust it "
            "by pointing SSL_CERT_FILE at the engine's server.crt (under "
            "~/Library/Application Support/Fichero/Remote Access/<host-port-...>/)."
        )
    return FicheroError(
        f"Cannot connect to the Fichero backend at {base_url}. Is the engine running?"
    )


def _clean(params: dict[str, Any] | None) -> dict[str, Any] | None:
    """Drop None-valued entries so optional query params are simply omitted."""
    if not params:
        return None
    cleaned = {k: v for k, v in params.items() if v is not None}
    return cleaned or None


def _expect_list(raw: Any, path: str) -> list[Any]:
    """Unwrap a list endpoint's ``{items, count}`` envelope to its items.

    Every list endpoint returns the standardized envelope (#1075/#1149), so
    the single uniform rule for the CLI is "take ``.items``". A bare list is
    still accepted for any endpoint not yet migrated, so this stays correct
    mid-sweep.

    The guard keeps wrong-shape responses loud rather than silent: without it,
    ``raw or []`` would swallow ``None`` (204 / empty body) as "zero results"
    and treat ``{"error": ...}`` as a dict to iterate.
    """
    if isinstance(raw, dict) and isinstance(raw.get("items"), list):
        return raw["items"]
    if not isinstance(raw, list):
        raise FicheroError(
            f"GET {path} returned {type(raw).__name__}, expected a "
            "{items, count} envelope or a list"
        )
    return raw


def _loopback_trust(base_url: str) -> ssl.SSLContext:
    """Trust anchors for a LOOPBACK https engine: the engine's OWN certs.

    The engine (fichero_server.security.remote_access_tls) writes its
    self-signed identity under
    ``~/Library/Application Support/Fichero/Remote Access/<host>-<port>-<hash>/server.crt``
    — the same location for embedded and hand-started engines (the hash
    varies with the URL + alt-host set, so we anchor EVERY cert this machine
    has generated for this host:port rather than recomputing one hash).

    FAIL CLOSED (#4468): if no material exists, raise naming the path
    searched — never fall back to unverified. ``verify=False`` is not
    acceptable anywhere, including "just for localhost": loopback is where
    the owner credential lives.
    """
    from fichero_server.security.remote_access_tls import DEFAULT_STORAGE_ROOT

    parsed = urlparse(base_url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 8765
    safe_host = re.sub(r"[^A-Za-z0-9._-]+", "_", host).strip("._-") or "host"
    pattern = f"{safe_host}-{port}-*"
    # Anchor certs from BOTH the plain user path (start_fichero_server.sh engines)
    # and the app container (the sandboxed app's embedded engine) — trust
    # anchors only, so anchoring both is safe. A Sharing identity is filed
    # under the PUBLIC hostname (macbook-pro-m1.local-8765-…) but carries
    # loopback SANs and is served on 127.0.0.1 — so for a loopback dial,
    # anchor every identity this machine minted for the port; hostname
    # verification still decides which one actually matches.
    roots = (DEFAULT_STORAGE_ROOT, _CONTAINER_SUPPORT / "Remote Access")
    patterns = [pattern]
    if _is_loopback_base_url(base_url):
        patterns.append(f"*-{port}-*")
    certs = sorted(
        {
            cert
            for root in roots
            for pat in patterns
            for cert in root.glob(f"{pat}/server.crt")
        }
    )
    if not certs:
        raise FicheroError(
            f"No engine TLS material found for {host}:{port} — looked for "
            f"{DEFAULT_STORAGE_ROOT / pattern}/server.crt. The engine writes "
            "this the first time it starts with TLS (start_fichero_server.sh, the "
            "app, or `fichero engine start`); start it once on this machine. "
            "Refusing to connect unverified."
        )
    # ONE anchor, chosen by what the engine actually serves. Loading every
    # candidate into a single store broke live (2026-08-27): the identities
    # share a SUBJECT name, OpenSSL's subject-hash lookup picked the wrong
    # same-subject anchor, and verification failed against material that WAS
    # trusted. So: read the served leaf without trusting anything, match it
    # byte-for-byte to a candidate file, and build a context that trusts
    # exactly that file. No match = fail closed, as always.
    try:
        served = ssl.get_server_certificate((host, port), timeout=5)
    except OSError as exc:
        raise FicheroError(
            f"Could not read the engine's certificate from {host}:{port}: {exc}"
        ) from exc
    served_der = ssl.PEM_cert_to_DER_cert(served)
    for cert in certs:
        try:
            if ssl.PEM_cert_to_DER_cert(cert.read_text(encoding="utf-8")) == served_der:
                return ssl.create_default_context(cafile=str(cert))
        except (OSError, ssl.SSLError, ValueError):
            continue  # a corrupt candidate must not block the valid ones
    raise FicheroError(
        f"The engine at {host}:{port} serves a certificate that matches none "
        f"of this machine's generated identities ({len(certs)} candidate(s) "
        "under Remote Access). Refusing to connect unverified."
    )


def _app_socket_to_dial(base_url: str, *, base_url_was_explicit: bool) -> str | None:
    """The app engine's Unix socket, when dialing it is the right default.

    Explicit choices always win: a caller-passed base URL, FICHERO_API_URL,
    or FICHERO_UDS=0 mean "never touch the socket"; FICHERO_UDS=<path> means
    "always this socket". Otherwise: default base URL + nothing accepting on
    8765 + the sandboxed app's socket file present → dial the socket.
    """
    forced = (os.environ.get("FICHERO_UDS") or "").strip()
    if forced == "0":
        return None
    if forced:
        return forced
    if base_url_was_explicit or os.environ.get("FICHERO_API_URL"):
        return None
    candidate = Path.home() / "Library" / "Containers" / "app.fichero.fichero" / "Data" / "tmp" / "fichero.sock"
    if len(str(candidate).encode()) > 104:  # same rule as EngineConfig.udsSocketPath
        fallback_dir = Path(f"/tmp/fichero-{os.getuid()}")
        try:
            info = fallback_dir.lstat()
        except OSError:
            return None
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            return None  # not our private 0700 directory: never dial a socket another user could have made
        candidate = fallback_dir / "fichero.sock"
    if not candidate.is_socket():
        return None
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.settimeout(0.3)
    try:
        if probe.connect_ex(("127.0.0.1", 8765)) == 0:
            return None  # a TCP engine answers; keep the normal path
    finally:
        probe.close()
    return str(candidate)


def _yolo_dataset_file(label_path: Path) -> Path | None:
    """Where a YOLO dataset keeps its class names, in the order the engine looks
    (`formats.yolo.class_names_beside`): `classes.txt` beside the labels, else a `data.yaml`
    in their folder or one of the two above it."""
    here = label_path.parent
    if (here / "classes.txt").is_file():
        return here / "classes.txt"
    for folder in (here, here.parent, here.parent.parent):
        if (folder / "data.yaml").is_file():
            return folder / "data.yaml"
    return None


class _OpenedWhileRead:
    """One file of a multipart upload, open only while httpx reads it into the request (#4579), so a folder of
    more files than the process may hold open can be sent. httpx asks a part its length with ``tell`` and
    ``seek`` to the end, answered here from the file's size without opening it, then rewinds and reads to the end."""

    def __init__(self, path: Path):
        self._path = path
        try:
            self._size = path.stat().st_size
        except OSError as exc:
            raise FicheroError(f"cannot read {path} for upload: {exc}") from exc
        self._handle: Any = None

    def tell(self) -> int:
        return self._handle.tell() if self._handle is not None else 0

    def seek(self, offset: int, whence: int = 0) -> int:
        if offset != 0 or whence not in (0, 2):
            raise OSError(f"an upload part is only rewound or measured, not sought to {offset} from {whence}")
        if whence == 2:
            return self._size
        self.close()
        return 0

    def read(self, size: int = -1) -> bytes:
        if self._handle is None:
            try:
                self._handle = self._path.open("rb")
            except OSError as exc:
                raise FicheroError(f"cannot open {self._path} for upload: {exc}") from exc
        chunk = self._handle.read(size)
        if not chunk:
            self.close()
        return chunk

    def close(self) -> None:
        if self._handle is not None:
            self._handle.close()
            self._handle = None


class FicheroClient:
    """Synchronous HTTP client for the Fichero backend.

    Pass ``transport`` (an ``httpx.MockTransport``) in tests to exercise request
    construction without a live backend.
    """

    def __init__(
        self,
        base_url: str | None = None,
        library_path: str | None = None,
        token: str | None = None,
        as_user: str | None = None,
        timeout: float = 60.0,
        transport: httpx.BaseTransport | None = None,
        client_name: str | None = None,
    ) -> None:
        self.base_url = (
            base_url or os.environ.get("FICHERO_API_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        # The app's Unix socket IS the loopback-owner path: resolve it before
        # token discovery so the key-file credential applies to it.
        self._uds_path: str | None = None
        if transport is None:
            self._uds_path = _app_socket_to_dial(
                self.base_url, base_url_was_explicit=base_url is not None
            )
        # Which engine this client dials: a stored session is only sent to the engine it was made on (#5757).
        self.engine_key = engine_key(self.base_url, self._uds_path)
        # token="" is honoured (explicit "no token"); token=None means discover
        # from disk on demand so the client can survive startup ordering races.
        self._discover_token = token is None
        self._refused: set[str] = set()
        self._key_file_chosen = False
        self._as_user = as_user.strip() if isinstance(as_user, str) and as_user.strip() else None
        self.token = token if token is not None else _read_token(
            base_url=DEFAULT_BASE_URL if self._uds_path else self.base_url,
            as_user=self._as_user,
            prefer_container=self._uds_path is not None,
            engine=self.engine_key,
        )
        # library_path="" is honoured (explicit "no library"); library_path=None
        # means discover from the environment on demand so a late-bound window
        # can still recover without reconstructing the client.
        self._discover_library_path = library_path is None
        # `is not None`, not `or`: `""` is falsy, and `or` turned the explicit
        # "no library" back into the environment's library (#5136).
        self.library_path = (
            library_path
            if library_path is not None
            else os.environ.get("FICHERO_LIBRARY_PATH")
        )
        # Which client surface is speaking (e.g. "fichero-cli", "fichero-mcp").
        # Sent as X-Fichero-Client and recorded on ActionAudit rows so an audit
        # entry says WHICH surface used a credential, not just whose credential
        # it was (#4469). Attribution metadata only — never used for authz.
        self.client_name = client_name
        # Trust (#4468): explicit test transports skip TLS entirely; an
        # explicit SSL_CERT_FILE keeps httpx's default behaviour (it honours
        # that env); a LOOPBACK https URL anchors the engine's own generated
        # cert(s), failing closed if none exist. Remote https keeps default
        # verification for now — the SPKI-pin trust path for remote CLI use
        # needs a pin store the CLI does not have yet (#4468, reported).
        verify: Any = True
        # The running APP's engine serves a private Unix socket (UDS-only
        # unless Sharing is on). When the caller uses the DEFAULT base URL,
        # nothing answers 8765, and the app's socket exists, dial the socket —
        # the engine trusts it as loopback-owner via the transport marker, so
        # `fichero health` works against the running app with zero setup
        # (Daniel, 2026-08-27: "the point is the CLI and MCP working").
        # FICHERO_UDS=path forces the socket; FICHERO_UDS=0 disables the probe.
        # A UDS connection is a local socket with NO TLS, so it must bypass the
        # loopback-cert trust below entirely: reading a cert from :8765 fails
        # (connection refused) when the engine is UDS-only, which used to abort
        # every CLI call the moment FICHERO_UDS was set.
        if transport is None and self._uds_path:
            transport = httpx.HTTPTransport(uds=self._uds_path)
            self.base_url = "http://fichero-app"
        elif transport is None and self.base_url.startswith("https://"):
            if not os.environ.get("SSL_CERT_FILE") and _is_loopback_base_url(
                self.base_url
            ):
                verify = _loopback_trust(self.base_url)
            elif not _is_loopback_base_url(self.base_url):
                from fichero_cli.pairing import pinned_context

                verify = pinned_context(self.base_url) or verify  # a host paired by its pin is trusted by it
        elif transport is None and self.base_url.startswith("http://"):
            # Never plain HTTP (`connection.cli-transport-fails-closed`, #7681): the key or session token would
            # cross to a host nobody verified. The server's TCP listener is TLS-only, so nothing is lost.
            raise FicheroError(
                f"Refusing {self.base_url}: plain HTTP is neither encrypted nor verified. Use its https:// "
                "address (`fichero pair` trusts a host by its link), or the app's socket on this Mac."
            )
        self._client = httpx.Client(
            base_url=self.base_url, timeout=timeout, transport=transport,
            verify=verify,
        )

    # -- lifecycle ---------------------------------------------------------
    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> FicheroClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    # -- core --------------------------------------------------------------
    def _refresh_auth_context(self, *, refused: bool = False) -> bool:
        """Refresh lazily discovered auth headers from their live sources.

        The shared-secret token is written by the engine at startup and the
        library path may not be available until the active document/window has
        finished restoring. A client that snapshots either value too early can
        emit a burst of unauthenticated requests during startup and then work
        moments later. Re-reading the live sources keeps the first protected
        request from being permanently stale.
        """
        changed = False
        if self._discover_token and not self._key_file_chosen:
            self._key_file_chosen = True
            self._keep_the_dialed_engines_key()
        if self._discover_token:
            if refused and self.token:
                self._refused.add(self.token)
                _drop_unstamped_session(self.token)
            refreshed = _read_token(
                base_url=self.base_url, as_user=self._as_user, refused=frozenset(self._refused),
                engine=self.engine_key,
            )
            if refreshed and refreshed != self.token:
                self.token = refreshed
                changed = True
        if self._discover_library_path:
            refreshed_path = os.environ.get("FICHERO_LIBRARY_PATH")
            if refreshed_path and refreshed_path != self.library_path:
                self.library_path = refreshed_path
                changed = True
        return changed

    def _keep_the_dialed_engines_key(self) -> None:
        """Two key files on this Mac are two engines' keys: ask the dialed engine which is its own (#5419).

        `GET /api/health?nonce=` answers HMAC(the engine's key, nonce) without a credential. The key that makes the
        same proof is this engine's; the other is marked refused, so it is never sent here. No answer, or a proof
        neither key makes, changes nothing: the newest file is tried and a 401 moves on to the other, as before."""
        keys = _key_file_keys()
        if len(keys) < 2 or self.token not in keys:
            return
        nonce = secrets.token_hex(16)
        try:
            proof = self._client.get("/api/health", params={"nonce": nonce}, timeout=5.0).json().get("server_proof")
        except (httpx.HTTPError, ValueError, AttributeError):
            return
        if not isinstance(proof, str):
            return
        for key in keys:
            if hmac.compare_digest(hmac.new(key.encode(), nonce.encode(), hashlib.sha256).hexdigest(), proof):
                self._refused.update(other for other in keys if other != key)
                self.token = key

    def _headers(self) -> dict[str, str]:
        self._refresh_auth_context()
        headers: dict[str, str] = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self.library_path:
            headers["X-Fichero-Library-Path"] = quote(self.library_path, safe="/")
        if self.client_name:
            headers["X-Fichero-Client"] = self.client_name
        return headers

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: Any = None,
        files: Any = None,
        timeout: float | None = None,
    ) -> Any:
        """Issue a request and return parsed JSON (or None for empty responses).

        ``timeout`` overrides the client's default for this one request (a call that asks the
        engine to work longer must also wait longer, #5388).

        Raises FicheroError on connection failure or any non-2xx status.
        """
        self._refresh_auth_context()
        try:
            response = self._client.request(
                method,
                path,
                params=_clean(params),
                json=json,
                files=files,
                headers=self._headers(),
                **({"timeout": timeout} if timeout is not None else {}),
            )
        except httpx.ConnectError as exc:
            raise _connect_error(self.base_url, exc) from exc
        except httpx.RemoteProtocolError as exc:
            # A pooled keep-alive connection the server already closed (uvicorn
            # expires idle connections after ~5s; a blocked engine loop expires
            # them mid-poll too) surfaces as "Server disconnected without
            # sending a response". The request never reached a handler, so a
            # GET is safe to retry ONCE on a fresh connection. Non-GETs are
            # not retried: the disconnect is ambiguous about whether the write
            # was processed. Found live 2026-09-03: every `workflow run --wait`
            # poll against a busy engine died here and reported cli_error for
            # runs that actually completed.
            if method.upper() != "GET":
                raise FicheroError(f"{method} {path} failed: {exc}") from exc
            try:
                response = self._client.request(
                    method,
                    path,
                    params=_clean(params),
                    json=json,
                    files=files,
                    headers=self._headers(),
                )
            except httpx.ConnectError as retry_exc:
                raise _connect_error(self.base_url, retry_exc) from retry_exc
            except httpx.HTTPError as retry_exc:
                raise FicheroError(
                    f"{method} {path} failed after retrying a dropped "
                    f"keep-alive connection: {retry_exc}"
                ) from retry_exc
        except httpx.HTTPError as exc:
            raise FicheroError(f"{method} {path} failed: {exc}") from exc

        if response.status_code in {401, 403} and self._refresh_auth_context(refused=response.status_code == 401):
            try:
                response = self._client.request(
                    method,
                    path,
                    params=_clean(params),
                    json=json,
                    files=files,
                    headers=self._headers(),
                )
            except httpx.ConnectError as exc:
                raise _connect_error(self.base_url, exc) from exc
            except httpx.HTTPError as exc:
                raise FicheroError(f"{method} {path} failed: {exc}") from exc

        if response.status_code == 401 and not self.token and not self._uds_path and _is_loopback_base_url(self.base_url) is False:
            # This Mac's own app key is never sent to another host (review 585): say how to get a credential.
            raise FicheroError(
                f"{self.base_url} asked who this is, and this CLI holds no credential for it. Pair first: "
                "`fichero devices pair --link-file <file holding the host's pairing link>`.",
                status_code=401,
            )
        if response.status_code == 400:
            refusal = _cloud_refusal_of(response)
            if refusal is not None:
                raise CloudRefusedError(refusal.get("words") or "A cloud rule refused this call.", refusal,
                                        detail=response.json().get("detail"))
        if response.status_code >= 400:
            raise FicheroError(
                f"{method} {path} -> {response.status_code}: {response.text}",
                status_code=response.status_code,
            )
        if response.status_code == 204 or not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            content_type = response.headers.get("content-type", "")
            if content_type.startswith("text/"):
                return response.text
            return {
                "content_type": content_type or "application/octet-stream",
                "bytes": len(response.content),
            }

    def get_bytes(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> bytes:
        """GET raw response bytes (for binary payloads like sync objects).

        Same auth headers and 401/403-refresh retry as :meth:`request`, but
        returns the body verbatim instead of parsing JSON — the caller is
        fetching a file, not a document. Non-2xx raises :class:`FicheroError`.
        """
        self._refresh_auth_context()
        try:
            response = self._client.request("GET", path, params=_clean(params), headers=self._headers())
        except httpx.ConnectError as exc:
            raise _connect_error(self.base_url, exc) from exc
        except httpx.HTTPError as exc:
            raise FicheroError(f"GET {path} failed: {exc}") from exc
        if response.status_code in {401, 403} and self._refresh_auth_context(refused=response.status_code == 401):
            response = self._client.request("GET", path, params=_clean(params), headers=self._headers())
        if response.status_code >= 400:
            raise FicheroError(
                f"GET {path} -> {response.status_code}: {response.text}",
                status_code=response.status_code,
            )
        return response.content

    def request_stream(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> Iterator[str]:
        """Issue a request and yield its SSE/text lines as they arrive.

        A live stream never ends, so collecting it first printed nothing, ever (#5321).
        """
        self._refresh_auth_context()
        try:
            with self._client.stream(
                method,
                path,
                params=_clean(params),
                headers=self._headers(),
            ) as response:
                if response.status_code >= 400:
                    raise FicheroError(
                        f"{method} {path} -> {response.status_code}: {response.text}",
                        status_code=response.status_code,
                    )
                yield from (line for line in response.iter_lines() if line)
        except httpx.ConnectError as exc:
            raise _connect_error(self.base_url, exc) from exc
        except httpx.HTTPError as exc:
            raise FicheroError(f"{method} {path} failed: {exc}") from exc

    # -- health ------------------------------------------------------------
    def health(self) -> Any:
        return self.request("GET", "/api/health")

    # -- devices -----------------------------------------------------------
    def list_devices(self) -> Any:
        return self.request("GET", "/api/pair/devices")

    def revoke_device(self, device_id: str) -> Any:
        return self.request("POST", f"/api/pair/devices/{device_id}/revoke")

    def sharing_state(self) -> Any:
        """The host's sharing state: its addresses, the tailnet forward, Multi-user (`sharing.state-names-every-address`)."""
        return self.request("GET", "/api/pair/sharing")

    def pair_addresses(self) -> Any:
        """Every address the host can be reached at, in the order to try (`sharing.address-choice`)."""
        return self.request("GET", "/api/pair/addresses")

    def create_pairing_code(self) -> Any:
        """Mint one short-lived pairing code on this host (the owner over the engine's socket). Never logged."""
        return self.request("POST", "/api/pair/code", json={})

    # -- notes -------------------------------------------------------------
    def create_note(
        self,
        *,
        title: str | None = None,
        body: str = "",
        kind: str | NoteKind = NoteKind.zettel,
        tags: list[str] | None = None,
        linked_note_ids: list[str] | None = None,
        linked_entity_ids: list[str] | None = None,
        linked_claim_ids: list[str] | None = None,
        linked_document_ids: list[str] | None = None,
        page_id: str | None = None,
        folder_id: str | None = None,
        address: str | None = None,
        parent_address: str | None = None,
    ) -> Note:
        """Create a Zettelkasten note."""
        payload = {
            "title": title,
            "body": body,
            "kind": kind.value if isinstance(kind, NoteKind) else kind,
            "tags": tags or [],
            "linked_note_ids": linked_note_ids or [],
            "linked_entity_ids": linked_entity_ids or [],
            "linked_claim_ids": linked_claim_ids or [],
            "linked_document_ids": linked_document_ids or [],
            "address": address,
            "parent_address": parent_address,
        }
        if page_id is not None:
            payload["page_id"] = page_id
        if folder_id is not None:
            payload["folder_id"] = folder_id
        raw = self.request(
            "POST",
            "/api/notes",
            json=payload,
        )
        return Note.model_validate(raw)

    def list_notes(
        self,
        *,
        kind: str | NoteKind | None = None,
        tag: str | None = None,
        linked_entity_id: str | None = None,
        linked_claim_id: str | None = None,
        linked_document_id: str | None = None,
        page_id: str | None = None,
        folder_id: str | None = None,
        query: str | None = None,
    ) -> list[Note]:
        """List Zettelkasten notes, optionally filtered."""
        params = {
            "kind": kind.value if isinstance(kind, NoteKind) else kind,
            "tag": tag,
            "linked_entity_id": linked_entity_id,
            "linked_claim_id": linked_claim_id,
            "linked_document_id": linked_document_id,
            "q": query,
        }
        if page_id is not None:
            params["page_id"] = page_id
        if folder_id is not None:
            params["folder_id"] = folder_id
        raw = self.request(
            "GET",
            "/api/notes",
            params=params,
        )
        return [Note.model_validate(item) for item in _expect_list(raw, "/api/notes")]

    def get_note(self, note_id: str) -> Note:
        """Fetch a Zettelkasten note by ID."""
        raw = self.request("GET", f"/api/notes/{note_id}")
        return Note.model_validate(raw)

    # -- library bootstrap ------------------------------------------------
    def create_library(self, path: str) -> LibraryCreateResponse:
        """Create a fresh ``.fichero`` package and initialize its tables.

        The library-create endpoint does NOT require an
        ``X-Fichero-Library-Path`` header — the path goes in the body —
        so this works before any library exists.
        """
        raw = self.request("POST", "/api/library", json={"path": path})
        return LibraryCreateResponse.model_validate(raw)

    def create_library_snapshot(
        self,
        path: str,
        *,
        reason: str = "",
        initiator: str = "user",
    ) -> LibrarySnapshot:
        """Create a database/vector snapshot for a library package."""
        raw = self.request(
            "POST",
            "/api/storage/snapshots",
            params={
                "library_path": path,
                "reason": reason,
                "initiator": initiator,
            },
        )
        return LibrarySnapshot.model_validate(raw)

    def list_library_snapshots(
        self,
        *,
        library_name: str | None = None,
        include_expired: bool = False,
    ) -> dict[str, Any]:
        """List library snapshots from the backend."""
        return self.request(
            "GET",
            "/api/storage/snapshots",
            params={
                "library_name": library_name,
                "include_expired": include_expired,
            },
        )

    def restore_library_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        """Restore a database/vector snapshot into its library package."""
        return self.request("POST", f"/api/storage/snapshots/{snapshot_id}/restore")

    # -- documents ---------------------------------------------------------
    def list_documents(
        self,
        *,
        parent_id: str | None = None,
        doc_type: str | None = None,
        file_type: str | None = None,
        status: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Document]:
        raw = self.request(
            "GET",
            "/api/documents",
            params={
                "parent_id": parent_id,
                "doc_type": doc_type,
                "file_type": file_type,
                "status": status,
                "limit": limit,
                "offset": offset,
            },
        )
        # Extract items from envelope format
        items = raw.get("items", raw) if isinstance(raw, dict) else raw
        return [Document.model_validate(d) for d in _expect_list(items, "/api/documents")]

    def get_document(self, doc_id: str) -> Document:
        return Document.model_validate(
            self.request("GET", f"/api/documents/{doc_id}")
        )

    def restore_document(self, doc_id: str) -> None:
        """Restore a soft-deleted document subtree (POST …/restore, 204)."""
        self.request("POST", f"/api/documents/{doc_id}/restore")

    def document_inspector(self, doc_id: str) -> DocumentInspectorResponse:
        """Aggregate view of a document's entities, claims, and artifacts."""
        return DocumentInspectorResponse.model_validate(
            self.request("GET", f"/api/documents/{doc_id}/inspector")
        )

    def document_knowledge_graph(
        self, doc_id: str, *, include_descendants: bool = True
    ) -> DocumentKnowledgeGraphResponse:
        """Canonical KG grouping for a document — deduped, merge-resolved (#1068).

        Includes every descendant document by default; pass ``include_descendants=False``
        for the document alone (#5065; replaces the old ``include_children``).
        """
        return DocumentKnowledgeGraphResponse.model_validate(
            self.request(
                "GET",
                f"/api/documents/{doc_id}/knowledge-graph",
                params={"include_descendants": include_descendants},
            )
        )

    EXPORT_FORMATS = (
        "parquet",
        "jsonl",
        "markdown-folder",
        "word",
        "excel",
        "eleventy-site",
    )

    def export_library(self, export_format: str, output_path: str) -> Any:
        """Run a server-side library export (#4471).

        Thin wrapper over ``POST /api/export/{format}`` — the ONE export
        implementation (the server's ``iter_export_records()`` stream); the
        CLI adds no second path. All formats take ``output_path``.
        """
        if export_format not in self.EXPORT_FORMATS:
            raise FicheroError(
                f"Unknown export format {export_format!r}; supported: "
                + ", ".join(self.EXPORT_FORMATS)
            )
        return self.request(
            "POST",
            f"/api/export/{export_format}",
            json={"output_path": output_path},
        )

    def list_formats(self) -> Any:
        """The interchange formats this build reads and writes (`GET /api/formats`)."""
        return self.request("GET", "/api/formats")

    def export_page(
        self,
        doc_id: str,
        export_format: str,
        *,
        pass_id: str | None = None,
        order_id: str | None = None,
        reading_kind: str | None = None,
    ) -> Any:
        """One page as PAGE XML, ALTO or TEI, with its choices and loss report
        (`GET /api/documents/{id}/export/{format}`, `source.format.everywhere`).

        Thin: the server validates the file and states the pass, order and reading kind
        it used; this adds no second export path."""
        return self.request(
            "GET",
            f"/api/documents/{doc_id}/export/{export_format}",
            params={"pass_id": pass_id, "order_id": order_id, "reading_kind": reading_kind},
        )

    def import_page(
        self,
        doc_id: str,
        path: str | Path,
        *,
        import_format: str | None = None,
        name: str | None = None,
    ) -> Any:
        """A PAGE XML, ALTO, hOCR, TEI or YOLO file as a new pass on one page
        (`POST /api/documents/{id}/import`, `source.format.everywhere`).

        Not `import_file`, which puts a NEW DOCUMENT in the library. This adds a
        pass to a document that is already there, which is a different act: the
        page exists and somebody else's transcription of it is arriving.

        Thin, like `export_page`: the recognising, the repairing and the refusing
        all happen once in the engine, and no second import path lives here.
        """
        file_path = Path(path).expanduser()
        files: dict[str, Any] = {"file": (file_path.name, file_path.read_bytes())}
        dataset = _yolo_dataset_file(file_path) if (
            import_format == "yolo" or (import_format is None and file_path.suffix.lower() == ".txt")
        ) else None
        if dataset is not None:
            # A YOLO file's class numbers mean what its dataset says (#5138): the engine reads
            # the dataset file, so it goes with the labels -- the engine may not share this disk.
            files["dataset"] = (dataset.name, dataset.read_bytes())
        return self.request(
            "POST",
            f"/api/documents/{doc_id}/import",
            params={"format": import_format, "name": name},
            files=files,
        )

    def import_file(self, path: str | Path, parent_id: str | None = None) -> Document:
        """Upload one file to the library: `POST /api/documents/import-batch` with a single `files` part."""
        file_path = Path(path).expanduser()
        with file_path.open("rb") as handle:
            raw = self.request(
                "POST",
                "/api/documents/import-batch",
                params={"parent_id": parent_id},
                files=[("files", (file_path.name, handle, "application/octet-stream"))],
            )
        if raw.get("failed"):
            raise FicheroError(f"{file_path.name}: {next(iter(raw['failed'].values()))}")
        return Document.model_validate(raw["documents"][0])

    def import_folder(
        self, folder: str | Path, files: list[Path], parent_id: str | None = None
    ) -> dict[str, Any]:
        """Upload the files of one folder in one request (#4579): `POST /api/documents/import-batch`, each
        `files` part named by its path inside the folder (`Letters/sub/a.jpg`), so the engine rebuilds the
        folder and imports it as a local folder drop. Returns the engine's answer (`documents`, `folder_id`)."""
        top = Path(folder).expanduser()
        # The folder's own name, also when it was given as `.` or ends in `..`.
        top_name = top.resolve().name
        parts = []
        # ponytail: one request carries the whole folder, so it is bounded by the engine's upload limit; a larger
        # folder needs an upload session the engine does not have yet.
        for file_path in files:
            try:
                # As listed, symlinks not followed: a link in the folder to a file elsewhere is uploaded
                # under the name it has in the folder.
                inside = Path(file_path).expanduser().relative_to(top)
            except ValueError as exc:
                raise FicheroError(f"{file_path} is not inside {top}") from exc
            name = "/".join((top_name, *inside.parts))
            parts.append(("files", (name, _OpenedWhileRead(Path(file_path)), "application/octet-stream")))
        try:
            return self.request(
                "POST", "/api/documents/import-batch", params={"parent_id": parent_id}, files=parts
            )
        finally:
            for _field, (_name, part, _type) in parts:
                part.close()

    # -- workflows ---------------------------------------------------------
    def list_workflows(self) -> list[WorkflowResponse]:
        """List workflows as the API returns them — run eligibility included.

        Parsed as ``WorkflowResponse``, not the storage model ``Workflow``
        (#3804): the storage model has no ``direct_runnable`` field, so Pydantic
        silently dropped the engine's run-eligibility answers and every CLI/MCP
        list offered internal components the engine refuses to run. The
        surfaces read the engine's answer; they never recompute it.
        """
        raw = self.request("GET", "/api/workflows")
        # Extract items from envelope format
        items = raw.get("items", raw) if isinstance(raw, dict) else raw
        return [
            WorkflowResponse.model_validate(w)
            for w in _expect_list(items, "/api/workflows")
        ]

    def run_workflow(
        self,
        workflow_id: str,
        inputs: dict[str, Any] | None = None,
        *,
        force_new: bool = False,
        skip_cache: bool = False,
        provider_override: str | None = None,
        model_override: str | None = None,
        allow_cloud_once: bool = False,
        over_cap_once: bool = False,
    ) -> ExecuteAcceptedResponse:
        body: dict[str, Any] = {
            "workflow_id": workflow_id,
            "inputs": inputs or {},
            "force_new": force_new,
            "skip_cache": skip_cache,
        }
        # Run-level model choice (#797) — the same override the app's Run
        # Workflow menu sends; applied by the runner to LLM-using nodes only.
        if provider_override:
            body["provider_override"] = provider_override
        if model_override:
            body["model_override"] = model_override
        if allow_cloud_once:  # this run only; the engine writes it to no setting (`ai.cloud.one-run-overrides`)
            body["allow_cloud_once"] = True
        if over_cap_once:
            body["over_cap_once"] = True
        return ExecuteAcceptedResponse.model_validate(
            self.request("POST", "/api/workflow-execution/execute", json=body)
        )

    def split_chapters(self, doc_id: str) -> ExecuteAcceptedResponse:
        """Run the built-in Split Chapters workflow on ``doc_id``."""
        workflows = self.list_workflows()
        workflow_id: str | None = None
        for workflow in workflows:
            if (workflow.name or "").lower() == SPLIT_CHAPTERS_WORKFLOW_NAME.lower():
                workflow_id = workflow.id
                break
        if workflow_id is None:
            raise FicheroError(
                "No workflow named 'Split Chapters'. Reinstall default workflows "
                "or run `fichero workflow list` to inspect available workflows."
            )
        return self.run_workflow(workflow_id, {"selected_doc_ids": [doc_id]})

    def translate_document(
        self,
        doc_id: str,
        *,
        target_lang: str = "en",
        source_lang: str = "auto",
    ) -> ExecuteAcceptedResponse:
        """Run the built-in Translate workflow on ``doc_id``."""
        workflows = self.list_workflows()
        workflow_id: str | None = None
        for workflow in workflows:
            if (workflow.name or "").lower() == TRANSLATE_WORKFLOW_NAME.lower():
                workflow_id = workflow.id
                break
        if workflow_id is None:
            raise FicheroError(
                "No workflow named 'Translate'. Reinstall default workflows "
                "or run `fichero workflow list` to inspect available workflows."
            )
        return self.run_workflow(
            workflow_id,
            {
                "selected_doc_ids": [doc_id],
                "source_lang": source_lang,
                "target_lang": target_lang,
                # Back-compat aliases for older translate nodes.
                "source_language": source_lang,
                "target_language": target_lang,
            },
        )

    def ingest_folder(
        self,
        path: str,
        *,
        mode: str = "link",
        recursive: bool = True,
        parent_id: str | None = None,
        extract_text: bool = True,
        auto_embed: bool = False,
    ) -> IngestTaskResponse:
        """Bring a folder in as a folder (#5400), through the route `fichero ingest folder` uses.
        `mode`: link (files stay where they are), copy, or move. Returns a task to poll with
        `ingest_status`."""
        return IngestTaskResponse.model_validate(self.request("POST", "/api/ingest/folder", json={
            "path": path, "mode": mode, "recursive": recursive, "parent_id": parent_id,
            "extract_text": extract_text, "auto_embed": auto_embed,
        }))

    def ingest_status(self, task_id: str) -> IngestTaskStatus:
        """A folder import's progress and its per-file report (failures, files left unpaired)."""
        return IngestTaskStatus.model_validate(
            self.request("GET", f"/api/ingest/status/{quote(task_id, safe='')}")
        )

    def train_kraken(self, request: dict[str, Any]) -> dict[str, Any]:
        """Queue a Kraken training job on Hugging Face Jobs (#5398); see POST /api/training/kraken."""
        return self.request("POST", "/api/training/kraken", json=request)

    def train_vision_lora(self, request: dict[str, Any]) -> dict[str, Any]:
        """Queue a vision-model LoRA training job (#5398); see POST /api/training/vision-lora."""
        return self.request("POST", "/api/training/vision-lora", json=request)

    def train_kraken_here(self, request: dict[str, Any]) -> dict[str, Any]:
        """Queue a Kraken training job on this Mac (#5397); see POST /api/training/kraken/here."""
        return self.request("POST", "/api/training/kraken/here", json=request)

    def training_status(self, job_id: str) -> dict[str, Any]:
        """A training job's phase, Job id, counts, last log lines and landed reader."""
        return self.request("GET", f"/api/training/jobs/{quote(job_id, safe='')}")

    def cancel_training(self, job_id: str) -> dict[str, Any]:
        """Stop a training job; a running one is cancelled on Hugging Face."""
        return self.request("POST", f"/api/training/jobs/{quote(job_id, safe='')}/cancel")

    def background_jobs(self) -> dict[str, Any]:
        """What is working in the background: queued jobs with their reason, and whether Pause
        Background Work is on (#5353)."""
        return self.request("GET", "/api/activity/jobs")

    def pause_background_work(self, paused: bool) -> dict[str, Any]:
        """Pause (or resume) all background work on this Mac; kept across relaunch."""
        return self.request("PUT", "/api/activity/jobs/paused", json={"paused": paused})

    def pause_job(self, job_id: str, paused: bool = True) -> dict[str, Any]:
        """Pause one waiting job, or resume a paused one."""
        return self.request("PUT", f"/api/activity/jobs/{quote(job_id, safe='')}/paused", json={"paused": paused})

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        """Stop one job; the state after the request says if it was running and finishes its item."""
        return self.request("POST", f"/api/activity/jobs/{quote(job_id, safe='')}/cancel")

    def job_bug_report(self, job_id: str) -> dict[str, Any]:
        """A failed run's bug report as the engine builds it: `{title, body, attachments}` (`run.fail.bug-report-route`)."""
        return self.request("POST", f"/api/activity/jobs/{quote(job_id, safe='')}/bug-report")

    def check_run(self, request: dict[str, Any]) -> dict[str, Any]:
        """Queue a check of a layer's proposals by a checker model (#5404); see POST /api/check/runs."""
        return self.request("POST", "/api/check/runs", json=request)

    def check_status(self, job_id: str) -> dict[str, Any]:
        """A check run's counts: confirmed, corrected, rejected, unanswered."""
        return self.request("GET", f"/api/check/runs/{quote(job_id, safe='')}")

    def cancel_check(self, job_id: str) -> dict[str, Any]:
        """Stop a check run before its next proposal; what was checked stays."""
        return self.request("POST", f"/api/check/runs/{quote(job_id, safe='')}/cancel")

    def check_verdicts(self, **query: str) -> dict[str, Any]:
        """Verdicts on a proposal (target_id), of a run (run_id), or of a layer."""
        return self.request("GET", "/api/check/verdicts", params={k: v for k, v in query.items() if v})

    def gather_reasons(self, request: dict[str, Any]) -> dict[str, Any]:
        """Queue a palaeographer's reasons (or review) for each checked line (#4642); see POST /api/training/reasons."""
        return self.request("POST", "/api/training/reasons", json=request)

    def reasons_status(self, job_id: str) -> dict[str, Any]:
        """A reasons job's counts: lines asked about, with reasons, with thinking, unanswered."""
        return self.request("GET", f"/api/training/reasons/{quote(job_id, safe='')}")

    def cancel_reasons(self, job_id: str) -> dict[str, Any]:
        """Stop a reasons job; what was gathered stays in the ledger."""
        return self.request("POST", f"/api/training/reasons/{quote(job_id, safe='')}/cancel")

    def measure_reasons_ab(self, request: dict[str, Any]) -> dict[str, Any]:
        """Queue the reasons A/B on held-out checked pages (#4642); see POST /api/training/reasons-ab."""
        return self.request("POST", "/api/training/reasons-ab", json=request)

    def reasons_ab_status(self, job_id: str) -> dict[str, Any]:
        """The reasons A/B's scores and verdicts."""
        return self.request("GET", f"/api/training/reasons-ab/{quote(job_id, safe='')}")

    def read_at_scale(self, request: dict[str, Any]) -> dict[str, Any]:
        """Queue a reading run on Hugging Face Jobs, many shards as one job (#5398); see POST /api/reading-at-scale."""
        return self.request("POST", "/api/reading-at-scale", json=request)

    def reading_status(self, job_id: str) -> dict[str, Any]:
        """A reading run's shard counts, failed shards with reasons, and what landed."""
        return self.request("GET", f"/api/reading-at-scale/jobs/{quote(job_id, safe='')}")

    def resend_failed_shards(self, job_id: str) -> dict[str, Any]:
        """Send a finished reading run's failed shards again, and only those."""
        return self.request("POST", f"/api/reading-at-scale/jobs/{quote(job_id, safe='')}/resend-failed")

    def cancel_reading(self, job_id: str) -> dict[str, Any]:
        """Stop a reading run; its running shards are cancelled on Hugging Face."""
        return self.request("POST", f"/api/reading-at-scale/jobs/{quote(job_id, safe='')}/cancel")

    def compare_readings(
        self,
        doc_id: str,
        *,
        reference: dict[str, str],
        hypothesis: dict[str, str],
        policies: list[str] | None = None,
        reference_checked_by: str | None = None,
    ) -> CompareReadingsResponse:
        """Score one reading of a page against another (#5389): each side is `{"pass_id": ...}` or
        `{"artifact_id": ...}`. `agreement` unless `reference_checked_by` names who checked the
        reference; only then `cer`. The engine refuses (422) a score it cannot stand behind."""
        body: dict[str, Any] = {"reference": reference, "hypothesis": hypothesis,
                                "reference_checked_by": reference_checked_by}
        if policies:
            body["policies"] = policies
        return CompareReadingsResponse.model_validate(
            self.request("POST", f"/api/documents/{quote(doc_id, safe='')}/readings/compare", json=body)
        )

    def execution_status(self, thread_id: str, *, view: str = "full") -> ExecutionStatusResponse:
        """A run's status. `view="summary"` leaves out the whole state and keeps `progress` (#5401)."""
        return ExecutionStatusResponse.model_validate(
            self.request(
                "GET", f"/api/workflow-execution/threads/{thread_id}/status", params={"view": view}
            )
        )

    def compare_models(
        self,
        *,
        prompt: str,
        models: list[dict[str, Any]],
        system_prompt: str | None = None,
        timeout_seconds: int = 120,
    ) -> ComparisonResultResponse:
        return ComparisonResultResponse.model_validate(
            self.request(
                "POST",
                "/api/model-comparison/compare",
                json={
                    "prompt": prompt,
                    "models": models,
                    "system_prompt": system_prompt,
                    "timeout_seconds": timeout_seconds,
                },
            )
        )

    def compare_vision(
        self,
        *,
        images: list[str],
        models: list[dict[str, Any]],
        prompt: str = "Describe this image in detail",
        detail: str = "auto",
        timeout_seconds: int = 120,
    ) -> ComparisonResultResponse:
        return ComparisonResultResponse.model_validate(
            self.request(
                "POST",
                "/api/model-comparison/compare-vision",
                json={
                    "images": images,
                    "prompt": prompt,
                    "models": models,
                    "detail": detail,
                    "timeout_seconds": timeout_seconds,
                },
            )
        )

    def compare_tool(
        self,
        *,
        tool_name: str,
        inputs: dict[str, Any],
        models: list[dict[str, Any]],
        tool_config: dict[str, Any] | None = None,
        timeout_seconds: int = 120,
    ) -> ComparisonResultResponse:
        return ComparisonResultResponse.model_validate(
            self.request(
                "POST",
                "/api/model-comparison/compare-tool",
                json={
                    "tool_name": tool_name,
                    "inputs": inputs,
                    "models": models,
                    "tool_config": tool_config,
                    "timeout_seconds": timeout_seconds,
                },
            )
        )

    def compare_workflow(
        self,
        *,
        workflow_id: str,
        doc_id: str,
        models: list[dict[str, Any]],
        inputs: dict[str, Any] | None = None,
        timeout_seconds: int = 300,
    ) -> ComparisonResultResponse:
        return ComparisonResultResponse.model_validate(
            self.request(
                "POST",
                "/api/model-comparison/compare-workflow",
                json={
                    "workflow_id": workflow_id,
                    "doc_id": doc_id,
                    "models": models,
                    "inputs": inputs or {},
                    "timeout_seconds": timeout_seconds,
                },
                # Wait as long as the engine was asked to work, plus a margin (#5388).
                timeout=timeout_seconds + 30,
            )
        )

    # -- artifacts ---------------------------------------------------------
    def get_artifact(self, artifact_id: str) -> Artifact:
        """Fetch a single artifact by ID.

        Backed by ``GET /api/artifacts/{artifact_id}`` (see
        ``fichero/api/routes/artifacts.py::get_artifact``). The route returns
        the same shape as items in the document-scoped list, so we validate
        into the existing ``Artifact`` model — same drift-loud contract as
        ``list_artifacts``.
        """
        return Artifact.model_validate(
            self.request("GET", f"/api/artifacts/{artifact_id}")
        )

    def list_artifacts(
        self,
        doc_id: str,
        *,
        artifact_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
        include_descendants: bool = True,
    ) -> list[Artifact]:
        path = f"/api/artifacts/document/{doc_id}"
        raw = self.request(
            "GET",
            path,
            params={
                "artifact_type": artifact_type,
                "limit": limit,
                "offset": offset,
                "include_descendants": include_descendants,
            },
        )
        return [
            Artifact.model_validate(a)
            for a in _expect_list(raw, path)
        ]

    def list_segments(
        self,
        doc_id: str,
        *,
        artifact_id: str | None = None,
        pass_id: str | None = None,
        kind: str | None = None,
    ) -> SegmentListResponse:
        """Fetch a source's segments (source-model slice 1, read-only).

        Backed by ``GET /api/segments/document/{doc_id}``. Used by the
        ``fichero_segments`` MCP tool and by hand -- the generated CLI
        command hits the same route independently, and the hard-gate test
        pins that both come back identical.
        """
        return SegmentListResponse.model_validate(
            self.request(
                "GET",
                f"/api/segments/document/{doc_id}",
                params={
                    "artifact_id": artifact_id,
                    "pass_id": pass_id,
                    "kind": kind,
                },
            )
        )

    def get_segment(self, segment_id: str) -> "SegmentDetailResponse":
        """One segment's live row, resolved through forwarding (merge,
        split, or deleted-then-restored) when ``segment_id`` is no longer
        live, and saying so (source-model slice 4/5, #4922/#4923).

        Backed by ``GET /api/segments/{segment_id}``. Used by the
        ``fichero_segment`` MCP tool and by hand -- the generated CLI
        command (``segments get``) hits the same route independently, and
        the parity test pins that both come back identical (#4955 item C).
        """
        from fichero_server.api.routes.document.segments import SegmentDetailResponse

        return SegmentDetailResponse.model_validate(
            self.request("GET", f"/api/segments/{segment_id}")
        )

    def list_segment_versions(self, segment_id: str) -> list[SegmentVersion]:
        """One segment's own version history, newest last
        (``source.segment.versioned-alone``).

        Backed by ``GET /api/segments/{segment_id}/versions``. Used by the
        ``fichero_segment_versions`` MCP tool and by hand -- the generated
        CLI command (``segments list-versions``) hits the same route
        independently, and the parity test pins that both come back
        identical (#4955 item C).
        """
        path = f"/api/segments/{segment_id}/versions"
        raw = self.request("GET", path)
        # `{items, count}`, like every other list route (#1075's rule).
        return [
            SegmentVersion.model_validate(v)
            for v in _expect_list(raw.get("items"), path)
        ]

    def segment_reference(self, segment_id: str) -> "SegmentReferenceResponse":
        """A segment's citable, stable reference string
        (``source.segment.citable``), never stored, worked out on request.

        Backed by ``GET /api/segments/{segment_id}/reference``. Used by
        the ``fichero_segment_reference`` MCP tool and by hand -- the
        generated CLI command (``segments reference``) hits the same
        route independently, and the parity test pins that both come back
        identical (#4955 item C).
        """
        from fichero_server.api.routes.document.segments import SegmentReferenceResponse

        return SegmentReferenceResponse.model_validate(
            self.request("GET", f"/api/segments/{segment_id}/reference")
        )

    # -- knowledge graph ---------------------------------------------------
    def list_entities(
        self,
        *,
        query: str | None = None,
        entity_type: str | None = None,
        limit: int = 50,
    ) -> list[KnowledgeEntity]:
        raw = self.request(
            "GET",
            "/api/entities",
            params={"q": query, "entity_type": entity_type, "limit": limit},
        )
        return [
            KnowledgeEntity.model_validate(e)
            for e in _expect_list(raw, "/api/entities")
        ]

    def create_entity(
        self,
        canonical_name: str,
        entity_type: str = "other",
        *,
        description: str | None = None,
        aliases: list[str] | None = None,
    ) -> KnowledgeEntity:
        return KnowledgeEntity.model_validate(
            self.request("POST", "/api/entities", json={
                "canonical_name": canonical_name,
                "entity_type": entity_type,
                "description": description,
                "aliases": aliases or [],
            })
        )

    def create_claim(
        self,
        text: str,
        *,
        source_document_id: str | None = None,
        entity_ids: list[str] | None = None,
        predicate_verb: str | None = None,
        subject_canonical: str | None = None,
        object_phrase: str | None = None,
        confidence: float = 1.0,
    ) -> KnowledgeClaim:
        raw = self.request("POST", "/api/claims", json={
            "text": text,
            "source_document_id": source_document_id,
            "entity_ids": entity_ids or [],
            "predicate_verb": predicate_verb,
            "subject_canonical": subject_canonical,
            "object_phrase": object_phrase,
            "confidence": confidence,
            "created_by": "human",
        })
        return KnowledgeClaim.model_validate(raw)

    def list_claims(
        self,
        *,
        query: str | None = None,
        source_document_id: str | None = None,
        entity_id: str | None = None,
        claim_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
        include_descendants: bool = True,
    ) -> list[KnowledgeClaim]:
        """With ``source_document_id``, includes every descendant document by default;
        ``include_descendants=False`` is the document alone (#5065)."""
        raw = self.request(
            "GET",
            "/api/claims",
            params={
                "q": query,
                "source_document_id": source_document_id,
                "entity_id": entity_id,
                "claim_type": claim_type,
                "limit": limit,
                "offset": offset,
                "include_descendants": include_descendants,
            },
        )
        return [
            KnowledgeClaim.model_validate(c)
            for c in _expect_list(raw, "/api/claims")
        ]

    def citations_at_doc(self, doc_id: str) -> list[KnowledgeEntity]:
        """Citation entities mentioned by this doc or its page children.

        There is no dedicated backend citation-inspector endpoint yet; this
        mirrors the SwiftUI inspector path by reading document-scoped claims
        and resolving citation-typed entity IDs through ``GET /api/entities``.
        """
        claims = self.claims_at_doc(doc_id)
        seen: set[str] = set()
        citations: list[KnowledgeEntity] = []
        for claim in claims:
            for entity_id in claim.entity_ids or []:
                if entity_id in seen:
                    continue
                seen.add(entity_id)
                try:
                    entity = self.get_entity(entity_id)
                except Exception:
                    continue
                entity_type = (
                    entity.entity_type.value
                    if hasattr(entity.entity_type, "value")
                    else str(entity.entity_type)
                )
                if entity_type == "citation":
                    citations.append(entity)
        citations.sort(key=lambda entity: entity.canonical_name.lower())
        return citations

    # -- scoped KG exploration (#1125) ---------------------------------
    # These compose existing endpoints (list_claims, list_documents,
    # entity_documents) to answer "all entities at this scope" and
    # "all claims at this scope mentioning entity X" without new
    # backend routes. Folder-scope recursively walks the doc tree.

    def entities_at_doc(
        self, doc_id: str, *, entity_type: str | None = None,
    ) -> list[KnowledgeEntity]:
        """All entities mentioned by any claim sourced from this doc
        (or any of its page children). For a page doc this is just
        that page's entities; for a multi-page PDF this is the union
        across all pages.

        Resolves entities through the claim's entity_ids[] union so
        secondary mentions (#1119) are included, not just claim
        subjects.
        """
        # First the direct claims on this doc.
        direct = self.list_claims(source_document_id=doc_id, limit=1000)
        # Then claims on each child doc (pages of a PDF).
        children = self.list_documents(parent_id=doc_id, limit=1000)
        all_claims = list(direct)
        for child in children:
            all_claims.extend(
                self.list_claims(source_document_id=child.id, limit=1000)
            )
        # Collect unique entity_ids from every claim's entity_ids[].
        seen: set[str] = set()
        for c in all_claims:
            for eid in c.entity_ids or []:
                seen.add(eid)
        if not seen:
            return []
        # Resolve to KnowledgeEntity objects.
        results: list[KnowledgeEntity] = []
        for eid in seen:
            try:
                ent = self.get_entity(eid)
            except Exception:
                continue
            if entity_type and (
                (ent.entity_type.value if hasattr(ent.entity_type, "value") else str(ent.entity_type))
                != entity_type
            ):
                continue
            results.append(ent)
        results.sort(key=lambda e: e.canonical_name.lower())
        return results

    def entities_at_folder(
        self, folder_id: str, *,
        recursive: bool = True,
        entity_type: str | None = None,
    ) -> list[KnowledgeEntity]:
        """Entities mentioned anywhere under a folder. Recursive by
        default — walks every doc descendant.
        """
        doc_ids = self._collect_descendant_doc_ids(
            folder_id, recursive=recursive,
        )
        seen: set[str] = set()
        for did in doc_ids:
            for c in self.list_claims(source_document_id=did, limit=1000):
                for eid in c.entity_ids or []:
                    seen.add(eid)
        results: list[KnowledgeEntity] = []
        for eid in seen:
            try:
                ent = self.get_entity(eid)
            except Exception:
                continue
            if entity_type and (
                (ent.entity_type.value if hasattr(ent.entity_type, "value") else str(ent.entity_type))
                != entity_type
            ):
                continue
            results.append(ent)
        results.sort(key=lambda e: e.canonical_name.lower())
        return results

    def claims_at_doc(
        self, doc_id: str, *, entity_id: str | None = None,
    ) -> list[KnowledgeClaim]:
        """Claims sourced from this doc OR any of its page children,
        optionally filtered to those mentioning a specific entity.
        """
        direct = self.list_claims(
            source_document_id=doc_id, entity_id=entity_id, limit=1000,
        )
        children = self.list_documents(parent_id=doc_id, limit=1000)
        all_claims = list(direct)
        for child in children:
            all_claims.extend(self.list_claims(
                source_document_id=child.id, entity_id=entity_id, limit=1000,
            ))
        return all_claims

    def claims_at_folder(
        self, folder_id: str, *,
        entity_id: str | None = None,
        recursive: bool = True,
    ) -> list[KnowledgeClaim]:
        """Claims sourced from anywhere under a folder. Optionally
        filtered to those mentioning a specific entity."""
        doc_ids = self._collect_descendant_doc_ids(
            folder_id, recursive=recursive,
        )
        results: list[KnowledgeClaim] = []
        for did in doc_ids:
            results.extend(self.list_claims(
                source_document_id=did, entity_id=entity_id, limit=1000,
            ))
        return results

    def entity_context(self, entity_id: str) -> dict[str, Any]:
        """Cheap summary of where this entity appears.

        Returns counts of distinct pages / docs / folders the entity
        is mentioned in, plus the total claim count. Drives the
        ``fichero entity context <id>`` CLI command — "Pedro Pérez
        appears in: 12 pages across 3 docs in 1 folder, with 47
        claims."
        """
        docs = self.entity_documents(entity_id)
        # Page vs. doc distinguished by doc_type. Folder ancestors
        # gathered from the doc.parent_id chain.
        page_ids: set[str] = set()
        doc_ids: set[str] = set()
        folder_ids: set[str] = set()
        claim_total = 0
        for link in docs:
            full = self.get_document(link.document_id)
            doc_type_val = (
                full.doc_type.value
                if hasattr(full.doc_type, "value")
                else str(full.doc_type)
            )
            if doc_type_val == "page":
                page_ids.add(full.id)
                # Parent is the doc that contains the page.
                if full.parent_id:
                    doc_ids.add(full.parent_id)
            else:
                doc_ids.add(full.id)
            # Walk up to find the folder.
            parent_id = full.parent_id
            while parent_id:
                try:
                    parent = self.get_document(parent_id)
                except Exception:
                    break
                parent_type = (
                    parent.doc_type.value
                    if hasattr(parent.doc_type, "value")
                    else str(parent.doc_type)
                )
                if parent_type == "folder":
                    folder_ids.add(parent.id)
                    break
                parent_id = parent.parent_id
            claim_total += getattr(link, "claim_count", 0) or 0
        return {
            "entity_id": entity_id,
            "page_count": len(page_ids),
            "doc_count": len(doc_ids),
            "folder_count": len(folder_ids),
            "claim_count": claim_total,
        }

    def _collect_descendant_doc_ids(
        self, root_id: str, *, recursive: bool = True,
    ) -> list[str]:
        """Walk the doc tree under ``root_id`` and return every
        descendant's id (excluding the root itself).

        Non-recursive returns only direct children. Recursive walks
        the whole subtree breadth-first. Used by the scoped query
        helpers; left private because callers should prefer the
        public entities_at_/claims_at_ wrappers.
        """
        out: list[str] = []
        frontier: list[str] = [root_id]
        while frontier:
            current = frontier.pop(0)
            children = self.list_documents(parent_id=current, limit=1000)
            for child in children:
                out.append(child.id)
                if recursive:
                    frontier.append(child.id)
        return out

    def kg_search(self, query: str, *, limit: int = 50) -> KGSearchResponse:
        return KGSearchResponse.model_validate(
            self.request(
                "GET", "/api/kg/search", params={"q": query, "limit": limit}
            )
        )

    def kg_rebuild(self, *, vectors: bool = True, triples: bool = True) -> RebuildResponse:
        raw = self.request(
            "POST", "/api/kg/rebuild",
            json={"vectors": vectors, "triples": triples},
        )
        return RebuildResponse.model_validate(raw)

    def entity_neighborhood(
        self,
        entity_id: str,
        *,
        hops: int = 1,
        limit: int = 50,
        rank: str = "edge_weight",
    ) -> NeighborhoodResponse:
        raw = self.request(
            "GET",
            f"/api/kg/graph/neighborhood/{entity_id}",
            params={"hops": hops, "limit": limit, "rank": rank},
        )
        return NeighborhoodResponse.model_validate(raw)

    # -- search ------------------------------------------------------------
    def search(
        self,
        query: str,
        *,
        limit: int = 10,
        search_type: str = "hybrid",
        min_score: float = 0.3,
        include: list[str] | None = None,
        doc_id: str | None = None,
        folder_id: str | None = None,
    ) -> SearchResponse:
        body: dict = {
            "query": query,
            "limit": limit,
            "search_type": search_type,
            "min_score": min_score,
        }
        if include is not None:
            body["include"] = include
        filters: dict = {}
        if doc_id:
            filters["document_id"] = doc_id
        if folder_id:
            filters["folder_id"] = folder_id
        if filters:
            body["filters"] = filters
        raw = self.request(
            "POST",
            "/api/search",
            json=body,
        )
        return SearchResponse.model_validate(raw)

    # -- activity ----------------------------------------------------------
    def recent_activity(self, *, limit: int = 50) -> list[ActivityResponse]:
        raw = self.request("GET", "/api/activity/recent", params={"limit": limit})
        return [
            ActivityResponse.model_validate(a)
            for a in _expect_list(raw, "/api/activity/recent")
        ]

    def list_activities(
        self,
        *,
        thread_id: str | None = None,
        types: str | None = None,
        limit: int = 100,
    ) -> list[ActivityResponse]:
        """Query the durable activity log.

        Used by ``workflow run --wait`` because the checkpoint-based status
        endpoint reports ``completed`` whenever there are no pending writes —
        which is also true between nodes mid-run (see
        MEMORY: workflow_checkpoint_races_activity, #1088). The activity log,
        in contrast, only emits ``workflow_completed`` / ``workflow_failed`` /
        ``workflow_cancelled`` once the executor itself has finished.
        """
        raw = self.request(
            "GET",
            "/api/activity",
            params={"thread_id": thread_id, "types": types, "limit": limit},
        )
        return [
            ActivityResponse.model_validate(a)
            for a in _expect_list(raw, "/api/activity")
        ]

    # -- documents (extended) -----------------------------------------------
    def delete_document(self, doc_id: str) -> None:
        """Delete a document and cascade-delete its KG rows."""
        self.request("DELETE", f"/api/documents/{doc_id}")

    def update_document(self, doc_id: str, **fields: Any) -> Document:
        """PATCH a document's editable fields (name, parent_id, folder_path, …)."""
        return Document.model_validate(
            self.request("PUT", f"/api/documents/{doc_id}", json=fields)
        )

    # -- artifacts (extended) ----------------------------------------------
    def update_artifact(
        self,
        artifact_id: str,
        *,
        content: str | None = None,
        reviewed: bool | None = None,
    ) -> ArtifactResponse:
        """PATCH an artifact's content and/or reviewed flag."""
        body: dict[str, Any] = {}
        if content is not None:
            body["content"] = content
        if reviewed is not None:
            body["reviewed"] = reviewed
        return ArtifactResponse.model_validate(
            self.request("PUT", f"/api/artifacts/{artifact_id}", json=body)
        )

    def delete_artifact(self, artifact_id: str) -> None:
        """Delete an artifact (204 No Content)."""
        self.request("DELETE", f"/api/artifacts/{artifact_id}")

    # -- claims (extended) -------------------------------------------------
    def get_claim(self, claim_id: str) -> KnowledgeClaim:
        """Fetch a single knowledge claim by ID."""
        return KnowledgeClaim.model_validate(
            self.request("GET", f"/api/claims/{claim_id}")
        )

    def update_claim(self, claim_id: str, **fields: Any) -> KnowledgeClaim:
        """PATCH a claim's editable fields (text, curation_state, confidence, …)."""
        return KnowledgeClaim.model_validate(
            self.request("PATCH", f"/api/claims/{claim_id}", json=fields)
        )

    def delete_claim(self, claim_id: str) -> None:
        """Delete a knowledge claim (204 No Content)."""
        self.request("DELETE", f"/api/claims/{claim_id}")

    def review_claim(
        self, claim_id: str, *, status: str
    ) -> KnowledgeClaim:
        """Set the curation_state on a claim (approved / rejected / unreviewed)."""
        return KnowledgeClaim.model_validate(
            self.request(
                "PATCH",
                f"/api/claims/{claim_id}",
                json={"curation_state": status},
            )
        )

    # -- hermeneutics -----------------------------------------------------
    def create_interpretation(
        self,
        *,
        framework_id: str,
        interpretation_text: str,
        act: str,
        claim_id: str | None = None,
        document_id: str | None = None,
        passage_text: str | None = None,
        predicate: str | None = None,
        confidence: float = 0.5,
    ) -> Interpretation:
        return Interpretation.model_validate(
            self.request(
                "POST",
                "/api/hermeneutics/interpretations",
                json={
                    "framework_id": framework_id,
                    "claim_id": claim_id,
                    "document_id": document_id,
                    "passage_text": passage_text,
                    "interpretation_text": interpretation_text,
                    "act": act,
                    "predicate": predicate,
                    "confidence": confidence,
                },
            )
        )

    def list_interpretations(
        self,
        *,
        framework_id: str | None = None,
        claim_id: str | None = None,
        act: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Interpretation]:
        raw = self.request(
            "GET",
            "/api/hermeneutics/interpretations",
            params={
                "framework_id": framework_id,
                "claim_id": claim_id,
                "act": act,
                "limit": limit,
                "offset": offset,
            },
        )
        return [
            Interpretation.model_validate(i)
            for i in _expect_list(raw, "/api/hermeneutics/interpretations")
        ]

    def get_interpretation(self, interpretation_id: str) -> Interpretation:
        return Interpretation.model_validate(
            self.request("GET", f"/api/hermeneutics/interpretations/{interpretation_id}")
        )

    def update_interpretation(self, interpretation_id: str, **fields: Any) -> Interpretation:
        return Interpretation.model_validate(
            self.request(
                "PATCH",
                f"/api/hermeneutics/interpretations/{interpretation_id}",
                json=fields,
            )
        )

    # -- entities (extended) -----------------------------------------------
    def get_entity(self, entity_id: str) -> KnowledgeEntity:
        """Fetch a single knowledge entity by ID."""
        return KnowledgeEntity.model_validate(
            self.request("GET", f"/api/entities/{entity_id}")
        )

    def update_entity(self, entity_id: str, **fields: Any) -> KnowledgeEntity:
        """PATCH an entity's editable fields (canonical_name, aliases, …)."""
        return KnowledgeEntity.model_validate(
            self.request("PATCH", f"/api/entities/{entity_id}", json=fields)
        )

    def delete_entity(self, entity_id: str) -> None:
        """Delete a knowledge entity (204 No Content)."""
        self.request("DELETE", f"/api/entities/{entity_id}")

    def merge_entities(
        self,
        absorbing_id: str,
        absorbed_ids: list[str],
        *,
        merged_aliases: list[str] | None = None,
        merged_description: str | None = None,
    ) -> EntityAuditResponse:
        """Merge one or more entities into an absorbing entity, with audit."""
        return EntityAuditResponse.model_validate(
            self.request(
                "POST",
                "/api/kg/entity-curation/merge",
                json={
                    "absorbing_entity_id": absorbing_id,
                    "absorbed_entity_ids": absorbed_ids,
                    "merged_aliases": merged_aliases or [],
                    "merged_description": merged_description,
                },
            )
        )

    def dedupe_entities(
        self,
        *,
        apply: bool = False,
        include_reviewed: bool = False,
        min_similarity: float | None = None,
    ) -> dict[str, Any]:
        """Plan (default) or apply batch entity dedupe via audited merges."""
        return self.request(
            "POST",
            "/api/kg/entity-curation/dedupe",
            json={
                "apply": apply,
                "include_reviewed": include_reviewed,
                "min_similarity": min_similarity,
            },
        )

    def dedupe_claims(
        self,
        *,
        apply: bool = False,
        include_reviewed: bool = False,
        near_duplicate_threshold: float | None = None,
    ) -> dict[str, Any]:
        """Plan (default) or apply batch claim dedupe via audited merges."""
        return self.request(
            "POST",
            "/api/kg/claims/dedupe",
            json={
                "apply": apply,
                "include_reviewed": include_reviewed,
                "near_duplicate_threshold": near_duplicate_threshold,
            },
        )

    def split_entity(
        self,
        primary_id: str,
        split_off_ids: list[str],
        *,
        aliases_to_move: list[str] | None = None,
    ) -> EntityAuditResponse:
        """Split off sub-entities from a primary entity, with audit."""
        return EntityAuditResponse.model_validate(
            self.request(
                "POST",
                "/api/kg/entity-curation/split",
                json={
                    "primary_entity_id": primary_id,
                    "split_off_entity_ids": split_off_ids,
                    "aliases_to_move": aliases_to_move or [],
                },
            )
        )

    def top_entities(self, *, limit: int = 30) -> list[TopEntityRow]:
        """Top-N entities by claim count across the whole library."""
        raw = self.request(
            "GET", "/api/entities/top", params={"limit": limit}
        )
        return [
            TopEntityRow.model_validate(r)
            for r in _expect_list(raw, "/api/entities/top")
        ]

    def entity_documents(self, entity_id: str) -> list[EntityDocumentLink]:
        """Documents that mention this entity via knowledge claims."""
        path = f"/api/entities/{entity_id}/documents"
        raw = self.request("GET", path)
        return [
            EntityDocumentLink.model_validate(r)
            for r in _expect_list(raw, path)
        ]

    def entity_co_occurrence(self, entity_id: str) -> list[EntityCoOccurrence]:
        """Entities that co-occur with this entity in at least one claim."""
        path = f"/api/entities/{entity_id}/co-occurrence"
        raw = self.request("GET", path)
        return [
            EntityCoOccurrence.model_validate(r)
            for r in _expect_list(raw, path)
        ]

    def get_entity_claims(self, entity_id: str, *, limit: int = 200) -> ClaimListResponse:
        """Get all claims associated with an entity."""
        params = {"limit": limit, "entity_id": entity_id}
        raw = self.request("GET", "/api/claims", params=params)
        return ClaimListResponse.model_validate(raw)

    def get_entity_drill_down(self, entity_id: str) -> EntityDrillDownResponse:
        """Get the full drill-down information for an entity."""
        raw = self.request("GET", f"/api/entities/{entity_id}/drill-down")
        return EntityDrillDownResponse.model_validate(raw)

    def entity_inspector(self, entity_id: str) -> EntityInspectorResponse:
        """Full inspector data for an entity: claims, documents, annotations, notes."""
        return EntityInspectorResponse.model_validate(
            self.request("GET", f"/api/entities/{entity_id}/inspector")
        )

    def resolve_entity(self, name: str) -> EntityResolutionResponse:
        """Resolve a name/alias to a canonical entity."""
        return EntityResolutionResponse.model_validate(
            self.request("GET", f"/api/entities/resolve/{name}")
        )

    # -- audit -------------------------------------------------------------
    def list_audits(self, *, limit: int = 50) -> list[EntityAuditResponse]:
        """List entity merge/split audit records."""
        raw = self.request(
            "GET", "/api/kg/entity-curation/audit", params={"limit": limit}
        )
        return [
            EntityAuditResponse.model_validate(r)
            for r in _expect_list(raw, "/api/kg/entity-curation/audit")
        ]

    def undo_audit(self, audit_id: str) -> EntityAuditResponse:
        """Reverse a merge or split operation by audit ID (the action row's id); the answer is the undo's history row."""
        undone = self.request("POST", f"/api/actions/audit/{audit_id}/undo")
        result = undone["result"] if isinstance(undone, dict) else None
        return EntityAuditResponse.model_validate(result)

    # -- workflow threads (extended) ----------------------------------------
    def list_threads(self, *, limit: int = 100) -> ThreadListResponse:
        """List recent workflow execution threads."""
        return ThreadListResponse.model_validate(
            self.request(
                "GET",
                "/api/workflow-execution/threads",
                params={"limit": limit},
            )
        )

    def delete_thread(self, thread_id: str) -> ThreadDeletedResponse:
        """Delete a workflow execution thread and its checkpoints (#1116)."""
        return ThreadDeletedResponse.model_validate(
            self.request(
                "DELETE",
                f"/api/workflow-execution/threads/{thread_id}",
            )
        )

    def cancel_workflow(self, thread_id: str) -> CancelResponse:
        """Cancel a running workflow (#1127).

        Returns the CancelResponse shape: ``thread_id``, ``status``
        (cancel_requested/not_running/already_terminal),
        ``partial_results_preserved`` (always True for now),
        ``message``. The endpoint is idempotent — calling it twice on
        an already-cancelled thread returns ``status=already_terminal``
        rather than raising.
        """
        raw = self.request(
            "POST",
            f"/api/workflow-execution/threads/{thread_id}/cancel",
        )
        return CancelResponse.model_validate(raw or {})

    # -- settings ----------------------------------------------------------
    def get_settings(self) -> AIDefaults:
        """Fetch the current AI-defaults settings block."""
        raw = self.request("GET", "/api/settings/ai-defaults")
        return AIDefaults.model_validate(raw or {})

    def set_settings(self, **fields: Any) -> AIDefaults:
        """PUT the full AI-defaults block (fetches current values, merges, saves)."""
        current = self.get_settings()
        current_dict = current.model_dump() if hasattr(current, 'model_dump') else current
        merged = {**current_dict, **fields}
        self.request("PUT", "/api/settings/ai-defaults", json=merged)
        return self.get_settings()

    # -- providers ---------------------------------------------------------
    def list_providers(self) -> list[ProviderResponse]:
        """List user-configured LLM providers."""
        raw = self.request("GET", "/api/providers")
        return [
            ProviderResponse.model_validate(p)
            for p in _expect_list(raw, "/api/providers")
        ]

    def get_provider(self, provider_id: str) -> ProviderResponse:
        """Fetch a single configured provider by ID."""
        return ProviderResponse.model_validate(
            self.request("GET", f"/api/providers/{provider_id}")
        )

    def add_provider(
        self,
        provider_type: str,
        *,
        name: str | None = None,
        api_base: str | None = None,
        api_key: str | None = None,
    ) -> ProviderResponse:
        """Create or upsert a provider configuration."""
        return ProviderResponse.model_validate(
            self.request(
                "POST",
                "/api/providers",
                json={
                    "provider_type": provider_type,
                    "name": name,
                    "api_base": api_base,
                    "api_key": api_key,
                },
            )
        )

    def delete_provider(self, provider_id: str) -> None:
        """Delete a provider configuration."""
        self.request("DELETE", f"/api/providers/{provider_id}")

    def list_known_libraries(self) -> LibraryRegistryResponse:
        """List all known libraries in the registry.

        Returns libraries sorted by last_accessed descending (most recent first).
        """
        raw = self.request("GET", "/api/registry")
        return LibraryRegistryResponse.model_validate(raw)

    def list_unicode_library_collisions(self):
        """Report Unicode-equivalent library path collisions."""
        from fichero_server.models import UnicodeLibraryCollisionResponse

        raw = self.request("GET", "/api/registry/unicode-collisions")
        return UnicodeLibraryCollisionResponse.model_validate(raw)

    def add_known_library(self, path: str, name: str | None = None) -> KnownLibrary:
        """Register an existing library path in the registry.

        Validates that the path exists and contains a .fichero package.

        Args:
            path: Absolute path to the .fichero package
            name: Optional display name (defaults to package basename)

        Returns:
            The KnownLibrary record that was created or updated.
        """
        params = {"path": path}
        if name is not None:
            params["name"] = name
        raw = self.request("POST", "/api/registry/add", params=params)
        return KnownLibrary.model_validate(raw)

    def remove_known_library(self, path: str) -> dict:
        """Remove a library from the known libraries registry.

        Args:
            path: Absolute path to the .fichero package

        Returns:
            Response dict with status confirmation.
        """
        from urllib.parse import quote

        encoded_path = quote(path, safe="")
        return self.request("DELETE", f"/api/registry/{encoded_path}")

    def update_library_access(self, path: str) -> KnownLibrary:
        """Mark a library as accessed (update last_accessed timestamp).

        Args:
            path: Absolute path to the .fichero package

        Returns:
            The updated KnownLibrary record.
        """
        raw = self.request("POST", "/api/registry/update-access", params={"path": path})
        return KnownLibrary.model_validate(raw)
