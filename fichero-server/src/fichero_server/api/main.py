"""
Fichero FastAPI Application

REST API backend exposing the Fichero data layer (DuckDB + LanceDB).

Usage:
    # Direct
    uvicorn fichero_server.api.main:app --reload

    # Via CLI
    fichero serve

Environment Variables:
    FICHERO_VALIDATE_MODELS: Set to "1" to validate Python/Swift model sync on startup
    TOKENIZERS_PARALLELISM: Set to "false" to disable tokenizer parallelism (avoids fork warnings)
"""

import asyncio
import inspect
import threading
import functools
import hashlib
import hmac
import os
import sys
import time
import warnings
from importlib.metadata import PackageNotFoundError, version as package_version

# MUST be the first fichero import: running it sets TOKENIZERS_PARALLELISM
# before anything can pull in transformers, primes the kreuzberg cache, and
# starts the import-timing epoch. See _startup.py (#5051).
from fichero_server.api._startup import api_stamp as _api_stamp
from fichero_server.api.change_stream import library_generation
from fichero_server.core.single_flight import single_flight

import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Sequence

import duckdb
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from fichero_server.api import client_presence
from fichero_server.api.library_header import optional_library_path, require_library_path
from fichero_server.api.feature_tiers_generated import CUMULATIVE_ROUTE_PREFIXES, ROUTE_PREFIX_TIERS
from fichero_server.api.routes.ai.local_inference import shutdown_managed_local_inference_services
from fichero_server.db import Database, db_manager
from fichero_server.db.app import device_token_migration_error
from fichero_server.db.manager import LibraryNotFoundError, RealLibraryRefused
from fichero_server.db.volume_dropped import LibraryVolumeNotReachable
from fichero_server.actions.undo import UndoRefused
from fichero_server.api.routes.document.segment_conversion import ConversionRefusal
from fichero_server.security import authz
from fichero_server.security.discovery import start_bonjour_advertiser
from fichero_server.models import (
    ContractIdentity,
    EmbeddingStatsResponse,
    HealthResponse,
    LibraryStatsResponse,
    KnowledgeRowCountsResponse,
    MigrationFailureResponse,
)
from fichero_server.db.paths import migrate_legacy_server_state
from fichero_server.security.multiuser import MultiuserOff
from fichero_server.security.remote_backend import build_remote_backend_status
# The ingest allow-list lives in fichero_server.security.path_security so the SERVING
# side can consult the same authority (#4230). Kept under the historical
# private name: every caller and the library-path middleware below use it.
from fichero_server.security.path_security import is_allowed_ingest_path as _is_allowed_local_path
from fichero_server.security.path_security import is_owner_opened_package
from fichero_server.db.storage import (
    start_periodic_snapshot_task,
    stop_periodic_snapshot_task,
)
from fichero_server.core.off_loop import off_loop

# Suppress LangChain's `allowed_objects` PendingDeprecationWarning (#1083).
# It fires from langgraph.checkpoint.serde.encrypted's `LC_REVIVER = Reviver()`
# call. Registered by MESSAGE ONLY — deliberately NOT importing `langchain_core`
# for the warning category, which cost ~250ms of cold-import time on the bind
# path (startup speedup, #4038). Placed AFTER the imports (langgraph is now fully
# off the bind path — checkpointer/tools import it lazily — so the warning cannot
# fire during module import; the filter only has to exist before the first
# workflow click). The `.*allowed_objects.*` regex is specific to this one warning.
warnings.filterwarnings(
    "ignore",
    message=r".*allowed_objects.*",
)

logger = logging.getLogger(__name__)

#: Where a source checkout keeps its version (#5679): beside the package's `src`. A built engine has none there. A
#: module-level seam, so a test of the distribution-metadata fallback points it at a file that is not there.
SOURCE_PYPROJECT = Path(__file__).resolve().parents[3] / "pyproject.toml"

#: Written into a staged engine bundle by `scripts/stamp_release_into_engine.sh`: "<release version> <build>". Absent in a
#: source checkout and in an unstamped build (#6723, `contract.release-engine-reports-its-release`).
RELEASE_STAMP = Path(__file__).resolve().parents[1] / "release-stamp.txt"


def _resolve_engine_version() -> str:
    """Best-effort engine version for the health/About surface.

    The one canonical distribution is ``fichero-server`` (Briefcase writes its
    dist-info under the app key spelling ``fichero_server`` — the same name
    after PEP 503 normalization, both tried for metadata-lookup strictness).
    No legacy names: nothing has ever shipped under them. ``dev`` means
    "running from an uninstalled source checkout", not a lookup fallback.

    Run from a source checkout (a ``pyproject.toml`` beside the package's ``src``), the checkout's own version:
    a venv's install metadata is from whenever it was last installed (#5679,
    `contract.dev-engine-version-is-its-source`). A built engine has no ``pyproject.toml`` there.

    A release's engine carries a release stamp ("<version> <build>") and reports that, "2026.11.18 (29)": its
    distribution's version is the API contract's, which the health response reports apart as ``contract.version``
    (#6723, `contract.release-engine-reports-its-release`).
    """
    import re

    pyproject = SOURCE_PYPROJECT
    if pyproject.is_file():
        # The [project] table's own `version = "..."`, its first line of that name; read with `re` (already loaded),
        # not tomllib, which would add four modules to every engine start (#3950's import budget).
        found = re.search(r'^\[project\][^\[]*?^version\s*=\s*"([^"]+)"',
                          pyproject.read_text(encoding="utf-8"), re.M | re.S)
        if found is None:
            raise RuntimeError(f"the source checkout's {pyproject} names no version")
        return found.group(1)
    if RELEASE_STAMP.is_file():
        parts = RELEASE_STAMP.read_text(encoding="utf-8").split()
        if len(parts) != 2:
            raise RuntimeError(f"{RELEASE_STAMP} must hold '<release version> <build>', not {parts!r}")
        return f"{parts[0]} ({parts[1]})"
    for dist_name in ("fichero-server", "fichero_server"):
        try:
            return package_version(dist_name)
        except PackageNotFoundError:
            continue
    return "dev"


_ENGINE_VERSION = _resolve_engine_version()


def _resolve_contract_identity() -> ContractIdentity | None:
    """The contract this engine's wire speaks (#5047, `contract.runtime-compatibility`).

    Read from the module the contract export bakes, ONCE at import — the check is
    per-connection but the answer never changes within a process, and the document
    it describes is ~2 MB, so hashing anything per request would be absurd.

    Deliberately not derived from `app.openapi()`: that is the raw 3.1 document for
    whatever `FICHERO_FEATURE_TIER` is live, while the contract is the exported,
    post-processed 3.0.3 document at the `dev` tier. They differ by construction,
    so a runtime hash of the served schema would mismatch the client's baked
    identity on every single connection — a guard that always refuses is not a
    guard. Both ends hash the same committed bytes instead.

    Returns `None` — never a placeholder — when the generated module is absent, so
    the engine reports "cannot state my contract" honestly rather than asserting an
    identity it does not have. Under ruling 1 the client refuses an unverifiable
    remote connection, which is the loud failure rule 0 asks for; the engine still
    serves this machine.
    """
    try:
        from fichero_server.api.contract_identity_generated import (
            CONTRACT_SHA256,
            CONTRACT_VERSION,
        )
    except ImportError:
        logger.error(
            "Contract identity is missing: fichero_server/api/contract_identity_generated.py "
            "was not generated. Remote clients will refuse to connect to this engine. "
            "Run fichero-server/scripts/sync_openapi_schema.sh to regenerate it."
        )
        return None
    return ContractIdentity(version=CONTRACT_VERSION, sha256=CONTRACT_SHA256)


_CONTRACT_IDENTITY = _resolve_contract_identity()


class LibraryAccessDeniedError(HTTPException):
    """Flat 403 payload for library-scoped access denials."""

    def __init__(self, payload: dict[str, str | None]) -> None:
        super().__init__(status_code=403, detail=payload.get("detail", "library access denied"))
        self.payload = payload


#: The machine codes of a library-path rejection -- distinct from a membership/owner denial
#: (`library_access_denied`) so the app offers the RIGHT next step: a folder grant for a package outside
#: every allowed location (#5198: "No Access" offered only Try Again, which can never succeed), never for
#: another person's library.
LIBRARY_OUTSIDE_ALLOWED_LOCATIONS = "library_outside_allowed_locations"
LIBRARY_NOT_A_PACKAGE = "library_not_a_package"
#: A dev engine refusing a project in the owner's real library folders because its FICHERO_LIBRARY_ALLOWED_ROOTS does
#: not list them (#6588, #7104): a folder grant cannot lift it, so the app offers to allow the folder instead.
LIBRARY_OUTSIDE_DEV_ROOTS = "library_outside_dev_roots"


def _rejected_library_path_payload(path: str) -> dict[str, str]:
    """The 403 body for a rejected library path: the one accurate sentence and its machine code. This answer is made BEFORE
    authentication, so it names no library of this host: a caller who sent a path this engine does not serve is told to ask the
    host for its libraries once signed in (`GET /api/authz/libraries`, filtered to what the credential may open;
    `sharing.guest-addresses-the-hosts-library`, #5965)."""
    from fichero_server.security.real_data_guard import library_refusal

    refused = library_refusal(path)
    if refused:
        return {"detail": refused, "code": LIBRARY_OUTSIDE_DEV_ROOTS}
    detail = _rejected_library_path_detail(path)
    if Path(path).expanduser().suffix == ".fichero":
        detail += " If this device is connected to another Mac, ask that Mac for its libraries after signing in."
    code = LIBRARY_NOT_A_PACKAGE if Path(path).expanduser().suffix != ".fichero" else LIBRARY_OUTSIDE_ALLOWED_LOCATIONS
    return {"detail": detail, "code": code}


def _rejected_library_path_detail(path: str) -> str:
    """Log the rejection and return ONE accurate sentence for the 403.

    The old detail was a disjunction — "not in an allowed location or not a
    .fichero package" — and to the user BOTH clauses read as false: the file
    IS a .fichero package and they DID choose the location. The check already
    knows which branch failed; say that branch, and name the path, because
    "not in an allowed location" means nothing without it.
    """
    if Path(path).expanduser().suffix != ".fichero":
        failed_check = "suffix"
        detail = f"'{path}' is not a .fichero library package (its name must end in .fichero)."
    else:
        failed_check = "roots"
        detail = (
            f"'{path}' is a .fichero package, but it is outside every location this "
            "engine may open (allowed roots and security-scoped grants). "
            "Open it from the app so access can be granted, or move it into an "
            "allowed location such as Documents."
        )
    logger.warning("Rejected library path: path=%s home=%s failed_check=%s", path, Path.home(), failed_check)
    return detail


def _install_warning_filters() -> None:
    """Suppress lancedb's over-broad fork-safety advisory.

    lancedb registers an ``os.register_at_fork(before=...)`` hook that
    warns "lance is not fork-safe" on EVERY fork. That matters for
    multiprocessing (fork + keep running Python with inherited lancedb
    state) — but the engine uses none: all concurrency is
    ``ThreadPoolExecutor``, and the only forks are subprocess fork+exec
    (fm-bridge, pandoc, etc.) where the child immediately ``exec()``s
    and never touches inherited lancedb state. Without this the
    advisory floods the workflow log on every subprocess spawn. (#1028)
    """
    warnings.filterwarnings(
        "ignore",
        message="lance is not fork-safe",
        category=UserWarning,
    )


# Registered after imports — the filter only needs to be in place
# before a fork, not before lancedb's import.
_install_warning_filters()


class _HealthAccessLogFilter(logging.Filter):
    """Drop uvicorn access-log lines for ``/api/health`` polls.

    The SwiftUI app polls ``/api/health`` continuously; logging every
    poll floods the backend log and buries the lines that matter when
    diagnosing a real problem (#1000). The health endpoint still runs —
    only its access-log noise is suppressed.

    uvicorn's ``uvicorn.access`` records carry the request line in
    ``record.args`` as ``(client, method, path, http_version, status)``.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3:
            path = str(args[2])
            if path == "/api/health" or path.startswith("/api/health?"):
                return False
        return True


def _install_access_log_filter() -> None:
    """Attach the health-poll filter to uvicorn's access logger.

    Called from the FastAPI lifespan startup so it runs *after* uvicorn
    has configured ``uvicorn.access`` — the filter is added to the logger
    itself, so it survives regardless of which handlers are attached.
    """
    access_logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _HealthAccessLogFilter) for f in access_logger.filters):
        access_logger.addFilter(_HealthAccessLogFilter())


def _validate_model_sync() -> bool:
    """Validate that Python and Swift models are in sync.

    Returns True if sync is valid, False if there are issues.
    """
    try:
        import subprocess

        # Find the validation script
        api_dir = Path(__file__).parent
        project_root = api_dir.parent.parent.parent
        script_path = project_root / "scripts" / "validate_model_sync.py"

        if not script_path.exists():
            logger.warning(f"Model validation script not found: {script_path}")
            return True  # Don't block startup if script is missing

        result = subprocess.run(
            ["python3", str(script_path)],
            capture_output=True,
            text=True,
            cwd=str(project_root),
        )

        if result.returncode != 0:
            logger.error("Model sync validation failed!")
            logger.error(result.stdout)
            if result.stderr:
                logger.error(result.stderr)
            return False

        logger.info("Model sync validation passed")
        return True

    except Exception as e:
        logger.warning(f"Model validation check failed: {e}")
        return True  # Don't block startup on validation errors


#: How long a failed app database keeps the engine up so health can say why before it exits (#8045).
APP_DB_FAILURE_EXIT_DELAY = 3.0


def _exit_engine(code: int) -> None:
    os._exit(code)


def _is_database_error(exc: BaseException) -> bool:
    import duckdb

    return isinstance(exc, (duckdb.Error, OSError))


def _fail_for_the_app_database(app_: FastAPI, exc: BaseException) -> None:
    """The app database would not open (#8045): say why on `/api/health` (not ready, the error), log it, and end the engine
    with a non-zero exit shortly after, so the app's crash-loop guard and failure screen see it instead of a healthy engine
    that answers nothing."""
    # Health is unauthenticated and a DuckDB message names the database's path: health gets the class name only, the log
    # keeps the message and the traceback.
    app_.state.app_database_error = type(exc).__name__
    logger.error("the app database could not be opened; the engine will exit: %s", exc, exc_info=exc)
    timer = threading.Timer(APP_DB_FAILURE_EXIT_DELAY, _exit_engine, args=(1,))
    timer.daemon = True
    timer.start()


def _seed_builtin_providers() -> None:
    """Ensure Apple Intelligence (on-device) provider exists — no API key, always available on macOS."""
    from fichero_server.db.app import get_app_db

    get_app_db()  # a database that will not open is not "could not seed": it propagates (#8045)
    try:
        from fichero_server.db.app import get_app_db
        from fichero_server.models import Model, Provider, ProviderType

        app_db = get_app_db()
        existing_providers = app_db.list_providers()
        existing_types = {p.provider_type for p in existing_providers}
        apple_provider: Provider | None = None
        if ProviderType.apple not in existing_types:
            apple_provider = Provider(
                name="Apple Intelligence",
                provider_type=ProviderType.apple,
                enabled=True,
            )
            app_db.save_provider(apple_provider)
            logger.info("Seeded built-in Apple Intelligence provider")
        else:
            # Migrate the legacy "Apple" name → "Apple Intelligence" so users
            # who installed before #761 don't see the duplicate-looking entry
            # next to "Apple Vision (On-Device)" in the workflow picker.
            for p in existing_providers:
                if p.provider_type == ProviderType.apple:
                    apple_provider = p
                    if p.name == "Apple":
                        p.name = "Apple Intelligence"
                        app_db.save_provider(p)
                        logger.info(
                            "Renamed Apple provider to Apple Intelligence (#761)"
                        )
                    break

        # Seed built-in models for the Apple provider so Settings → Defaults
        # has something to pick. Without this, picking Apple as Audio (or
        # any other) provider leaves Model dropdown empty. (#762)
        #
        # Dedup: collapse any pre-existing duplicates by model_id BEFORE
        # seeding. Earlier code shipped two rows with model_id="apple-
        # intelligence" — one with empty capabilities and one with
        # ["text"]. Settings' model picker rendered both as "Apple
        # Intelligence" (#806). Keep the row with the richest capabilities
        # set; delete the others.
        if apple_provider is not None:
            existing = list(app_db.list_models(apple_provider.id))
            from collections import defaultdict

            by_model_id: dict[str, list] = defaultdict(list)
            for m in existing:
                by_model_id[m.model_id].append(m)
            for model_id, rows in by_model_id.items():
                if len(rows) <= 1:
                    continue
                # Pick the row with the most capabilities as canonical;
                # tie-break on earliest created_at for stability.
                rows.sort(key=lambda r: (-len(r.capabilities or []), r.created_at or 0))
                keep = rows[0]
                for dup in rows[1:]:
                    try:
                        app_db.delete_model(dup.id)
                        logger.info(
                            "Collapsed duplicate Apple model %s (%s) — kept %s",
                            dup.name,
                            dup.id,
                            keep.id,
                        )
                    except Exception as exc:
                        logger.warning(
                            "Could not delete duplicate model %s: %s", dup.id, exc
                        )

            existing_model_ids = {
                m.model_id for m in app_db.list_models(apple_provider.id)
            }
            # Three distinct Apple rows (#935 / #937): users who delete one
            # row and re-add another deserve clear capability labels — the
            # earlier conflated "Apple Vision Transcribe" with caps
            # [vision, transcription, audio] was ambiguous and caused
            # capability-filter bugs (#940). Split into:
            #   - apple-intelligence — text LLM (Foundation Models)
            #   - apple-vision       — image OCR
            #   - apple-speech       — speech-to-text transcription
            # is_default=True on apple-intelligence so the Defaults pane
            # has a sensible starting pick for $small and text.
            builtins = [
                Model(
                    provider_id=apple_provider.id,
                    name="Apple Intelligence (Foundation Models)",
                    model_id="apple-intelligence",
                    capabilities=["text"],
                    is_default=True,
                ),
                Model(
                    provider_id=apple_provider.id,
                    name="Apple Vision (OCR)",
                    model_id="apple-vision",
                    capabilities=["vision"],
                ),
                Model(
                    provider_id=apple_provider.id,
                    name="Apple Speech (Transcription)",
                    model_id="apple-speech",
                    capabilities=["audio", "transcription"],
                ),
            ]
            for model in builtins:
                if model.model_id not in existing_model_ids:
                    app_db.save_model(model)
                    logger.info(
                        "Seeded built-in Apple model: %s (%s)",
                        model.name,
                        model.model_id,
                    )

            # Ensure AI Defaults are populated so first-run workflows
            # don't blow up at \$small resolution (#932 / #933). Only sets
            # keys that are currently missing — never overwrites a user
            # configuration. Apple Intelligence is the natural pick on
            # macOS 26+ Apple Silicon (free, on-device, always available).
            seed_ai_defaults(app_db)
    except Exception as exc:
        logger.warning("Could not seed built-in providers: %s", exc)


def seed_ai_defaults(app_db) -> None:
    """The first-launch AI defaults: fill the unset tier defaults for this Mac and build, then
    repair stale ones. The one seed a fresh install gets, so the test suite's app databases take
    it from here too (tests/conftest.py) rather than naming providers of their own (#5368)."""
    _ensure_default_ai_defaults(app_db, "")
    _repair_known_bad_ai_defaults(app_db)


def _ensure_default_ai_defaults(app_db, apple_provider_id: str) -> None:
    """Populate AI Defaults if missing.

    On a fresh install the `default_*_provider` / `default_*_model`
    settings are unset, so workflows using $small / $medium / $large
    placeholders fail immediately with "no default model configured"
    (#932 first-run blocker).

    The values come from ``machine_ai_defaults()`` — ``FACTORY_AI_DEFAULTS``
    (db/app.py, the single tier-default table, #4325) less any provider this
    build lacks (#5520): every tier seeds ON-DEVICE so a keyless fresh install
    can run every default workflow, and a text tier names Apple Intelligence
    only when this engine carries it.

    Only writes a key when it is currently unset; user configuration is
    never overwritten. (#933 — Reset Defaults must not erase user choices
    on its own; explicit per-pane Reset buttons handle that case.)
    """
    from fichero_server.llm.local_model_choice import (
        machine_ai_defaults,
        read_chosen_because,
        record_chosen_because,
    )

    values, because = machine_ai_defaults()
    written: list[str] = []
    for key, value in values.items():
        if not app_db.get_setting(key):
            app_db.set_setting(key, value)
            written.append(key)
    if written:
        kept = read_chosen_because(app_db)
        kept.update({key: why for key, why in because.items() if key in written})
        record_chosen_because(app_db, kept)
        logger.info(
            "Seeded AI defaults for %d keys: %s",
            len(written),
            ", ".join(f"{key}={values[key]}" for key in written),
        )


def _repair_known_bad_ai_defaults(app_db) -> None:
    """Repair stale tier defaults from older broken seeds."""
    _repair_text_tiers_this_build_cannot_run(app_db)
    large_provider = app_db.get_setting("default_large_provider")
    large_model = app_db.get_setting("default_large_model")
    if large_provider == "openrouter" and large_model == "openrouter/free":
        app_db.set_setting("default_large_provider", "apple")
        app_db.set_setting("default_large_model", "apple-intelligence")
        logger.warning(
            "Repaired stale AI default $large from openrouter/openrouter/free "
            "to apple/apple-intelligence."
        )

    # Legacy seeded $medium = openrouter/openai/gpt-4o-mini (#4325): that
    # pairing was written by OUR seed, not chosen by the user, and on a
    # keyless install every $medium node fails mid-run. Repair to on-device
    # ONLY when no OpenRouter credential exists — a user who added a key and
    # kept the cloud $medium keeps it.
    if (
        app_db.get_setting("default_medium_provider") == "openrouter"
        and app_db.get_setting("default_medium_model") == "openai/gpt-4o-mini"
    ):
        try:
            from fichero_server.llm import get_api_key

            has_openrouter_key = bool(get_api_key("openrouter"))
        except Exception:
            has_openrouter_key = False
        if not has_openrouter_key:
            app_db.set_setting("default_medium_provider", "apple")
            app_db.set_setting("default_medium_model", "apple-intelligence")
            logger.warning(
                "Repaired stale AI default $medium: seeded "
                "openrouter/openai/gpt-4o-mini has no credential configured; "
                "now apple/apple-intelligence (on-device)."
            )

    # Legacy vision tiers pointing at apple-intelligence (the user, live
    # 2026-07-27): app DBs seeded before the vision-tier split hold
    # default_vision*_model = "apple-intelligence", which is TEXT-ONLY by
    # design — every default vision workflow node then fails with "not
    # marked as vision-capable". That pairing was never valid, so
    # rewriting it can't clobber a real user choice.
    for tier in ("vision", "vision_small", "vision_medium", "vision_large"):
        provider_key = f"default_{tier}_provider"
        model_key = f"default_{tier}_model"
        if (
            app_db.get_setting(provider_key) == "apple"
            and app_db.get_setting(model_key) == "apple-intelligence"
        ):
            app_db.set_setting(model_key, "apple-vision")
            logger.warning(
                f"Repaired stale AI default {tier}: apple/apple-intelligence "
                "is text-only; now apple/apple-vision."
            )


def _repair_text_tiers_this_build_cannot_run(app_db) -> None:
    """A text tier on Apple Intelligence in an engine without it moves to what this Mac runs (#5520).

    The Apple pairing was OUR seed, written before the seed knew whether the fm-bridge was in the
    build; in an engine without it every entity and statement step failed. It moves to the same
    choice a fresh seed makes here (`machine_ai_defaults`), and says which, once, in the log and in
    the reasons Settings shows. A build with Apple Intelligence leaves every tier alone."""
    from fichero_server.llm.local_model_choice import (
        apple_intelligence_in_this_build,
        machine_ai_defaults,
        read_chosen_because,
        record_chosen_because,
    )

    tiers = [t for t in ("text", "small", "medium", "large")
             if app_db.get_setting(f"default_{t}_provider") == "apple"
             and app_db.get_setting(f"default_{t}_model") == "apple-intelligence"]
    if not tiers or apple_intelligence_in_this_build():
        return
    values, because = machine_ai_defaults(apple_intelligence=False)
    moved = [t for t in tiers if values[f"default_{t}_provider"] != "apple"]
    if not moved:
        return
    for tier in moved:
        app_db.set_setting(f"default_{tier}_provider", values[f"default_{tier}_provider"])
        app_db.set_setting(f"default_{tier}_model", values[f"default_{tier}_model"])
    kept = read_chosen_because(app_db)
    kept.update({f"default_{t}_provider": because[f"default_{t}_provider"] for t in moved})
    record_chosen_because(app_db, kept)
    logger.warning(
        "Apple Intelligence is not in this engine build: AI defaults %s moved to %s/%s.",
        ", ".join(moved), values[f"default_{moved[0]}_provider"], values[f"default_{moved[0]}_model"],
    )


def _collapse_duplicate_providers() -> None:
    """One-time cleanup for #704: collapse duplicate provider rows that
    share the same (name, provider_type). Keeps the earliest row (by
    created_at) and re-parents any models attached to duplicates before
    deleting the dupes.
    """
    try:
        from fichero_server.db.app import get_app_db
        from collections import defaultdict

        app_db = get_app_db()
        providers = app_db.list_providers()
        by_key: dict[tuple, list] = defaultdict(list)
        for p in providers:
            by_key[(p.provider_type, p.name)].append(p)

        for key, rows in by_key.items():
            if len(rows) <= 1:
                continue
            rows.sort(key=lambda r: r.created_at or 0)
            canonical = rows[0]
            duplicates = rows[1:]

            # Collect model IDs to reparent BEFORE issuing any writes.
            # Interleaving list_models() cursors with UPDATE/DELETE on the
            # same DuckDB connection can leave a pending query result and
            # break subsequent fetchone() calls on unrelated endpoints.
            reparent_pairs: list[tuple[str, str]] = []
            for dup in duplicates:
                for model in app_db.list_models(dup.id):
                    reparent_pairs.append((canonical.id, model.id))

            for canonical_id, model_id in reparent_pairs:
                app_db.reparent_model(model_id, canonical_id)
            for dup in duplicates:
                app_db.delete_provider(dup.id)
            app_db.commit()
            logger.info(
                "Collapsed %d duplicate %s providers named %r into %s (reparented %d models)",
                len(duplicates),
                key[0].value if hasattr(key[0], "value") else key[0],
                key[1],
                canonical.id,
                len(reparent_pairs),
            )
    except Exception as exc:
        logger.warning("Provider duplicate collapse failed: %s", exc)


# #4690: the app's readiness contract (`EngineReadinessProbe`) checks health,
# identity and finally an authenticated `GET /api/registry` 200 — that last
# leg is the concrete, cheap signal that the app's own readiness poll has
# actually succeeded, so the after-ready warm-up below waits for it instead of
# a fixed sleep.
#
# CORRECTED (2026-09-19, #4690 follow-up): this Event and timestamp used to
# be bare MODULE-level globals, reset per lifespan by
# `_reset_first_registry_200_signal()` so "tests cannot leak it" between
# sequential lifespans. That reset does not make a shared module-level name
# safe across CONCURRENT lifespans on separate event loops in the same
# process — exactly what `test_multiuser_flow.py`'s concurrent-redeem test
# does (two `TestClient`s, two threads, two loops, both racing to reassign
# the same global). Whichever loop's task reached `.wait()`/`.set()` LAST
# bound the (possibly reassigned) Event to itself; the other loop's task then
# collided with that binding: "Event object ... is bound to a different
# event loop". UNREACHABLE in the shipped app (one process, one lifespan, one
# loop, for the app's entire run) — reachable only when a process runs more
# than one lifespan, which only a test harness does. Fixed at the root: both
# live on `app.state`, which is per-`FastAPI`-instance, not per-process, so
# two concurrently-running app instances (or lifespans) never share the
# object at all — no reset needed to prevent a leak that structurally cannot
# happen anymore. `_reset_first_registry_200_signal` is kept (same name, same
# job, same call site in `lifespan()`) but now takes the `app` it resets.
#
# #4690/run-4: the readiness signal alone fires too EARLY — `markReady()`'s
# own authenticated follow-up calls (session refresh, identity load, then
# library restore) run for several more seconds AFTER "ready", and starting
# the (then) embeddings load right at "ready" meant those calls' responses landed
# inside the SAME GIL hold the warm-up had just started (measured run 4: bound
# @18523ms → markReady @27132ms, an 8.6s gap, vs. 3.3s in run 3 with no
# prewarm running concurrently). So the warm-up additionally waits for the
# request stream to go QUIET: no non-`/api/health` request completed for
# `FICHERO_WARM_IDLE_S` seconds (default 3.0). `last_request_at`
# is a monotonic timestamp (not wall-clock — only elapsed-time math is ever
# done with it), updated by the same middleware that sets the readiness
# signal, and re-armed on every qualifying request — the waiter loop below
# just keeps sleeping for however much of the idle window is left.

_WARM_IDLE_SECONDS = float(
    os.environ.get("FICHERO_WARM_IDLE_S", "3.0")
)


def _reset_first_registry_200_signal(app: FastAPI) -> None:
    """Fresh `Event` AND a fresh `last_request_at` on ``app.state`` for THIS
    app instance's lifespan. Held on `app.state`, not a module global, so
    concurrently-running app instances (only a test harness ever has more
    than one) each get their own — see the module comment above."""
    app.state.first_registry_200_signal = asyncio.Event()
    app.state.last_request_at = time.monotonic()
    app.state.starting = []
    app.state.app_db_ready = None


def _mark_first_registry_200(app: FastAPI) -> None:
    """Set once traffic proves readiness. A function, not inlined in the
    middleware below, so a test can drive it directly — no live HTTP round
    trip needed — the same way `test_provider_seed_after_yield.py` drives its
    blocking event directly rather than timing a real launch (#4690)."""
    app.state.first_registry_200_signal.set()


def _mark_request_activity(app: FastAPI) -> None:
    """Re-arm the idle window. Called by the same middleware, for every
    request whose path is not `/api/health` (health polling is not activity —
    it never stops, so counting it would mean the idle window never closes)."""
    app.state.last_request_at = time.monotonic()


def prefetch_library_caches(package_path: Path) -> dict:
    """Warm per-library caches so the first user request is fast (#1918).

    Specifically:
    - Opens each LanceDB vector table via ``count_rows()`` to pull its
      memory-mapped pages into the OS page cache before a user issues the
      first semantic search.

    Never raises — all failures are logged as warnings so startup is not
    blocked by a missing or empty library.
    """
    from fichero_server.db.embeddings import (
        EMBEDDINGS_TABLE,
        KG_CLAIM_EMBEDDINGS_TABLE,
        KG_ENTITY_EMBEDDINGS_TABLE,
    )

    stats: dict = {
        "package_path": str(package_path),
        "lance_tables_opened": 0,
    }

    try:
        db = db_manager.get_database(package_path)
    except Exception as exc:
        logger.warning(
            "prefetch_library_caches: could not open db for %s: %s",
            package_path,
            exc,
        )
        return stats

    # The embedding model is NOT loaded here (#5283): it loads on the first embed or semantic
    # search and is released when idle, so opening a library costs no 1.5 GB.

    # Pull LanceDB vector-table metadata into the OS page cache.
    for table_name in (
        EMBEDDINGS_TABLE,
        KG_ENTITY_EMBEDDINGS_TABLE,
        KG_CLAIM_EMBEDDINGS_TABLE,
    ):
        try:
            if table_name in db._lance_tables():
                db.lance.open_table(table_name).count_rows()
                stats["lance_tables_opened"] += 1
        except Exception as exc:
            logger.warning("prefetch_library_caches: could not warm %s for %s: %s", table_name, package_path, exc)

    return stats


async def _watch_parent_process() -> None:
    """If FICHERO_PARENT_PID is set, exit when that PID disappears.

    Belt-and-braces with the Swift side's applicationWillTerminate path —
    catches SIGKILL / crash / force-quit cases where the Swift app can't
    cleanly shut us down.
    """
    import asyncio
    import signal

    parent_pid_str = os.environ.get("FICHERO_PARENT_PID")
    if not parent_pid_str:
        # #4400: silently doing nothing here made an externally-started engine
        # IMMORTAL — nothing ever took it down, it held the UDS socket, and it
        # kept serving hours-old code while the user believed they had
        # restarted. Refusing to run would break every terminal launch, so the
        # honest middle is LOUD: say once, at startup, that nobody is watching.
        # (start_fichero_server.sh now sets FICHERO_PARENT_PID to its invoking shell,
        # so the ordinary dev launch IS supervised; this fires for bare
        # uvicorn/python launches only.)
        logger.warning(
            "UNSUPERVISED ENGINE: FICHERO_PARENT_PID is not set — this process "
            "will outlive whatever started it, keep its socket, and keep "
            "serving the code it loaded at start (#4400). Set "
            "FICHERO_PARENT_PID=<owner pid> so it exits with its owner."
        )
        return
    try:
        parent_pid = int(parent_pid_str)
    except ValueError:
        logger.warning(
            "UNSUPERVISED ENGINE: FICHERO_PARENT_PID=%r is not a pid — the "
            "parent watchdog cannot run (#4400).",
            parent_pid_str,
        )
        return

    while True:
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            return
        try:
            os.kill(parent_pid, 0)  # signal 0 just probes existence
        except (ProcessLookupError, PermissionError, OSError):
            logger.warning(
                "Parent PID %d gone — engine self-terminating to free port",
                parent_pid,
            )
            from fichero_server.core import engine_log

            engine_log.note_exit_reason(f"parent pid {parent_pid} gone")
            os.kill(os.getpid(), signal.SIGTERM)
            # ESCALATE, mirroring the supervising app (SIGTERM, 2s, SIGKILL —
            # #4291). Self-SIGTERM starts a GRACEFUL shutdown, and a graceful
            # shutdown can hang (a stream that will not drain) — with the
            # parent already dead there is nobody left to force-kill us, so a
            # hung shutdown made the orphan IMMORTAL: it kept the socket and
            # the next launch hit identityMismatch forever (live 2026-08-08,
            # "fichero server is still running despite app being closed").
            # If shutdown completes, the process dies during this sleep and
            # the hard exit below is never reached.
            await asyncio.sleep(5)
            logger.error(
                "Graceful shutdown did not complete within 5s of the parent "
                "vanishing — hard-exiting to free the socket (#4291 sibling)"
            )
            os._exit(70)  # EX_SOFTWARE; distinct from a clean shutdown's 0


def _auth_enabled() -> bool:
    """True when the shared-secret middleware is active (auth not disabled)."""
    return os.environ.get("FICHERO_DISABLE_AUTH", "").lower() not in {
        "1",
        "true",
        "yes",
    }


# Bootstrap secret, populated at server startup (NOT at import — #2388). Used by
# _with_server_proof to HMAC the health nonce so a client can verify it reached
# the genuine engine during pairing. Stays None on a bare import (e.g. the CLI).
_api_token: str | None = None


def _ensure_bootstrap_token_written() -> None:
    """Write/rotate the bootstrap auth token at server startup.

    The middleware resolves the token lazily so bare imports stay DB-free
    (the CLI's `fichero --help`, #2388). The server, however, must persist the
    token file before it serves, or the Swift app would wait forever for a
    `.api-key` that is never written. Called from the lifespan, which only runs
    when the engine truly serves — never on a plain import. Also caches the
    secret in the module global so the health server-proof keeps working.
    """
    global _api_token
    if not _auth_enabled():
        return
    from fichero_server.api.auth import initialize_token, sync_app_bootstrap_token

    _api_token = initialize_token()
    sync_app_bootstrap_token(_api_token)


def fm_bridge_status() -> dict[str, object]:
    """Whether this engine build carries an executable fm-bridge, and where.

    Returned as data (not just logged) so a caller — a health probe, a test,
    a support dump — can assert on the capability instead of grepping a log.
    """
    from fichero_server.llm import _find_fm_bridge_binary

    binary = _find_fm_bridge_binary()
    return {
        "present": binary is not None,
        "path": str(binary) if binary is not None else None,
    }


def _log_fm_bridge_presence() -> None:
    try:
        status = fm_bridge_status()
    except Exception as exc:  # noqa: BLE001 — never block startup on a probe
        logger.warning("fm-bridge presence check failed: %r", exc)
        return
    if status["present"]:
        logger.info("fm-bridge present: %s", status["path"])
    else:
        logger.warning(
            "fm-bridge is NOT present in this engine build — Apple Intelligence "
            "and search refinement are unavailable. Build it with "
            "fichero-server/scripts/build_fm_bridge.sh, or restage the engine "
            "with scripts/preflight-embedded-engine.sh --rebuild."
        )


def _warm_configured_provider_keys() -> None:
    from fichero_server import startup_warnings
    from fichero_server.db.app import get_app_db
    from fichero_server.llm.providers import get_provider_info
    from fichero_server.security import keychain

    try:
        types = [p.provider_type.value for p in get_app_db().list_providers() if p.enabled]
        keychain.warm_api_keys([t for t in types if (info := get_provider_info(t)) is not None and not info.is_local])
    except Exception as exc:  # noqa: BLE001 -- a warm-up that fails leaves the lookups to read on demand
        logger.warning("Keychain warm-up skipped: %s", exc)
        startup_warnings.note("keychain-warm-up", type(exc).__name__)  # health says which kind; the text is logged above (#4420)


def _gate_multiuser_env() -> None:
    """`multiuser.env-without-owner-password-starts-off` (#5908): never exits, says why through health."""
    from fichero_server import startup_warnings
    from fichero_server.db.app import get_app_db
    from fichero_server.security.multiuser import gate_env_at_start

    try:
        startup_warnings.set_multiuser_words(gate_env_at_start(get_app_db()))
    except (OSError, RuntimeError) as exc:  # the app DB would not answer: the environment stands, and the log says so
        logger.warning("could not check the owner's password before honouring FICHERO_MULTIUSER: %s", exc)
        startup_warnings.note("multiuser-gate", type(exc).__name__)


def _verify_app_audit_chain_at_start() -> None:
    """Walk the app's account-audit chain once at engine start and log a break (#5792). Never stops startup."""
    from fichero_server import startup_warnings
    from fichero_server.actions.audit_chain import verify_app_audit_chain
    from fichero_server.db.app import get_app_db

    try:
        result = verify_app_audit_chain(get_app_db())
    except Exception as exc:  # the walk must not stop the engine; the audit route answers the same question
        logger.warning("could not verify the app audit chain: %s", exc)
        startup_warnings.note("app-audit-chain", type(exc).__name__)
        return
    if not result.ok:
        logger.error("app audit chain does not verify: %s at row %s (%s)", result.status, result.broken_audit_id, result.reason)
        startup_warnings.note("app-audit-chain", result.status)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    from fichero_server.api.change_stream import reset_sse_shutdown
    from fichero_server.api.uds_claim import claim_uds_path, uds_path_of_this_process

    # FIRST, before anything is written (2026-09-28): another engine live on this socket means
    # this one does not start -- no takeover of its socket, no rewrite of its .api-key.
    _uds_path = uds_path_of_this_process()
    if _uds_path:
        claim_uds_path(_uds_path)

    reset_sse_shutdown()
    _reset_first_registry_200_signal(app)

    from fichero_server.llm.mlx_runtime import remove_runtimes_the_app_no_longer_uses

    for folder in remove_runtimes_the_app_no_longer_uses():
        logger.info("Removed a Python environment the app no longer uses: %s", folder)

    # Write/rotate the bootstrap auth token NOW that the server is actually
    # starting, so the Swift app can read ~/Library/Application Support/Fichero/
    # .api-key before its first authenticated request (#2388).
    _ensure_bootstrap_token_written()

    # Startup: optionally validate model sync
    if os.environ.get("FICHERO_VALIDATE_MODELS") == "1":
        logger.info("Validating Python/Swift model sync...")
        if not _validate_model_sync():
            logger.warning(
                "Model sync issues detected! Run './scripts/sync_openapi_schema.sh' to fix."
            )

    # Startup: initialize database manager
    logger.info("Fichero API starting up...")
    from fichero_server.core import loop_lag

    _loop_watch = loop_lag.start(asyncio.get_running_loop())  # a held-up loop is logged with its stack (#5843)
    # The keys of the providers the person has set up (the app's own record: enabled, not on-device), read from the
    # Keychain once on a thread, so a route on the loop finds them cached. Never every provider type: each unread legacy
    # item can raise a Keychain dialog for a rebuilt/bundled python (#4534).
    threading.Thread(target=_warm_configured_provider_keys, name="keychain-warm", daemon=True).start()
    logger.info("Engine binary: %s", sys.executable)
    logger.info("DatabaseManager initialized")
    remote_backend_status = build_remote_backend_status()
    app.state.remote_backend = remote_backend_status
    if remote_backend_status.enabled:
        logger.info(
            "Remote backend mode enabled via %s; token_configured=%s; "
            "library_path_configured=%s",
            remote_backend_status.connection_model,
            remote_backend_status.token_configured,
            remote_backend_status.library_path_configured,
        )
        for warning in remote_backend_status.warnings:
            logger.warning("Remote backend setup: %s", warning)
    _api_stamp("legacy-state migration start")
    migrated_entries = migrate_legacy_server_state()
    _api_stamp("legacy-state migration complete")
    if migrated_entries:
        logger.info(
            "Migrated %d legacy engine-state entries into canonical path",
            migrated_entries,
        )

    # Quiet the /api/health access-log spam now that uvicorn has
    # configured its access logger (#1000).
    _install_access_log_filter()

    # Say at startup whether fm-bridge shipped with this engine.
    #
    # It is a gitignored Swift binary staged into resources/bin/ by the engine
    # build. When the release path skipped that step (2026-09-02) the app was
    # completely silent about it until a user ran an Apple Intelligence node
    # and got "fm-bridge binary not found" — the absence had faked a green all
    # the way through packaging. A missing capability announces itself now.
    _log_fm_bridge_presence()

    # #4690 (reverted, SF9 2026-09-18): provider seed/collapse briefly moved
    # off the pre-yield path onto the post-bind warm-up executor, to get them
    # off the critical path to "health can answer". Real cost measured
    # ~147ms — negligible — and moving them created a genuine cross-commit
    # race: `loadProviders()` at `markReady()` (AppState+Readiness.swift) is
    # fire-and-forget and can call `GET /api/providers` before this seed
    # completes on a fresh install (empty app.duckdb, no rows yet), reading
    # `[]` and latching `isFirstLaunchProviderSetup = true`
    # (AppState+Providers.swift) — permanently for the session, nothing
    # re-reads it once providers actually exist a moment later. Back to
    # pre-yield: the negligible cost is worth removing the race structurally
    # rather than adding a second signal (the embeddings-prewarm fix's
    # `_first_registry_200_signal`) for a ~147ms saving.
    #
    # `_seed_builtin_providers()` makes the first `get_app_db()` call of the
    # process, which is also where app.duckdb actually opens (module import
    # only constructs the empty DatabaseManager, no connection) — bracket it,
    # since a slow first DB open was one of #4690's original suspects for
    # where the ~23s figure could be hiding. Both are already exception-safe
    # internally (never raise), so this cannot fail startup.
    # The app database opens, the built-in providers are seeded and Multi-user is gated AFTER the socket answers
    # (`engine.launch.health-answers-before-the-rest`, #6371): health says `starting: ["app-db"]` meanwhile, and every
    # other request waits for it (`_wait_for_the_app_database`), so no client can read an unseeded database (the SF9 race).
    app.state.starting = ["app-db"]
    app.state.app_db_ready = asyncio.Event()

    def _open_app_db() -> None:
        _api_stamp("app db open + provider seed/collapse start")
        try:
            _seed_builtin_providers()
        except Exception as exc:
            if not _is_database_error(exc):
                raise
            _fail_for_the_app_database(app, exc)
            return
        _collapse_duplicate_providers()
        _api_stamp("app db open + provider seed/collapse complete")
        _gate_multiuser_env()
        _verify_app_audit_chain_at_start()

    async def _app_db_task() -> None:
        try:
            await asyncio.get_running_loop().run_in_executor(None, _open_app_db)
        finally:  # a failed seed must not hold every request: the seed never raises, but the gate is released regardless
            app.state.starting = [name for name in app.state.starting if name != "app-db"]
            app.state.app_db_ready.set()

    app_db_started = asyncio.create_task(_app_db_task())

    # Pairing codes are process-local; warn if a non-standard launcher exposes
    # a detectable multi-worker configuration.
    pairing.warn_pairing_single_process_invariant()

    # Watch FICHERO_PARENT_PID (set by EmbeddedBackendService on spawn).
    # If the Swift app dies without a chance to call .stop() (e.g. SIGKILL,
    # crash, force-quit), this self-terminates the engine so it doesn't
    # become an orphan holding port 8765.
    parent_watcher = asyncio.create_task(_watch_parent_process())
    periodic_snapshot_task = start_periodic_snapshot_task()
    # Bonjour is off the bind path (#3920): registration is blocking i/o (zeroconf
    # says so itself), so it runs in an executor AFTER startup rather than on the
    # loop thread before the yield. Nothing about serving depends on it.
    app.state.bonjour_advertiser = None

    def _start_bonjour() -> None:
        try:
            app.state.bonjour_advertiser = start_bonjour_advertiser(log=logger)
        except Exception as exc:
            # Was logging an EMPTY message on every launch (#3920) — repr keeps
            # the type and args, so a failure is diagnosable instead of silent.
            logger.warning("Bonjour discovery failed to start: %r", exc)

    bonjour_started = asyncio.get_running_loop().run_in_executor(None, _start_bonjour)
    from fichero_server.security import tailscale_serve  # lazy: app-import budget (#3950)

    # Sharing over Tailscale (#2603): forward the tailnet port to the loopback listener.
    # Blocking subprocess calls, so off the loop like Bonjour.
    tailnet_forward = asyncio.get_running_loop().run_in_executor(
        None, lambda: tailscale_serve.start_for_engine(log=logger)
    )

    # Warm the AI stack AFTER the app is ready and quiet, never before (#3950, #5228).
    #
    # langchain / langgraph / MCP / the ~60 tools / Quartz are no longer
    # imported at module scope, so the engine binds without them. They are
    # still wanted in memory before the user clicks Workflows, so import them
    # once the launch is over: lazy-on-click would put a multi-second spinner
    # in front of the one interaction that should feel instant.
    #
    # NOT at bind (#5228): started there, this 1.2 s of CPU-bound import held
    # the GIL exactly while the app loaded its libraries, the same contention
    # #4690 measured and removed for the embeddings load. It now runs from
    # `_warm_after_ready`, after the readiness signal and quiet, so it does not
    # compete with the launch.
    #
    # In an executor, NOT via call_soon: importing is blocking, CPU-bound work
    # and would starve the event loop it ran on — the same mistake, and the
    # same fix, as Bonjour above (#3920).
    def _warm_workflow_stack() -> None:
        # #4690/SF9: provider seed/collapse moved back to pre-yield (see the
        # comment above `_seed_builtin_providers()`'s call site) — this
        # function now only warms the tool stack.
        try:
            # #4690: bracket the tool-stack warm-up. GIL contention with this
            # (CPU-heavy import work on a non-loop thread can still starve the
            # event loop answering /api/health — the exact pathology the
            # embeddings comment below already documents once) is a suspect
            # for the gap between "engine serving" and the app's readiness
            # probe reporting ready; this stamp plus the embeddings one below
            # let that gap be measured instead of guessed.
            _api_stamp("workflow tool stack warm-up start")
            # One call: _ensure_tools_loaded() imports the tools package, which
            # is what pulls langgraph, MCP and Quartz behind it. Going through
            # the registry (rather than importing the modules directly) means
            # this warms exactly what a real read path would, so the warm-up
            # cannot drift out of sync with what the engine actually loads.
            from fichero_server.workflows.registry import _ensure_tools_loaded

            _ensure_tools_loaded()

            # The Vision bundle load (seconds, PyObjC), so a route that asks later reads a cache. Here and not before the
            # lifespan yields (#7105): importing `vision_base` there imported the whole tools package on the event loop.
            from fichero_server.workflows.tools import vision_base

            vision_base.warm_supported_locales()

            # Also warm the langgraph execution stack. It used to ride in for
            # free because MCP's manager imported langchain_mcp_adapters at
            # module scope (which transitively pulls langgraph), so importing
            # the tools package loaded it. Those langchain imports are now
            # deferred off the API bind path (startup speedup, #4038), so the
            # tools import no longer drags langgraph in. Warm it explicitly via
            # the workflow runtime — the same graph builder + checkpointer a
            # real workflow-execution click loads — so the first click stays
            # fast instead of paying langgraph's import cost with a spinner.
            import fichero_server.workflows.runtime  # noqa: F401, PLC0415

            _api_stamp("workflow tool stack warm-up complete")
            logger.info("Workflow tool stack warmed")
        except Exception as exc:
            # Deliberately not fatal: a failed warm-up must not take down an
            # engine that is already serving. It is logged at WARNING with a
            # repr, though — never swallowed. If the import is genuinely
            # broken, the first real workflow request raises loudly from
            # _ensure_tools_loaded(), which does not catch (#3951).
            logger.warning("Workflow tool warm-up failed: %r", exc)

    async def _warm_after_ready() -> None:
        """Warm the workflow tool stack once the app is ready AND quiet (#4690, #5228).

        Waits for `_first_registry_200_signal`, then for no non-`/api/health` request for
        `_WARM_IDLE_SECONDS`: `markReady()`'s own follow-up calls (session refresh, identity,
        library restore) run for seconds after "ready", and a CPU-bound import started then held
        the GIL through them (bound→markReady went from 3.3 s to 8.6 s, run 4, 2026-09-18). At bind
        it held the GIL through the app's launch loads (#5228).

        The embedding model is no longer warmed here (#5283, ruled 2026-10-01): about 1.5 GB held
        from launch to quit whether or not anything was embedded or searched. It loads on first use
        and is released when idle (`db.embeddings.leased_embedder`).

        A short-lived process (a test, a CLI import) may never see a real `/api/registry` 200 or go
        quiet; shutdown CANCELS this task rather than awaiting it.
        """
        _api_stamp("warm-up waiting for readiness signal")
        await app.state.first_registry_200_signal.wait()
        _api_stamp("warm-up waiting for idle")
        while True:
            elapsed = time.monotonic() - app.state.last_request_at
            remaining = _WARM_IDLE_SECONDS - elapsed
            if remaining <= 0:
                break
            await asyncio.sleep(remaining)
        await asyncio.get_running_loop().run_in_executor(None, _warm_workflow_stack)
        # The embedding model is NOT warmed (#5283, ruled 2026-10-01): it is about 1.5 GB, and it
        # loads on the first embed or semantic search and is released once idle.

    warm_started = asyncio.create_task(_warm_after_ready())

    async def _load_mcp_tools() -> None:
        """An enabled MCP server's tools reach the workflow registry with no button (#5760), once the warm-up is over (#7105).

        Waits for `warm_started`: the app is ready and idle, and the tools package (langgraph, Quartz, defusedxml) was
        imported in the executor. Started as the lifespan yielded, the import below ran on the event loop.
        """
        await warm_started
        try:
            from fichero_server.workflows.tools.mcp import note_load_result, sync_mcp_tools_from_db

            await sync_mcp_tools_from_db()
            note_load_result(None)
        except Exception as exc:
            from fichero_server.workflows.tools.mcp import note_load_result

            note_load_result(exc)
            logger.warning("MCP tools did not load at start: %r", exc)

    mcp_tools_started = asyncio.create_task(_load_mcp_tools())

    _api_stamp("lifespan pre-yield complete")
    try:
        yield
    finally:  # however the server ends (a body that raises, a cancelled lifespan at a forced shutdown) the whole teardown runs (#6007)
        _loop_watch.set()
        loop_lag.stop_watchdog()
        await _teardown(
            app, parent_watcher=parent_watcher, periodic_snapshot_task=periodic_snapshot_task,
            bonjour_started=bonjour_started, tailnet_forward=tailnet_forward,
            mcp_tools_started=mcp_tools_started, warm_started=warm_started, app_db_started=app_db_started)


async def _step(what: str, step) -> None:
    """One shutdown step. A failure is logged and the next step still runs: a project's WAL left to replay at the next open (DuckDB
    1.4+ has written stale indexes on that replay) is worse than a failed Bonjour stop (#6007, ## 990)."""
    try:
        result = step()
        if inspect.isawaitable(result):
            await result
    except Exception:  # noqa: BLE001 -- logged; the steps after it must still run
        logger.exception("Shutdown step '%s' failed; carrying on with the rest", what)


QUIT_DEADLINE_SECONDS = 10.0


def _arm_quit_deadline(seconds: float = QUIT_DEADLINE_SECONDS, *, exit=os._exit) -> threading.Timer:
    """The engine ends within `seconds` of its shutdown starting whatever it still holds (#6813): a timer on its own thread kills
    the processes the engine started (a forked embedder child, a model server) and exits with 70. `_teardown` cancels the timer when its last step ends."""
    def hard_exit() -> None:
        import signal
        import subprocess

        logger.error("Shutdown did not finish within %.0fs: killing the engine's children and exiting", seconds)
        found = subprocess.run(["pgrep", "-P", str(os.getpid())], capture_output=True, text=True).stdout.split()
        for pid in found:
            with suppress(ProcessLookupError, ValueError):
                os.kill(int(pid), signal.SIGKILL)
        exit(70)  # EX_SOFTWARE; distinct from a clean shutdown's 0

    timer = threading.Timer(seconds, hard_exit)
    timer.daemon = True
    timer.start()
    return timer


async def _teardown(app: FastAPI, *, parent_watcher, periodic_snapshot_task, bonjour_started, tailnet_forward,
                    mcp_tools_started, warm_started, app_db_started=None) -> None:
    """The lifespan's shutdown, in the order a normal quit has always had: live runs paused and streams closed, the projects
    checkpointed and closed (first, straight after the last thing that writes to them), then the network and local-model steps."""
    from fichero_server.api.change_stream import signal_sse_shutdown

    deadline = _arm_quit_deadline()
    from fichero_server.core import engine_log

    logger.warning("Engine exiting: %s", engine_log.exit_reason or "no signal seen")
    await _step("signal the SSE streams", signal_sse_shutdown)
    # The checkpoints come FIRST (#8053): the app SIGKILLs the engine ~2 s after SIGTERM; rows a pause writes later replay fine.
    from fichero_server.db.app import checkpoint_app_db
    if app_db_started is not None:
        await _step("let the app database finish opening", lambda: app_db_started)  # a seed mid-write is not closed under
    await _step("checkpoint the projects", db_manager.checkpoint_all)
    await _step("checkpoint the app database", checkpoint_app_db)
    # #4553 follow-up: the WORKFLOW SSE stream never participated in shutdown.
    # Its generator loops forever emitting keepalives, so uvicorn's "Waiting for
    # connections to close" blocked on any live run and the app SIGKILLed us
    # after its 2-second grace — twelve engine spawns in one session, each
    # orphaning an in-flight run with no terminal event.
    from fichero_server.execution.runner import close_all_event_hubs_for_shutdown, pause_live_runs_for_shutdown

    async def pause_runs() -> None:
        paused = await asyncio.wait_for(pause_live_runs_for_shutdown(), 3.0)  # bounded: a run that will not pause is left to the reopen sweep (#8053)
        if paused:
            logger.info("Shutdown: paused %d live run(s) at their last checkpoint; Resume carries them on (#5357).", paused)

    def close_hubs() -> None:
        closed = close_all_event_hubs_for_shutdown()
        if closed:
            logger.info(
                "Shutdown: closed %d live workflow event stream(s) so connections "
                "can drain; their runs will be reconciled from the persisted "
                "record by the client (#4346/#4349).",
                closed,
            )

    await _step("pause live runs", pause_runs)
    await _step("close event streams", close_hubs)
    await _step("stop the parent watcher", parent_watcher.cancel)
    await _step("stop the periodic snapshot", lambda: stop_periodic_snapshot_task(periodic_snapshot_task))
    # The projects close FIRST, straight after the last thing that writes to them: the app gives the engine
    # about two seconds after SIGTERM before SIGKILL (`TerminationDeadlinePolicy.quit`), and closing last --
    # after Bonjour, Tailscale and unloading local models -- meant most quits never got here, leaving every
    # project with a WAL to replay at the next open (#5644; 2026-10-10).
    logger.info("Fichero API shutting down: closing projects")
    await _step("close the projects", db_manager.close_all)

    # Await the start before stopping: a short-lived process (a test, a failed
    # launch) can reach shutdown while the executor has not run yet, and the
    # advertiser would then register AFTER we tried to stop it — a zombie that
    # outlives the engine. Awaiting costs nothing once it has already run.
    async def stop_bonjour() -> None:
        await bonjour_started
        if app.state.bonjour_advertiser is not None:
            app.state.bonjour_advertiser.stop()

    async def stop_tailscale() -> None:
        from fichero_server.security import tailscale_serve  # lazy, as at start: app-import budget (#3950)

        tailscale_serve.stop_for_engine(await tailnet_forward, log=logger)

    async def stop_warm_up() -> None:
        # #4690: CANCEL rather than await — this task may be parked forever on
        # `_first_registry_200_signal.wait()` (a short-lived process that never
        # saw a real `/api/registry` 200), and awaiting an un-cancelled wait here
        # would hang shutdown on traffic that may never come.
        mcp_tools_started.cancel()
        warm_started.cancel()
        with suppress(asyncio.CancelledError):
            await warm_started

    await _step("stop Bonjour", stop_bonjour)
    await _step("stop Tailscale serve", stop_tailscale)
    await _step("stop the warm-up", stop_warm_up)
    await _step("unload local models", shutdown_managed_local_inference_services)
    # Anything that opened a project during the steps above is closed too (close_all is idempotent).
    await _step("close the projects again", db_manager.close_all)
    deadline.cancel()  # every step ended: a process that goes on running (a test client, a second lifespan) is not killed 10 s later

app = FastAPI(
    title="Fichero API",
    description="Document processing and search API",
    version=_ENGINE_VERSION,
    lifespan=lifespan,
)
# #4690 follow-up (2026-09-19): seed these at app-CONSTRUCTION time too, not
# only inside `lifespan()`. Some ASGI callers (`httpx.ASGITransport` with no
# lifespan manager, several `test_multiuser_flow.py` fixtures among them)
# never send lifespan startup/shutdown events at all, so `_observe_first_
# registry_200`'s middleware -- which runs on every request regardless of
# whether lifespan ran -- would otherwise hit an `AttributeError` reading
# `app.state.first_registry_200_signal` before any `lifespan()` call ever
# populated it. A real lifespan run still refreshes both via
# `_reset_first_registry_200_signal(app)`, exactly as before.
_reset_first_registry_200_signal(app)


@app.exception_handler(LibraryAccessDeniedError)
async def _handle_library_access_denied(
    _request: Request,
    exc: LibraryAccessDeniedError,
):
    return JSONResponse(exc.payload, status_code=403)


@app.exception_handler(ModuleNotFoundError)
async def _handle_missing_module(_request: Request, exc: ModuleNotFoundError):
    """A package the engine imports by name is not installed: say which, not a bare 500 (#5384)."""
    name = exc.name or str(exc)
    what = _REQUIRED_BY_NAME.get(name, "this feature")
    return JSONResponse(
        {"detail": f"This engine is missing the Python package '{name}', needed for {what}. "
                   "Reinstall the engine's dependencies."},
        status_code=503,
    )


@app.exception_handler(duckdb.OutOfMemoryException)
async def _handle_duckdb_out_of_memory(request: Request, exc: duckdb.OutOfMemoryException):
    """A query did not fit DuckDB's share of memory (the Air, 2026-10-30: 55 document views answered with a stack
    trace). 503 with a sentence: the app shows it and asks again; nothing is lost. Logged once per route, not per poll."""
    route = request.url.path
    if route not in _OUT_OF_MEMORY_SAID:
        _OUT_OF_MEMORY_SAID.add(route)
        logger.error("DuckDB ran out of its memory share on %s: %s", route, str(exc).splitlines()[0])
    return JSONResponse(
        {"detail": "The library is short of memory for this request right now; it will be tried again. "
                   "If this keeps happening, quit other apps or close a library you are not using."},
        status_code=503,
        headers={"Retry-After": "5"},
    )


_OUT_OF_MEMORY_SAID: set[str] = set()


@app.exception_handler(LibraryVolumeNotReachable)
async def _handle_library_volume_not_reachable(_request: Request, exc: LibraryVolumeNotReachable):
    """The disk holding the library is gone (#6311): one typed 503 in words, not a 500 and a stack trace per request."""
    return JSONResponse({"detail": str(exc), "reason": exc.reason, "library": exc.library}, status_code=503)


@app.exception_handler(MultiuserOff)
async def _handle_multiuser_off(_request: Request, exc: MultiuserOff):
    """Accounts are off: a 409 with a name to branch on (`sharing.multiuser-404-is-a-409-in-the-engine`)."""
    return JSONResponse({"detail": exc.detail, "code": "multiuser_off"}, status_code=409)


@app.exception_handler(UndoRefused)
async def _handle_undo_refused(_request: Request, exc: UndoRefused):
    """A step not taken back: a sentence and a machine reason (`safety.undo.refusal-loses-nothing`)."""
    return JSONResponse(exc.refusal_body, status_code=exc.status_code)


@app.exception_handler(LibraryNotFoundError)
async def _handle_library_not_found(
    _request: Request,
    exc: LibraryNotFoundError,
):
    """A request named a library that does not exist: 404, nothing created
    (#5136). Only ``POST /api/library`` creates a library."""
    return JSONResponse(exc.body, status_code=404)


@app.exception_handler(RealLibraryRefused)
async def _handle_real_library_refused(_request: Request, exc: RealLibraryRefused):
    """A dev engine never opens the owner's real projects (#6588): 403, in words, nothing opened."""
    return JSONResponse({"detail": str(exc), "code": LIBRARY_OUTSIDE_DEV_ROOTS}, status_code=403)


@app.exception_handler(ConversionRefusal)
async def _handle_conversion_refusal(_request: Request, exc: ConversionRefusal):
    """#4924: every typed refusal from the source-model conversion, mapped
    once, at the boundary, for every route that can reach one.

    Two kinds arrive here. Most are ordinary refusals a caller should be
    told about plainly -- already converted, nothing to convert, that
    artifact belongs to another document -- and `segment.convert_and_edit`
    is reachable today through the generic `POST /api/actions/invoke` and
    the chat tool path, which catch only not-found, validation and
    authorization, so without this they are 500s.

    The other kind is `ConversionMarkerDangling`, which means the library
    needs repair. Raising on it is right and deliberate -- never a quiet
    fall back to the stored block, which is the page as it was BEFORE its
    owner's first edit. But `_artifact_response` calls `live_geometry` for
    EVERY artifact in every list response, so one dangling marker would
    otherwise turn the artifact list and the document VIEW into a 500 --
    taking out the very page a person would open to put it right. A 409
    that names the artifact and the pass tells them which page it is.
    """
    return JSONResponse({"detail": str(exc)}, status_code=exc.status_code)


@app.exception_handler(authz.AuthorizationError)
async def _handle_bare_authorization_error(request: Request, exc: authz.AuthorizationError):
    """#4917: `ActionRegistry.invoke` checks EVERY id an audited write
    names (`authz.target_ids_from_params`) and raises a bare
    `AuthorizationError` directly on a deny -- unlike the library-path
    DEPENDENCY's own pre-check (`assert_library_write_authorized`, which
    only has a target id when the route names one in the URL, never in a
    JSON body, and wraps its denial in `LibraryAccessDeniedError`). Before
    this handler, that bare exception was UNHANDLED: a 500 on every
    audited write route, for an editor or owner with a per-target deny,
    not a segments-only problem. One handler, at the ASGI boundary, so
    every route gets the fix at once -- never a per-route try/except
    (that would have to be repeated at every write route and inevitably
    miss one), and never caught inside the registry itself (a caller that
    invokes it directly -- workflows, chat tools, their own tests -- must
    keep seeing the real exception).

    Same payload SHAPE as `LibraryAccessDeniedError` (`library_access_denial_payload`),
    read from the request the same way the dependency check does.
    `required` (F4, 2026-09-20 review) comes from `exc.required` -- this
    SAME exception class is also raised for "read access denied", "owner
    access required" and "cannot revoke your own library role", not only
    writes, and each raise site now names what it actually required
    (default "write"); never parsed out of the message string. A library
    path unreachable from the request (should not happen -- every route
    this fires on already required one) falls back to a minimal payload
    with the same two keys rather than a raw 500.
    """
    from fichero_server.api.auth import library_access_denial_payload

    library_path = optional_library_path(request)
    if library_path:
        payload = library_access_denial_payload(
            request, library_path, required=exc.required, detail=str(exc),
        )
    else:
        payload = {"detail": str(exc), "code": "library_access_denied"}
    return JSONResponse(payload, status_code=403)


# Local-host shared-secret authentication (#742). The middleware is attached at
# import, but the token is resolved LAZILY on the first authenticated request —
# the token file (~/Library/Application Support/Fichero/.api-key, mode 0600) is
# written/rotated then, not at import. This keeps a second process that imports
# this module only for its route response models (the CLI — `fichero --help`)
# from calling initialize_token() and fighting the running engine for the
# app.duckdb lock (#2388). Tests can disable auth entirely with
# FICHERO_DISABLE_AUTH=1 before importing this module.
if os.environ.get("FICHERO_DISABLE_AUTH", "").lower() not in {"1", "true", "yes"}:
    from fichero_server.api.auth import attach_auth_middleware, initialize_token

    attach_auth_middleware(app, token_provider=initialize_token)
else:
    from fichero_server.api.auth import attach_auth_disabled_owner

    attach_auth_disabled_owner(app)


# CORS configuration
# Production: Restrict origins to specific domains
# Development: Allow localhost origins
def _get_cors_origins() -> list[str]:
    """Get allowed CORS origins based on environment."""
    env = os.environ.get("FICHERO_ENV", "development").lower().strip()

    if env == "production":
        # Production: Only specific origins (configure via env var)
        allowed = os.environ.get("FICHERO_CORS_ORIGINS", "")
        if allowed:
            return [origin.strip() for origin in allowed.split(",")]
        # Default: no cross-origin in production if not configured
        return []

    # Development: Allow common local development origins
    return [
        "http://localhost:*",
        "http://127.0.0.1:*",
        "https://localhost:*",
        "https://127.0.0.1:*",
        "app://localhost",  # Electron/Tauri apps
    ]


cors_origins = _get_cors_origins()

# Security: Never allow credentials with wildcard origins
# Credentials are only allowed when specific origins are configured
# A GET never runs a model, at any depth (`activity.read.get-runs-no-model`): marked here, refused where a model runs.
from fichero_server.core import no_model_in_get as _no_model_in_get  # noqa: E402

app.add_middleware(_no_model_in_get.NoModelWorkInGet)
# A mutating answer names the audit rows written for it (`undo.one-path.every-answer-names-its-row`).
from fichero_server.actions import answered_rows as _answered_rows  # noqa: E402

app.add_middleware(_answered_rows.NamesItsAuditRows)
_openapi_without_audit_headers = app.openapi


def _openapi_naming_audit_headers() -> dict:
    """The contract declares the audit-row headers on every changing answer, once, here."""
    if app.openapi_schema is None:
        _answered_rows.declare_headers(_openapi_without_audit_headers())
    return app.openapi_schema


app.openapi = _openapi_naming_audit_headers  # type: ignore[method-assign]
_no_model_in_get.install_handler(app)
from fichero_server.core import egress as _egress  # noqa: E402

_egress.install_handler(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=len(cors_origins) > 0 and cors_origins != ["*"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Fichero-Library-Path",
        "X-API-Key",
    ],
    expose_headers=["X-Request-ID", _answered_rows.HEADER, _answered_rows.OMITTED_HEADER],
    max_age=600,
)


@app.middleware("http")
async def _note_first_request(request: Request, call_next):
    """One log line per transport, the first time a request arrives on it (#5868)."""
    from fichero_server.api import transport_diagnostics  # lazy: loads on the first request (#3950)

    transport_diagnostics.note_first_request(request.scope)
    return await call_next(request)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Every response declares nosniff (#4383).

    ``x-content-type-options: nosniff`` stops a browser second-guessing the
    declared content type — relevant because the engine serves rendered
    artifacts and thumbnails to WebKit surfaces, where a sniffed
    text/html-looking body would otherwise execute. Applied as middleware so
    every route — including ones added later — carries it; the contract test
    (test_security_headers_contract.py) FAILS when it is absent, never skips.
    """
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response


@app.middleware("http")
async def _wait_for_the_app_database(request: Request, call_next):
    """Every request but health waits until the app database is open and seeded (`engine.launch.health-answers-before-the-rest`).

    Health answers at once with `starting` naming what is pending; a caller that is not health gets its answer a moment later
    rather than a half-seeded database. The gate is an `Event` on `app.state`, absent (None) outside a running lifespan."""
    ready = getattr(request.app.state, "app_db_ready", None)
    if ready is not None and not ready.is_set() and request.scope.get("path") != "/api/health":
        await ready.wait()
    return await call_next(request)


@app.middleware("http")
async def _observe_first_registry_200(request: Request, call_next):
    """Fire `_first_registry_200_signal` on the app's own readiness leg, and
    track request activity for the after-ready warm-up's idle gate (#4690).

    Cheap: a routed-path string compare, an already-set `Event` check, and a
    monotonic-clock read on every request (the common case, forever). Watches
    `/api/registry` specifically rather than any authenticated 200 for the
    readiness signal — that's the exact leg `EngineReadinessProbe.probe()`
    checks LAST, so seeing it succeed here is the same "the app is ready"
    fact the app itself is polling for, not an earlier approximation of it.
    """
    response = await call_next(request)
    routed_path = request.scope.get("path")
    if (
        not request.app.state.first_registry_200_signal.is_set()
        and routed_path == "/api/registry"
        and response.status_code == 200
    ):
        _mark_first_registry_200(request.app)
    # Health polling never stops, so it must not count as "activity" — only
    # non-health traffic re-arms the idle window the warm-up waits for.
    if routed_path != "/api/health":
        _mark_request_activity(request.app)
    return response


def _library_header_validation_exempt(path: str) -> bool:
    """Routes whose library header must NOT be validated.

    The sandbox grant route exists to EXPAND the allowed set. The app's client
    stamps EVERY request with the current library's header, so when the current
    library is itself unreachable, validating that header would 403 the very
    request that grants access — a chicken-and-egg found live (2026-08-08):
    every folder drop failed with "unexpected response (403) when granting
    folder access" while an ungranted library was current. The sandbox routes
    never read the library header.
    """
    return path.startswith("/api/sandbox/")


@app.middleware("http")
async def validate_library_path_header(request: Request, call_next):
    """Validate library header early, even when dependencies are overridden in tests."""
    if _library_header_validation_exempt(request.url.path):
        return await call_next(request)
    library_path = optional_library_path(request)
    if library_path and not _is_allowed_library_path(library_path):
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=403, content=_rejected_library_path_payload(library_path))
    if not library_path:
        return await call_next(request)
    # The library this request names is the project every model call under it belongs to, so chat and MCP calls meet
    # the project's egress rule (`ai.where.one-egress-gate`, #5368).
    from fichero_server.observability.episodes import set_library

    token = set_library(library_path)
    try:
        return await call_next(request)
    finally:
        _reset_library(token)


def _reset_library(token) -> None:
    from fichero_server.observability.episodes import _episode_library_path

    _episode_library_path.reset(token)


def _is_allowed_library_path(library_path: str) -> bool:
    """Validate that a library path is in an allowed location.

    Allowed roots:
    - ~/Documents
    - ~/Desktop (iCloud-syncable, natural place for libraries)
    - ~/Fichero
    - ~/Dropbox
    - ~/code
    - ~/Library/Application Support
    - ~/Library/Containers/<one container>/Data/Library/Application Support —
      the sandboxed host app's own container, scoped via
      _is_sandbox_container_app_support (NOT the whole Containers tree)
    - ~/Library/Containers/<one container>/Data/tmp/<name>.fichero — New
      Library staging, scoped via is_sandbox_container_library_staging
      (suffix-gated; tmp itself is NOT a root)
    - ~/Library/CloudStorage (Box/Dropbox/iCloud provider roots)
    - ~/Library/Mobile Documents/com~apple~CloudDocs — iCloud Drive AND
      iCloud-synced Documents/Desktop physically live here
    - test temp dirs under /var/folders and /private/var/folders (macOS)
    - /tmp and /private/tmp — Linux CI and macOS sandbox pytest tmp_path
    - FICHERO_LIBRARY_ALLOWED_ROOTS entries for remote/server deployments
    - security-scoped bookmark grants held by this engine process
    - exact packages the owner opened via POST /api/registry/add this process
      (#5464: a project the app has open is never refused by its own engine)

    Symlink tolerance: when "Desktop & Documents in iCloud" is ON, ~/Documents
    is a symlink into ~/Library/Mobile Documents/com~apple~CloudDocs/Documents.
    Path.resolve() follows that symlink, moving the path outside the literal
    ~/Documents root. We therefore test BOTH the resolved path and the
    un-resolved (expanded) path against the allowed roots and allow if EITHER
    is under an allowed root — so ~/Documents/... passes whether or not it is
    symlinked into iCloud, and the iCloud root catches the resolved form.
    """
    try:
        expanded = Path(library_path).expanduser()
    except Exception:
        return False

    # Use the expanded (un-resolved) suffix so a symlinked or not-yet-created
    # .fichero package still reads as a .fichero package.
    if expanded.suffix != ".fichero":
        return False
    # #6588: a dev engine never serves the owner's real projects, not even one the app it serves has open.
    from fichero_server.security.real_data_guard import library_refusal

    if library_refusal(library_path):
        return False

    if _is_allowed_local_path(library_path):
        return True
    # #5464: after a restart the owner's allowance comes back from the global DB (loaded once).
    from fichero_server.api.routes.library.registry import ensure_owner_opened_packages_loaded

    ensure_owner_opened_packages_loaded()
    return is_owner_opened_package(library_path)


def get_library_database(
    request: Request,
    x_fichero_library_path: str = Depends(require_library_path),
) -> Database:
    """FastAPI dependency to get the database for the current library package.

    A plain ``def`` (#5257): the FIRST request for a library opens it (connect, migrations,
    ~6 s for a large library), and as an ``async def`` that ran on the event loop -- every other
    request, the app's readiness probe included, waited behind it. FastAPI runs a plain ``def``
    dependency in its thread pool; the manager's lock still makes one open per library.

    Extracts library path from X-Fichero-Library-Path header and returns
    the appropriate Database instance.

    Args:
        x_fichero_library_path: Path to .fichero package (e.g., /Users/name/MyLibrary.fichero)

    Returns:
        Database instance for this library

    Raises:
        HTTPException: If library path header is missing or invalid
    """
    return _get_library_database_for_access(
        request,
        x_fichero_library_path,
        write=False,
    )


def get_library_database_for_write(
    request: Request,
    x_fichero_library_path: str = Depends(require_library_path),
) -> Database:
    """FastAPI dependency to get the database for mutating library routes."""
    # TODO(#1848): non-registry mutating routes are now AUTHZ-gated, but most
    # still do not write ActionAudit rows; track under the audited-action-layer epic.
    return _get_library_database_for_access(
        request,
        x_fichero_library_path,
        write=True,
    )


def get_library_database_for_named_write(
    request: Request,
    x_fichero_library_path: str = Depends(require_library_path),
) -> Database:
    """For a write whose body names what it touches and whose handler runs a registry action: the action checks each named id (and
    the library itself when it names none), so a person shared one folder can write on that folder and nowhere else (#6325 O2)."""
    return _get_library_database_for_access(request, x_fichero_library_path, write=True, named=[])


def _get_library_database_for_access(
    request: Request,
    x_fichero_library_path: str,
    *,
    write: bool,
    named: list[str | None] | None = None,
) -> Database:
    if not x_fichero_library_path:
        raise HTTPException(
            status_code=400,
            detail="Missing X-Fichero-Library-Path header. Please open a library document first.",
        )

    if not _is_allowed_library_path(x_fichero_library_path):
        raise LibraryAccessDeniedError(_rejected_library_path_payload(x_fichero_library_path))

    _bootstrap_legacy_library_owner_if_needed(request, x_fichero_library_path)

    if write:
        assert_library_write_authorized(request, x_fichero_library_path, named=named)
    else:
        assert_library_read_authorized(request, x_fichero_library_path)

    try:
        db = db_manager.get_database(x_fichero_library_path)
        logger.debug(f"Using database for library: {x_fichero_library_path}")
        return db
    except LibraryNotFoundError:
        # #5136: a missing library is refused, never created; the handler answers 404 with the case and drive.
        raise
    except RealLibraryRefused as e:
        raise LibraryAccessDeniedError({"detail": str(e), "code": LIBRARY_OUTSIDE_DEV_ROOTS}) from e
    except Exception as e:
        logger.error(f"Failed to get database for {x_fichero_library_path}: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to access library database: {str(e)}"
        )


def _bootstrap_legacy_library_owner_if_needed(
    request: Request,
    library_path: str,
) -> None:
    """Backfill owner ACL rows for legacy libraries on first trusted owner access.

    Older libraries predate multi-user ACL rows. Once remote pairing enables
    ``FICHERO_MULTIUSER``, those libraries should still open for the Mac owner
    and for owner-paired devices. We only bootstrap when:

    - multi-user auth is enabled,
    - the library currently has no ACL role rows,
    - and the caller is a trusted owner (session/device owner user or the
      loopback bootstrap path with exactly one active owner).
    """
    from fichero_server.security import authz
    from fichero_server.db.app import get_app_db

    if not authz.multiuser_enabled():
        return

    normalized_path = authz.normalize_library_path(library_path)
    if normalized_path is None:
        return

    app_db = get_app_db()
    if app_db.list_library_roles(normalized_path):
        return

    owner_user = getattr(getattr(request, "state", None), "user", None)
    if owner_user is not None and not getattr(owner_user, "is_owner", False):
        owner_user = None

    if owner_user is None and getattr(getattr(request, "state", None), "bootstrap_auth", False):
        owners = [
            candidate
            for candidate in app_db.list_users()
            if candidate.is_owner and candidate.active
        ]
        if len(owners) == 1:
            owner_user = owners[0]

    if owner_user is None:
        return

    if authz.ensure_owner_role(owner_user, normalized_path):
        logger.info("Bootstrapped legacy library owner for %s", normalized_path)


def _route_filters_by_grants(request: Request) -> bool:
    """Whether the route being served is on the list that filters its rows per document (`authz.SCOPED_LIBRARY_READ_ROUTES`)."""
    from fichero_server.security import authz

    endpoint = getattr(getattr(request, "scope", {}).get("route"), "endpoint", None)
    if endpoint is None:
        return False
    return f"{getattr(endpoint, '__module__', '')}:{getattr(endpoint, '__name__', '')}" in authz.SCOPED_LIBRARY_READ_ROUTES


def _caller_is_scoped(request: Request, library_path: str | None) -> bool:
    """Shared a folder of the library, not the library: the health probe gives them the general answer, never a count of
    the whole project."""
    from fichero_server.security import authz

    return bool(library_path) and authz.is_scoped(getattr(getattr(request, "state", None), "user", None), library_path)


def assert_library_read_authorized(
    request: Request,
    library_path: str,
    target_id: str | None = None,
    *,
    named: list[str | None] | None = None,
) -> None:
    """Authorize a user-initiated request before touching a library path. `named`: the ids a handler read from the BODY
    (None: the whole library); they replace the path and query ids, which a caller can set to anything (#6320)."""
    from fichero_server.security import authz
    from fichero_server.api.auth import library_access_denial_payload

    if getattr(getattr(request, "state", None), "bootstrap_auth", False):
        return

    user = getattr(getattr(request, "state", None), "user", None)
    # Every id the request names, not only the first (#5180); none -> the library itself.
    targets = named if named is not None else (
        [target_id] if target_id is not None else (authz.target_ids_from_request(request) or [None]))
    try:
        for target in targets:
            authz.assert_can_read(user, library_path, target)
        if None in targets and authz.is_scoped(user, library_path) and not _route_filters_by_grants(request):
            # Shared a folder, not the project: a read of the whole library (search, entities, chat, exports, counts,
            # Activity) is refused unless the route lists only what they may open (`authz.SCOPED_LIBRARY_READ_ROUTES`,
            # fail closed, #5967, review 704). The words name nothing.
            raise authz.AuthorizationError("read access denied", required="read")
    except authz.AuthorizationError as exc:
        raise LibraryAccessDeniedError(
            library_access_denial_payload(
                request,
                library_path,
                required="read",
                detail=str(exc),
            )
        ) from exc


def assert_library_reads_every(request: Request, library_path: str, named: list[str | None], scope: Callable[[], Sequence[str]]) -> None:
    """A read of the documents a body names: each named id (None: the whole library), then every document `scope()` lists
    under them, so a page denied inside a readable folder is refused too. Refused whole, never quietly cut down."""
    from fichero_server.api.auth import library_access_denial_payload
    from fichero_server.security import authz

    assert_library_read_authorized(request, library_path, named=named)
    if getattr(getattr(request, "state", None), "bootstrap_auth", False):
        return
    if not authz.page_walk_needed(getattr(getattr(request, "state", None), "user", None), library_path):
        return
    if authz.is_library_owner(getattr(getattr(request, "state", None), "user", None), library_path):
        return  # the owner's lists do not turn off because one page is restricted (#6325 item 6); the page itself stays theirs only if named
    try:
        authz.assert_can_read_every(getattr(getattr(request, "state", None), "user", None), library_path, scope(), bootstrap=False)
    except authz.AuthorizationError as exc:
        raise LibraryAccessDeniedError(
            library_access_denial_payload(request, library_path, required="read", detail=str(exc))) from exc


def assert_library_write_authorized(
    request: Request,
    library_path: str,
    target_id: str | None = None,
    *,
    named: list[str | None] | None = None,
) -> None:
    """Authorize a user-initiated mutation before touching a library DB. `named`: the ids a handler read from the BODY (see
    `assert_library_read_authorized`)."""
    from fichero_server.security import authz
    from fichero_server.api.auth import library_access_denial_payload

    if getattr(getattr(request, "state", None), "bootstrap_auth", False):
        return

    user = getattr(getattr(request, "state", None), "user", None)
    # Every id the request names, not only the first (#5180); none -> the library itself.
    targets = named if named is not None else (
        [target_id] if target_id is not None else (authz.target_ids_from_request(request) or [None]))
    try:
        for target in targets:
            authz.assert_can_write(user, library_path, target)
    except authz.AuthorizationError as exc:
        raise LibraryAccessDeniedError(
            library_access_denial_payload(
                request,
                library_path,
                required="write",
                detail=str(exc),
            )
        ) from exc


def assert_library_writes_every(request: Request, library_path: str, named: list[str | None], scope: Callable[[], Sequence[str]]) -> None:
    """The write twin of `assert_library_reads_every`: each named id, then every document `scope()` lists, must be writable."""
    from fichero_server.security import authz

    assert_library_write_authorized(request, library_path, named=named)
    if getattr(getattr(request, "state", None), "bootstrap_auth", False):
        return
    if not authz.page_walk_needed(getattr(getattr(request, "state", None), "user", None), library_path, write=True):
        return
    if pages := list(scope()):  # the shared choke point, one answer per page; refused whole
        assert_library_write_authorized(request, library_path, named=pages)


def documents_under(db: Any, target_id: str | None) -> list[str]:
    """The live documents a read or write of `target_id` reaches: the folder and everything under it, or (None or empty) every
    live document, as the exporters read an empty id."""
    from fichero_server.db.document_tree import live_document_rows
    from fichero_server.recipes.runner import folder_scope

    if not target_id:
        return list(live_document_rows(db))
    try:
        return sorted(folder_scope(db, target_id))
    except LookupError:  # not a live document: the route says so itself
        return []


def input_document_ids(inputs: dict | None) -> list[str]:
    """The documents a free-form workflow `inputs` dict names at its top level (what a run reads or writes)."""
    out: list[str] = []
    for key in ("selected_doc_ids", "doc_ids", "document_ids", "doc_id", "document_id"):
        value = (inputs or {}).get(key)
        out += [str(v) for v in (value if isinstance(value, (list, tuple)) else [value]) if v]
    return out


def owner_check(request: Request | None, library_path: str) -> None:
    """The library's owner only (bootstrap included); anyone else is refused with the same 403 a missing role gives (#6320)."""
    from fichero_server.api.auth import library_access_denial_payload
    from fichero_server.security import authz

    if request is None or getattr(getattr(request, "state", None), "bootstrap_auth", False):
        return
    try:
        authz.require_owner(getattr(getattr(request, "state", None), "user", None), library_path)
    except authz.AuthorizationError as exc:
        raise LibraryAccessDeniedError(
            library_access_denial_payload(request, library_path, required="owner", detail=str(exc))) from exc


async def read_check(request: Request, library_path: str, db: Any, ids: Sequence[str | None], *, deep: bool = True) -> None:
    """Off the event loop (for a scoped caller it is a folder walk and one lookup per page): every id the BODY names, with
    everything under it, is readable by the caller. An empty or missing id is the whole project."""
    import asyncio

    if request is None:  # an in-process call, not a request (a request always brings it)
        return
    named = [i or None for i in ids] or [None]
    await asyncio.to_thread(assert_library_reads_every, request, library_path, named,
                            lambda: [d for i in named for d in (documents_under(db, i) if deep else ([i] if i else []))])


async def write_check(request: Request, library_path: str, db: Any, ids: Sequence[str | None], *, deep: bool = True) -> None:
    """`read_check` for a route that writes: every document the body reaches must be writable."""
    import asyncio

    if request is None:
        return
    named = [i or None for i in ids] or [None]
    await asyncio.to_thread(assert_library_writes_every, request, library_path, named,
                            lambda: [d for i in named for d in (documents_under(db, i) if deep else ([i] if i else []))])


async def recipe_check(request: Request | None, library_path: str | None, db: Any, workflow: Any) -> None:
    """The one check before any recipe starts a run (execute, read-again, chains, batches, schedules). `workflow` is a recipe or its id.
    The pages its nodes name must be writable; and a caller whose reads differ page by page may not start one whose source names no
    page, or whose step writes to a path (`run_scope.recipe_hazard`). Owner, bootstrap and a plain editor are not touched (#6325, H1-H3)."""
    if request is None or not library_path:
        return
    if isinstance(workflow, str):
        from fichero_server.workflows.default_workflows import resolve_default_workflow
        from fichero_server.workflows.workflow_store import WorkflowStore

        workflow = WorkflowStore(db).get(workflow) or resolve_default_workflow(workflow)
    if workflow is None:
        return  # not found: the route says so
    from fichero_server.api.auth import library_access_denial_payload
    from fichero_server.workflows.run_scope import node_document_ids, recipe_hazard, with_sub_workflows
    from fichero_server.workflows.subworkflow import sub_workflow_resolver_for_db

    nodes = with_sub_workflows(workflow.nodes, sub_workflow_resolver_for_db(db))  # a `sub_workflow` step runs its child's steps
    if pages := node_document_ids(nodes):
        await write_check(request, library_path, db, pages)
    if document_reader(request, library_path) is not None and (why := recipe_hazard(nodes)):
        raise LibraryAccessDeniedError(library_access_denial_payload(request, library_path, required="read", detail=why))


def recipe_save_check(request: Request | None, library_path: str | None, db: Any, nodes: Any) -> None:
    """The hazard half of `recipe_check`, at the save: a schedule or a file watcher fires its recipe with no caller to check, so a caller
    whose reads differ page by page may not save a recipe whose source names no page or whose step writes a path (#6325, review 8 item 4)."""
    if request is None or not library_path or document_reader(request, library_path) is None:
        return
    from fichero_server.api.auth import library_access_denial_payload
    from fichero_server.workflows.run_scope import recipe_hazard, with_sub_workflows
    from fichero_server.workflows.subworkflow import sub_workflow_resolver_for_db

    if why := recipe_hazard(with_sub_workflows(nodes, sub_workflow_resolver_for_db(db))):
        raise LibraryAccessDeniedError(library_access_denial_payload(request, library_path, required="read", detail=why))


async def run_check(request: Request, library_path: str | None, db: Any, thread_ids: Sequence[str | None], *, write: bool) -> None:
    """A caller whose reads differ page by page may see a run's state, or act on it, only if they read (write) every page its record
    names (`run_document_ids`). A run whose record names no page, or whose recipe has a source that reads by a word or a name or a
    step that writes a path (`run_scope.recipe_hazard`), is refused to such a caller: the run holds text no page test can cover
    (#6325, H1/H8/N6, review 8 item 1). The record does not say who started a run, so the starter is not let through."""
    if request is None or not library_path or document_reader(request, library_path) is None:
        return  # nothing can differ for this caller: no lookup, no walk
    from fichero_server.workflows.activity import get_activity_tracker
    from fichero_server.api.auth import library_access_denial_payload
    from fichero_server.workflows.run_scope import node_document_ids, recipe_hazard, run_document_ids, with_sub_workflows
    from fichero_server.workflows.subworkflow import sub_workflow_resolver_for_db

    store = get_activity_tracker(str(db.path)).store
    pages: list[str] = []
    for thread_id in dict.fromkeys(t for t in thread_ids if t):
        if (run := await store.get_workflow_run(thread_id)) is None:
            continue
        nodes = with_sub_workflows((getattr(run, "workflow_snapshot", None) or {}).get("nodes"), sub_workflow_resolver_for_db(db))
        run_pages = list(dict.fromkeys([*run_document_ids(run), *node_document_ids(nodes)]))
        if not run_pages or (why := recipe_hazard(nodes)):
            raise LibraryAccessDeniedError(library_access_denial_payload(
                request, library_path, required="write" if write else "read",
                detail=why if run_pages else "This run names no page on its record, so no page you may read can be tested against it."))
        pages += run_pages
    if pages:
        await (write_check if write else read_check)(request, library_path, db, list(dict.fromkeys(pages)))


async def run_routes_checked(request: Request, library_path: str | None = Depends(optional_library_path)) -> None:
    """A router-level dependency for the run routes: the one named by `{thread_id}` (a read for GET, a write otherwise)."""
    if thread_id := request.path_params.get("thread_id"):
        if library_path and document_reader(request, library_path) is not None:
            await run_check(request, library_path, db_manager.get_database(library_path), [thread_id], write=request.method not in ("GET", "HEAD"))


def document_reader(request: Request | None, library_path: str | None) -> Callable[[str], bool] | None:
    """`may_read` for a retrieval or a tool that lists documents: None when every document is readable to this caller
    (bootstrap, multi-user off, or no override or scope that could differ), else a per-document test (#6320)."""
    from fichero_server.security import authz

    state = getattr(request, "state", None)
    user = getattr(state, "user", None)
    if request is None or getattr(state, "bootstrap_auth", False) or not authz.page_walk_needed(user, library_path) or authz.reads_every_gated_page(user, library_path):
        return None
    return lambda doc_id: bool(readable_documents(request, library_path, [doc_id]))


def entity_visible(may_read: Callable[[str], bool] | None, entity: Any) -> bool:
    """An entity drawn only from pages the caller may not read is hidden; one with no source page stays visible
    (`source.rights.claims-with-only-denied-evidence-are-hidden`, #6320). `may_read` is `document_reader`'s answer."""
    docs = entity.source_document_ids
    return may_read is None or not docs or any(may_read(d) for d in docs)


def claim_visible(may_read: Callable[[str], bool] | None, claim: Any) -> bool:
    """A claim resting on a page the caller may not read is hidden; one with no source page stays visible (#6320)."""
    return may_read is None or not claim.source_document_id or may_read(claim.source_document_id)


def whole_library_reader_only(request: Request, library_path: str | None = Depends(optional_library_path)) -> None:
    """A dependency for a route that sums or walks the whole library's claims or entities (counts, centrality, paths,
    co-occurrence): refused to a caller whose reads differ page by page, because a count or a path cannot be filtered
    after the fact. Fails closed (#6320)."""
    from fichero_server.api.auth import library_access_denial_payload
    from fichero_server.security import authz

    if document_reader(request, library_path) is not None and not authz.is_library_owner(getattr(request.state, "user", None), library_path):
        raise LibraryAccessDeniedError(library_access_denial_payload(
            request, library_path, required="read", detail="read access denied"))


def editor_or_owner_only(request: Request, library_path: str | None = Depends(optional_library_path)) -> None:
    """A dependency for a route that spends the owner's keys or uses the network (model comparison, web search, browser): a
    viewer is refused; an editor, the owner and the single-user app pass (#6325 owner ruling)."""
    from fichero_server.api.auth import library_access_denial_payload
    from fichero_server.security import authz

    state = getattr(request, "state", None)
    if getattr(state, "bootstrap_auth", False) or authz.can_write(getattr(state, "user", None), library_path):
        return
    raise LibraryAccessDeniedError(library_access_denial_payload(
        request, library_path, required="write", detail="write access required"))


def readable_documents(request: Request | None, library_path: str | None, scope: list[str]) -> list[str]:
    """The documents in `scope` this caller may read, in order (#5135; shared by every list route, #5180).

    The same decision as the router's single-target read check
    (`assert_library_read_authorized` -> `authz.assert_can_read`), taken per document: a
    bootstrap (owner, loopback) caller reads everything, and so does every caller when the
    library is not multi-user, where `authz` answers before touching any table.
    """
    from fichero_server.security import authz

    state = getattr(request, "state", None)
    if getattr(state, "bootstrap_auth", False):
        return list(scope)
    user = getattr(state, "user", None)
    return [doc_id for doc_id in scope if authz.can_read(user, library_path, doc_id)]


def readable_rows(
    request: Request,
    x_fichero_library_path: str | None = Depends(optional_library_path),
):
    """A dependency for every route that lists DOCUMENT rows (#5180): `keep(rows)` answers the
    rows this caller may read, in order, and how many were left out. A per-document deny reaches a
    listing as it reaches a read; a list is filtered and counted, never refused wholesale (#5135).

    ponytail: one `can_read` per row -- free when multi-user is off or the caller has no override
    (authz answers before any lookup); an ancestor walk per row otherwise. Batch the walk if a
    large library with overrides shows it."""

    def keep(rows: list) -> tuple[list, int]:
        allowed = set(readable_documents(request, x_fichero_library_path, [row.id for row in rows]))
        kept = [row for row in rows if row.id in allowed]
        return kept, len(rows) - len(kept)

    return keep


# Health check endpoint
@app.get("/api/clients", response_model=client_presence.ConnectedClientsResponse)
async def connected_clients():
    """Which client surfaces have talked to this engine this session.

    App-wide (no library header): feeds the Sharing pane's "Connected
    clients" list (Daniel, 2026-08-27). Presence, not authorization —
    names and timestamps only.
    """
    return client_presence.ConnectedClientsResponse(
        clients=[
            client_presence.ClientPresenceEntry.model_validate(row)
            for row in client_presence.snapshot()
        ]
    )


# Notable frameworks whose live versions the About box's "Built with" shows —
# DERIVED from the engine env, never hard-typed (Daniel). Keys are lowercased
# pip distribution names; the UI looks up by that.
_NOTABLE_DISTRIBUTIONS = (
    "fastapi", "starlette", "uvicorn", "pydantic", "duckdb", "lancedb",
    "langchain", "langgraph", "mcp", "spacy", "kreuzberg", "pymupdf",
    "pypdfium2", "pillow", "opencv-python-headless", "fastembed", "numpy",
    "httpx", "jinja2", "rdflib",
)


@functools.lru_cache(maxsize=1)
def _static_dependency_versions() -> dict[str, str]:
    """Installed versions of the notable frameworks — a lib absent from this
    env is simply omitted (the About box then shows it with no version, never a
    wrong one). Cached: these do not change during a process's life."""
    versions: dict[str, str] = {}
    for dist in _NOTABLE_DISTRIBUTIONS:
        try:
            versions[dist.lower()] = package_version(dist)
        except PackageNotFoundError:
            # Legitimately not installed in this env -- the expected case
            # `package_version` itself documents raising for. Debug, not a
            # warning: this is not a problem, just an absent optional dep.
            logger.debug("dependency %r not installed; omitting its version", dist)
        except Exception as exc:  # noqa: BLE001 -- anything else IS unexpected
            logger.warning("could not read version for %r: %s", dist, exc)
    return versions


#: How long health holds the provisioned-runtime versions it last read: the app polls health continuously, and each
#: read touches the disk (metadata files) while a model loads (#5843).
_DEPENDENCY_VERSIONS_HELD_SECONDS = 30.0
_held_dependencies: tuple[float, dict[str, str]] | None = None


def _dependency_versions() -> dict[str, str]:
    """Health's dependency versions, held for `_DEPENDENCY_VERSIONS_HELD_SECONDS` (provisioning mid-session shows
    within that)."""
    global _held_dependencies
    now = time.monotonic()
    if _held_dependencies is None or now - _held_dependencies[0] > _DEPENDENCY_VERSIONS_HELD_SECONDS:
        _held_dependencies = (now, _read_dependency_versions())
    return dict(_held_dependencies[1])


def _read_dependency_versions() -> dict[str, str]:
    """Static deps plus the runtime-provisioned venvs (mlx-*, kraken), which
    live OUTSIDE this process — read from their recorded metadata when present."""
    deps = dict(_static_dependency_versions())
    try:
        from fichero_server.llm.mlx_runtime import get_mlx_runtime

        status = get_mlx_runtime().versions()  # versions only: status() walks the whole runtime (#5228)
        for meta_key, dist in (
            ("mlx_lm_version", "mlx-lm"),
            ("mlx_vlm_version", "mlx-vlm"),
            ("mlx_whisper_version", "mlx-whisper"),
        ):
            value = status.get(meta_key)
            if value:
                deps[dist] = str(value)
    except Exception as exc:  # noqa: BLE001 -- status() has no single documented
        # failure mode (file I/O, missing runtime dir, etc.); the common case
        # is simply "not provisioned", so debug rather than warn.
        logger.debug("mlx runtime status unavailable: %s", exc)
    try:
        # #4959, 2026-09-20: Kraken is bundled now (a STATIC dep, like the
        # rest of `_static_dependency_versions()`), not runtime-provisioned
        # — kept in this try/except only because status() still does an
        # import-check, which can legitimately fail on a broken build.
        from fichero_server.llm.kraken_runtime import is_installed

        kraken_version = package_version("kraken") if is_installed() else None  # metadata only: runtime_status() imports scipy (#8258)
        if kraken_version:
            deps["kraken"] = str(kraken_version)
    except Exception as exc:  # noqa: BLE001 -- same reasoning as the mlx branch above
        logger.debug("kraken runtime status unavailable: %s", exc)
    return deps


@app.get("/api/health", response_model=HealthResponse)
async def health_check(
    request: Request,
    x_fichero_library_path: str | None = Depends(optional_library_path),
    x_fichero_client_nonce: str | None = Header(
        None, alias="X-Fichero-Client-Nonce"
    ),
    nonce: str | None = None,
) -> HealthResponse:
    """Health check endpoint -- answered on the event loop, never queued behind other work (#5228).

    At launch the app sends ~350 requests at once; a thread-pool health check waited behind all of
    them (7-9 s measured), and the app's readiness waits on health. Everything here is cheap except
    reading an OPEN library's count, which goes to the thread pool.
    """
    failed = getattr(request.app.state, "app_database_error", None)
    if failed:  # not ready: the engine is about to exit, and says why (#8045)
        return HealthResponse(
            status="unhealthy", error=f"app database failed: {failed}", dependencies={"app_database": f"failed: {failed}"}
        )
    if x_fichero_library_path and db_manager.is_open(x_fichero_library_path):
        from starlette.concurrency import run_in_threadpool

        answer = await run_in_threadpool(
            _health_sync, request, x_fichero_library_path, x_fichero_client_nonce, nonce
        )
    else:
        answer = _health_sync(request, x_fichero_library_path, x_fichero_client_nonce, nonce)
    answer.starting = list(getattr(request.app.state, "starting", []))  # what is still opening, from memory (`engine.launch.health-answers-before-the-rest`)
    return answer


def _health_sync(
    request: Request,
    x_fichero_library_path: str | None,
    x_fichero_client_nonce: str | None,
    nonce: str | None,
) -> HealthResponse:
    """Health check endpoint.

    If library path is provided, returns stats for that library.
    Otherwise, returns general backend health.
    """
    from fichero_server.models import Document

    if x_fichero_library_path and (not _may_see_library_health(request) or _caller_is_scoped(request, x_fichero_library_path)):
        # Health is unauthenticated so the app can poll before it has a token, but a library's
        # document count and its path on the host's disk are not for an anonymous network caller
        # (#5349). They get the general answer, as if they had named no library.
        x_fichero_library_path = None
    if x_fichero_library_path:
        if not _is_allowed_library_path(x_fichero_library_path):
            raise LibraryAccessDeniedError(_rejected_library_path_payload(x_fichero_library_path))
        assert_library_read_authorized(request, x_fichero_library_path)
        # Library-specific health check -- but NEVER a library open, and never every row (#5257).
        # The app's probe and heartbeat carry the library header on every call: this opened the
        # library (~6 s for a large one, the whole launch waiting on it) and hydrated EVERY document
        # to count them, on each poll. A library not open yet is reported as such; an open one is
        # counted with a query.
        from pathlib import Path as _Path

        if not _Path(x_fichero_library_path).expanduser().exists():
            # A project that is not here (a caller's stale default): the engine is healthy, and says so without
            # repeating the path or naming a route (`contract.health-with-no-project`, #5679).
            return _general_health(request, nonce or x_fichero_client_nonce, PROJECT_NOT_HERE)
        if _Path(x_fichero_library_path).expanduser().is_dir() and not db_manager.is_open(x_fichero_library_path):
            return _with_server_proof(
                HealthResponse(
                    status="healthy",
                    library_path=x_fichero_library_path,
                    backend_version=_ENGINE_VERSION,
                    contract=_CONTRACT_IDENTITY,
                    dependencies=_dependency_versions(),
                ),
                nonce or x_fichero_client_nonce,
            )
        try:
            db = db_manager.get_database(x_fichero_library_path)
            # The committed count, never behind a writer's transaction gate (`engine.health-answers-under-load`, #6178).
            doc_count = db.count_committed(Document, deleted_at=None)
            return _with_server_proof(
                HealthResponse(
                    status="healthy",
                    library_path=x_fichero_library_path,
                    database=str(db.path),
                    document_count=doc_count,
                    backend_version=_ENGINE_VERSION,
                    contract=_CONTRACT_IDENTITY,
                    dependencies=_dependency_versions(),
                    # #4983 phase 1: schema-migration failures recorded on
                    # THIS cached `Database` instance — empty for a healthy
                    # migration run, or for a library not yet reopened since
                    # this process last ran the migrations.
                    migration_failures=[
                        MigrationFailureResponse(
                            migration=f.migration,
                            error_type=f.error_type,
                            message=_redact_local_path(f.message, db.path),
                            occurred_at=f.occurred_at,
                        )
                        for f in db.migration_failures
                    ],
                ),
                nonce or x_fichero_client_nonce,
            )
        except Exception as e:
            return _with_server_proof(
                HealthResponse(
                    status="unhealthy",
                    library_path=x_fichero_library_path,
                    error=str(e),
                    backend_version=_ENGINE_VERSION,
                    contract=_CONTRACT_IDENTITY,
                ),
                nonce or x_fichero_client_nonce,
            )
    return _general_health(request, nonce or x_fichero_client_nonce, NO_PROJECT)


#: What health says about the project when it reports for the engine alone (#5679).
NO_PROJECT = "No project is selected."
PROJECT_NOT_HERE = "The project this caller names is not on this Mac; choose one."


def _general_health(request: Request, nonce: str | None, project_note: str) -> HealthResponse:
    """The engine's own health, with a word on the project it could not report on."""
    return _with_server_proof(
        HealthResponse(
            status="healthy",
            project_note=project_note,
            backend_version=_ENGINE_VERSION,
            contract=_CONTRACT_IDENTITY,
            active_libraries=db_manager.active_count,
            remote_backend=build_remote_backend_status().as_dict(),
            engine_pid=os.getpid(),
            # Which app this engine belongs to -- to a same-machine caller only: a bundle path
            # is local disk layout, and a remote caller gets nothing of it.
            engine_owner=_engine_owner_for(request),
            launch_nonce=os.environ.get("FICHERO_LAUNCH_NONCE") or None,
            dependencies=_dependency_versions(),
        ),
        nonce,
    )


def _redact_local_path(message: str, db_path) -> str:
    """Strip this library's local filesystem path out of an error message
    before it reaches an API response (#4983 item 4).

    The server may be remote (`no-local-paths-server-may-be-remote`): a
    caller across the network gets nothing about the engine's own disk
    layout. DuckDB's own exception text CAN embed the full path (verified:
    opening a missing file raises `IOException('IO Error: Cannot open
    file "/abs/path/x.duckdb": ...')`). The full, unredacted text still
    reaches the server LOG via `logger.error` in
    `db/migrations/schema.py` — only the API response is scrubbed.
    """
    from pathlib import Path

    path = Path(db_path)
    redacted = message.replace(str(path), "<library>")
    redacted = redacted.replace(str(path.parent), "<library>")
    return redacted


def _may_see_library_health(request: Request) -> bool:
    """A same-machine caller, or one presenting a live device or session token (#5349)."""
    from fichero_server.api.auth import (
        _authenticate_device_token,
        _authenticate_session_token,
        _is_loopback_request,
    )

    if _is_loopback_request(request):
        return True
    raw = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not raw:
        return False
    try:
        _user, device, detail = _authenticate_device_token(raw)
        if device is not None and detail is None:
            return True
        return _authenticate_session_token(raw)[0] is not None
    except Exception:
        return False


def _engine_owner_for(request: Request) -> str | None:
    """`engine_owner` for a loopback caller (UDS, in-process, 127.0.0.1); None otherwise."""
    from fichero_server.api.auth import _is_loopback_request
    from fichero_server.api.uds_claim import engine_owner

    return engine_owner() if _is_loopback_request(request) else None


#: Packages imported by NAME only when a feature runs, so a missing one is silent until then (#5384).
_REQUIRED_BY_NAME = {
    "lxml": "reading and writing PAGE, ALTO and TEI",
    "cv2": "image preparation (crop, split, straighten)",
    "iso639": "setup's language search",
}


def _runtime_probes() -> dict[str, tuple[Callable[[], bool], str]]:
    """The runtimes recipe steps need, each by the availability check its own code path uses (#5493).

    Health once said nothing was missing while kraken, spaCy and iso639 were all absent and every
    recipe run failed for want of them. These are the checks the steps themselves refuse on.
    """
    from fichero_server.llm import kraken_runtime, local_models

    return {
        "kraken": (kraken_runtime.is_installed, "finding and reading lines (Kraken)"),
        "spacy": (local_models._spacy_runtime_available, "people and places, and the grammar gate (spaCy)"),
    }


#: Route groups the app cannot work without; readiness checks the route table has each (#4874).
_REQUIRED_ROUTES = ("/api/documents", "/api/search", "/api/segments", "/api/projects")


def _missing_routes() -> list[str]:
    """The required route groups the route table does not serve. Matches paths against the table already
    loaded: no handler runs, no database or library is touched."""
    from starlette.routing import Match

    def served(path: str) -> bool:
        scope = {"type": "http", "path": path, "method": "GET", "root_path": "", "query_string": b"", "headers": []}
        return any(route.matches(scope)[0] != Match.NONE for route in app.routes)

    return [path for path in _REQUIRED_ROUTES if not served(path)]


@functools.lru_cache(maxsize=1)
def _missing_required_modules() -> list[str]:
    """Each package or runtime this engine cannot find, with what needs it (checked without importing
    them: health answers on the event loop, #5228)."""
    import importlib.util

    missing = [f"{m} (needed for {what})" for m, what in _REQUIRED_BY_NAME.items() if importlib.util.find_spec(m) is None]
    missing += [f"{name} (needed for {what})" for name, (probe, what) in _runtime_probes().items() if not probe()]
    return sorted(missing + _missing_spacy_pipelines())


def _missing_spacy_pipelines() -> list[str]:
    """The bundled pipelines (the ones the grammar gate and people/places fall back to) that are
    neither in the model store nor installed."""
    import importlib.util

    from fichero_server.knowledge.spacy_svo import MODELS
    from fichero_server.llm.local_models import spacy_pipeline_path

    # find_spec, not the steps' spacy_pipeline_available: that lists installed models by importing
    # spaCy (~2 s), which health must not do in every engine, the shipped one included (#5493, #5228).
    return [
        f"{name} (needed for people and places in {lang!r} sources)"
        for lang, name in MODELS.items()
        if spacy_pipeline_path(name) is None and importlib.util.find_spec(name) is None
    ]


def _reset_dependency_report() -> None:
    """Forget the cached answer so the next health call checks again (tests)."""
    _missing_required_modules.cache_clear()


def _sharing_health():
    """The sharing block from the last background reading: health never opens the app database or runs Tailscale (#8258)."""
    from fichero_server.security.sharing_report import health_block

    return health_block()


def _with_server_proof(response: HealthResponse, nonce: str | None) -> HealthResponse:
    """Attach HMAC(server bootstrap secret, nonce) when the client asks. Every health answer passes
    through here, so it also names any missing required package (#5384)."""
    from fichero_server import startup_warnings
    from fichero_server.core import failure_ledger
    from fichero_server.models import DegradedFailure

    response.sharing = _sharing_health()  # `sharing.health-reports-sharing`: every answer, with or without a project
    response.missing_dependencies = _missing_required_modules()
    response.device_token_migration_error = device_token_migration_error()
    response.dependencies = {**response.dependencies, **startup_warnings.as_dependencies()}
    try:
        response.degraded = [DegradedFailure(**vars(d)) for d in failure_ledger.degraded()]
    except Exception as exc:  # noqa: BLE001 -- health must never fail because of the ledger
        response.degraded = []
        # An empty list must not read as "nothing is degraded": say the ledger is broken, in the log and in health.
        logger.warning("failure ledger failed while building /api/health: %s", type(exc).__name__)
        response.dependencies = {**response.dependencies, "failure_ledger": f"failed: {type(exc).__name__}"}
    missing_routes = _missing_routes()
    if missing_routes:
        response.status = "unhealthy"
        response.error = f"routes not registered: {', '.join(missing_routes)}"
    if not nonce:
        return response
    secret = globals().get("_api_token")
    if not isinstance(secret, str) or not secret:
        return response
    response.server_proof = hmac.new(
        secret.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return response


@single_flight
async def _stats_once(*, db: Database) -> LibraryStatsResponse:
    from fichero_server.models import Document, Artifact

    def read() -> LibraryStatsResponse:
        return LibraryStatsResponse(
            # A count, never every row hydrated (#6446: 1.8-3.3 s per poll on a large library).
            documents=db.count_committed(Document, deleted_at=None),
            artifacts=db.count(Artifact),
            embedding_stats=EmbeddingStatsResponse(**db.embedding_stats()),
        )

    # Off the loop (#5843): opening LanceDB imports lancedb and waited 255 s on the import lock, holding /api/health.
    return await asyncio.to_thread(read)


@app.get("/api/stats", response_model=LibraryStatsResponse)
async def get_stats(request: Request, db: Database = Depends(get_library_database)):
    """Get library statistics for the current library.

    Kept until the library announces a change, and answered 304 to a caller that holds the current ETag (#6446).
    """
    from fichero_server.core import change_cache

    library = str(db.path.parent)
    tag = change_cache.etag(library, "stats")
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers={"ETag": tag})
    stats = change_cache.get(library, "stats")
    if stats is None:
        generation = library_generation(library)
        stats = await _stats_once(db=db)
        change_cache.put(library, "stats", generation, stats)
    return JSONResponse(content=jsonable_encoder(stats), headers={"ETag": tag})


@app.get("/api/stats/knowledge", response_model=KnowledgeRowCountsResponse)
@off_loop
def get_knowledge_row_counts(db: Database = Depends(get_library_database)):
    """How many items each knowledge row in a project's sidebar holds (#5413).

    The app shows a knowledge row (Entities, Claims, Citations, the hermeneutic rows) only when
    its count is above 0, and asks again when the change stream says one of those kinds changed
    (``entity.*``, ``claim.*``, ``citation.*``, ``reference.*``, ``interpretation.*``) -- so a row
    appears live when its first item arrives. A sibling of ``/api/stats`` rather than a field on
    it: that route reads every document row and the vector tables, too costly to ask on every
    knowledge event. Each count here is one ``SELECT COUNT(*)``.
    """
    from fichero_server.models.hermeneutics import (
        Interpretation,
        InterpretiveFramework,
        PatternInstance,
    )
    from fichero_server.models.knowledge import (
        DocumentCitation,
        KnowledgeClaim,
        KnowledgeEntity,
        Reference,
    )

    return KnowledgeRowCountsResponse(
        entities=db.count(KnowledgeEntity, merged_into_id=None),
        claims=db.count(KnowledgeClaim),
        citations=db.count(DocumentCitation),
        references=db.count(Reference),
        interpretations=db.count(Interpretation),
        frameworks=db.count(InterpretiveFramework),
        patterns=db.count(PatternInstance),
    )


# Include route modules
#
# #2569 (module-budget follow-up): import each moved route straight from its
# new domain subpackage rather than through the identity-preserving flat-name
# shim. The shims (fichero/api/routes/<name>.py) still exist and still work
# for any external/back-compat caller that does
# `from fichero_server.api.routes import <name>` — but importing them here as well
# would insert a SECOND sys.modules entry per route (old flat name + new
# nested name) purely for app startup, which is what blew the
# test_module_count_budget_at_app_import budget after the routes reorg.
# Importing the nested module directly keeps exactly one entry per route.
from fichero_server.api.routes import training as training_routes  # noqa: E402
from fichero_server.api.routes import check as check_routes  # noqa: E402
from fichero_server.api.routes import find_documents as find_documents_routes  # noqa: E402
from fichero_server.api.routes import evaluation as evaluation_routes  # noqa: E402
from fichero_server.api.routes import reading_at_scale as reading_at_scale_routes  # noqa: E402
from fichero_server.api.routes.search import terms as terms_routes  # noqa: E402
from fichero_server.api.routes import sync_folders as sync_folder_routes  # noqa: E402
from fichero_server.api.routes import (  # noqa: E402
    ingest,
    library,
    search,
)
from fichero_server.api.routes.ai import (  # noqa: E402
    cloud_caps,
    hpc,
    local_inference,
    local_models,
    multilingual,
)
from fichero_server.api.routes.auth import (  # noqa: E402
    accounts as auth_accounts,
    authz,
    pairing,
    sandbox_access,
)
from fichero_server.api.routes.citation import (  # noqa: E402
    bibliography,
    citations,
    references,
    rendering as citation_rendering,
    usages as citation_usages,
)
from fichero_server.api.routes.claim import (  # noqa: E402
    links as claim_links,
)
from fichero_server.api.routes.document import (  # noqa: E402
    annotations,
    artifacts,
    classifications,
    compare_readings,
    content_representations,
    dataset,
    documents,
    folders,
    format_import as document_format_import,
    georeference as document_georeference,
    inspector as document_inspector,
    renditions,
    templates as document_templates,
    notes,
    segment_pictures as document_segment_pictures,
    segment_readings as document_segment_readings,
    page_export as document_page_export,
    organize as document_organize,
    reading_orders as document_reading_orders,
    segments as document_segments,
    source_settings as document_source_settings,
    sources,
    typed_links as document_typed_links,
    signs as document_signs,
    transfer as document_transfer,
    rights as document_rights,
    hands as document_hands,
    editorial as document_editorial,
    letterforms as document_letterforms,
    campaigns as document_campaigns,
    page_checked as document_page_checked,
    view as document_view,
)
from fichero_server.api.routes.entity import (  # noqa: E402
    entities,
    inspector as entity_inspector, taxonomy as entity_taxonomy_routes,
)
from fichero_server.api.routes.ingest import (  # noqa: E402
    export,
    image_editing,
)
from fichero_server.api.routes.interpretation import (  # noqa: E402
    canvas,
)
from fichero_server.api.routes.library import (  # noqa: E402
    entity_types as library_entity_types,
    items as library_items,
    links as library_links,
    registry as library_registry,
    sync as library_sync,
)
from fichero_server.api.routes.search import (  # noqa: E402
    explain as search_explain,
)
from fichero_server.api.routes.system import (  # noqa: E402
    actions,
    actions_registry,
    agent_memory,
    bookmarks,
    changes,
    conversion,
    fonts,
    locations,
    migrations,
    prepare_images,
    projects,
    recipe_cloud_cap,
    recipes,
    registries,
    settings,
    storage,
    topics,
    views,
)
from fichero_server.api.routes.workflow import (  # noqa: E402
    orchestration,
    tasks,
)

_api_stamp("route imports complete")

RouteSpec = tuple[object, str, list[str]]


class _LazyRouter:
    """A route group's router, imported only when its tier registers it (#8258).

    A tier-hidden group has no routes at that tier, so its module (and the libraries it pulls in) is never imported.
    `public_prefix` is the group's key in ROUTE_PREFIX_TIERS; a test checks it against the real router's.
    """

    def __init__(self, module: str, attribute: str, public_prefix: str) -> None:
        self.module = module
        self.attribute = attribute
        self.public_prefix = public_prefix

    def resolve(self) -> object:
        import importlib

        return getattr(importlib.import_module(self.module), self.attribute)


class _LazyRouteModule:
    """Stands in for a route module whose group a tier may hide: `.router` is a `_LazyRouter`, so nothing imports (#8258)."""

    def __init__(self, module: str, **public_prefixes: str) -> None:
        self._module = module
        self._public_prefixes = public_prefixes

    def __getattr__(self, attribute: str) -> _LazyRouter:
        if attribute.startswith("_") or attribute not in self._public_prefixes:
            raise AttributeError(attribute)
        return _LazyRouter(self._module, attribute, self._public_prefixes[attribute])


# The tier-hidden route groups (a prefix in ROUTE_PREFIX_TIERS). `TYPE_CHECKING` carries the real import for readers and
# for scripts/check_duplicate_paths.py, which maps a route name to its file from it; at run time the name is a stand-in.
if TYPE_CHECKING:
    from fichero_server.api.routes.system import activity
    from fichero_server.api.routes.system import activity_history
    from fichero_server.api.routes.workflow import batch
    from fichero_server.api.routes.workflow import chains
    from fichero_server.api.routes.system import chat
    from fichero_server.api.routes.claim import curation as claim_curation
    from fichero_server.api.routes.claim import claims
    from fichero_server.api.routes.interpretation import hermeneutics
    from fichero_server.api.routes.ingest import iiif
    from fichero_server.api.routes.mcp import integrations
    from fichero_server.api.routes.kg import claim_analysis as kg_claim_analysis
    from fichero_server.api.routes.kg import claim_search as kg_claim_search
    from fichero_server.api.routes.kg import comments as kg_comments
    from fichero_server.api.routes.kg import curation_rules as kg_curation_rules
    from fichero_server.api.routes.kg import entity_curation as kg_entity_curation
    from fichero_server.api.routes.kg import graph as kg_graph
    from fichero_server.api.routes.kg import inclusion as kg_inclusion
    from fichero_server.api.routes.kg import nlp_draft_purge as kg_nlp_draft_purge
    from fichero_server.api.routes.kg import predictions as kg_predictions
    from fichero_server.api.routes.kg import pykeen as kg_pykeen
    from fichero_server.api.routes.kg import rebuild as kg_rebuild
    from fichero_server.api.routes.kg import render as kg_render
    from fichero_server.api.routes.kg import review as kg_review
    from fichero_server.api.routes.kg import review_precision as kg_review_precision
    from fichero_server.api.routes.kg import search as kg_search
    from fichero_server.api.routes.kg import sparql as kg_sparql
    from fichero_server.api.routes.kg import triangulation as kg_triangulation
    from fichero_server.api.routes.mcp import servers as mcp_servers
    from fichero_server.api.routes.mcp import tools as mcp_tools
    from fichero_server.api.routes.ai import model_comparison
    from fichero_server.api.routes.ai import models
    from fichero_server.api.routes.ai import providers
    from fichero_server.api.routes.research import agents as research_agents
    from fichero_server.api.routes.workflow import schedules
    from fichero_server.api.routes.workflow import triggers
    from fichero_server.api.routes import workers as workers_routes
    from fichero_server.api.routes import workflow_execution
    from fichero_server.api.routes.workflow import workflows
else:
    activity = _LazyRouteModule("fichero_server.api.routes.system.activity", router="/api/activity")
    activity_history = _LazyRouteModule("fichero_server.api.routes.system.activity_history", router="/api/activity")
    batch = _LazyRouteModule("fichero_server.api.routes.workflow.batch", router="/api/batches")
    chains = _LazyRouteModule("fichero_server.api.routes.workflow.chains", router="/api/chains")
    chat = _LazyRouteModule("fichero_server.api.routes.system.chat", router="/api/chat")
    claim_curation = _LazyRouteModule("fichero_server.api.routes.claim.curation", router="/api/claims", kg_claims_router="/api/kg")
    claims = _LazyRouteModule("fichero_server.api.routes.claim.claims", router="/api/claims")
    hermeneutics = _LazyRouteModule("fichero_server.api.routes.interpretation.hermeneutics", router="/api/hermeneutics")
    iiif = _LazyRouteModule("fichero_server.api.routes.ingest.iiif", router="/api/iiif", source_router="/api/iiif")
    integrations = _LazyRouteModule("fichero_server.api.routes.mcp.integrations", router="/api/integrations")
    kg_claim_analysis = _LazyRouteModule("fichero_server.api.routes.kg.claim_analysis", router="/api/kg")
    kg_claim_search = _LazyRouteModule("fichero_server.api.routes.kg.claim_search", router="/api/kg")
    kg_comments = _LazyRouteModule("fichero_server.api.routes.kg.comments", router="/api/kg")
    kg_curation_rules = _LazyRouteModule("fichero_server.api.routes.kg.curation_rules", router="/api/kg")
    kg_entity_curation = _LazyRouteModule("fichero_server.api.routes.kg.entity_curation", kg_entities_router="/api/kg", router="/api/kg")
    kg_graph = _LazyRouteModule("fichero_server.api.routes.kg.graph", router="/api/kg")
    kg_inclusion = _LazyRouteModule("fichero_server.api.routes.kg.inclusion", router="/api/kg")
    kg_nlp_draft_purge = _LazyRouteModule("fichero_server.api.routes.kg.nlp_draft_purge", router="/api/kg")
    kg_predictions = _LazyRouteModule("fichero_server.api.routes.kg.predictions", router="/api/kg")
    kg_pykeen = _LazyRouteModule("fichero_server.api.routes.kg.pykeen", router="/api/kg")
    kg_rebuild = _LazyRouteModule("fichero_server.api.routes.kg.rebuild", router="/api/kg")
    kg_render = _LazyRouteModule("fichero_server.api.routes.kg.render", router="/api/kg", bio_router="/api/kg")
    kg_review = _LazyRouteModule("fichero_server.api.routes.kg.review", router="/api/kg")
    kg_review_precision = _LazyRouteModule("fichero_server.api.routes.kg.review_precision", router="/api/kg")
    kg_search = _LazyRouteModule("fichero_server.api.routes.kg.search", router="/api/kg")
    kg_sparql = _LazyRouteModule("fichero_server.api.routes.kg.sparql", router="/api/kg")
    kg_triangulation = _LazyRouteModule("fichero_server.api.routes.kg.triangulation", router="/api/kg")
    mcp_servers = _LazyRouteModule("fichero_server.api.routes.mcp.servers", router="/api/mcp-servers")
    mcp_tools = _LazyRouteModule("fichero_server.api.routes.mcp.tools", router="/api/mcp")
    model_comparison = _LazyRouteModule("fichero_server.api.routes.ai.model_comparison", router="/api/model-comparison")
    models = _LazyRouteModule("fichero_server.api.routes.ai.models", router="/api/models")
    providers = _LazyRouteModule("fichero_server.api.routes.ai.providers", router="/api/providers")
    research_agents = _LazyRouteModule("fichero_server.api.routes.research.agents", router="/api/research")
    schedules = _LazyRouteModule("fichero_server.api.routes.workflow.schedules", router="/api/schedules")
    triggers = _LazyRouteModule("fichero_server.api.routes.workflow.triggers", router="/api/triggers")
    workers_routes = _LazyRouteModule("fichero_server.api.routes.workers", router="/api/workers")
    workflow_execution = _LazyRouteModule("fichero_server.api.routes.workflow_execution", router="/api/workflow-execution")
    workflows = _LazyRouteModule("fichero_server.api.routes.workflow.workflows", router="/api/workflows")



_CORE_ROUTE_SPECS: list[RouteSpec] = [
    (activity.router, "/api", ["activity"]),
    (activity_history.router, "/api", ["activity"]),
    (agent_memory.router, "/api", ["agent-memory"]),
    (authz.router, "/api", ["authz"]),
    (auth_accounts.auth_router, "/api", ["auth"]),
    (auth_accounts.users_router, "/api", ["users"]),
    (pairing.router, "/api", ["pairing"]),
    # POST /api/sandbox/security-scoped-access — the App Store build hands the
    # RUNNING engine a bookmark for a library the user just picked (#3773). Core
    # tier: without it a sandboxed engine cannot open any library chosen after
    # spawn. Inert in the DMG build, which never calls it.
    (sandbox_access.router, "/api", ["sandbox"]),
    # /api/changes/stream — per-library change-event SSE; foundation of the
    # observable data layer (#1863). Core tier: the SwiftUI stores subscribe
    # unconditionally.
    (changes.router, "/api", ["changes"]),
    (annotations.router, "/api", ["annotations"]),
    (content_representations.router, "/api", ["content-representations"]),
    # Source-model slice 1 (2026-09-19): GET /api/segments/document/{doc_id},
    # read-only, writes nothing (source.one-store, source.seam.read-either-store).
    (document_segments.router, "/api", ["segments"]),
    # Source-model slice 7 (#4925): GET /api/segments/{id}/picture. Its own
    # module because it is all images; same `/segments` prefix, so it reads as
    # one resource to every client (source.segment.picture-by-shape).
    (document_segment_pictures.router, "/api", ["segments"]),
    # Source-model slice 8 (#4934/#4929/#4932): a segment's readings and the
    # page's derived text. Same `/segments` prefix again; the READ answers from
    # the representation table AND from the artifacts the engine's text still
    # lives in, and the caller cannot tell which (source.one-store).
    (document_segment_readings.router, "/api", ["segments"]),
    (compare_readings.router, "/api", ["segments"]),
    # Source-model slice 9 (#4938): the cascade's facts at the project and node
    # levels, and the one resolve read that says which rung answered. A SEGMENT's
    # facts are set through `segment.update` (ruled 2026-09-26) -- see that
    # module's docstring for why the asymmetry is deliberate.
    (document_source_settings.router, "/api", ["source-settings"]),
    # Source-model slice 10 (#4930): named reading orders. `neighbours` is always
    # of a NAMED order -- there is no "next segment" call without one, because a
    # page holds several orders and answering from a default would be the engine
    # choosing a reading without saying so.
    (document_reading_orders.router, "/api", ["reading-orders"]),
    # `canvas-organize` Stage 1.2 (#4192): sets, item orders and the filed order; one listing for a folder scope.
    (document_organize.router, "/api", ["organize"]),
    # `source.format.everywhere` (#4943): one page out as PAGE XML, ALTO or TEI, with the loss
    # report and the choices (pass, order, reading kind) that were made.
    (document_page_export.router, "/api", ["formats"]),
    # /api/training — train a reader as a job (#5398): Kraken on Hugging Face Jobs, landed as a card.
    (training_routes.router, "/api", ["training"]),
    (check_routes.router, "/api", ["check"]),
    # /api/workers — dev workers: start, stop, tell (#6116; dev tier).
    (workers_routes.router, "/api", ["workers"]),
    # /api/find-documents — where documents start and end in a box of loose pages (#5550).
    (find_documents_routes.router, "/api", ["find-documents"]),
    # /api/evaluation — trained against out-of-the-box readers on held-out checked pages (#5441).
    (evaluation_routes.router, "/api", ["evaluation"]),
    (reading_at_scale_routes.router, "/api", ["reading-at-scale"]),
    # /api/terms — the sources' own words: a set's vocabulary and a term's concordance (#7017).
    (terms_routes.router, "/api", ["terms"]),
    # /api/sync-folders — a project tied to a folder on the engine's disk, kept current (#4952).
    (sync_folder_routes.router, "/api", ["sync-folders"]),
    # Source-model slice 10 (#4931): the ONE typed link. Segments are on it now;
    # the four existing link records converge one per later slice, and this
    # vocabulary is seeded from all of them so no word is lost when they do.
    (document_typed_links.router, "/api", ["links"]),
    # Slice 15 (#5122): a georeferencing pass's transformation and its worked-out transform.
    (document_georeference.router, "/api", ["georeference"]),
    # Slice 14 (#4939): declared signs -- the project sign list and every instance of a sign.
    (document_signs.router, "/api", ["signs"]),
    # Slice 14 (#4953): rights and consent records, and what applies to a target (tighten-only).
    (document_rights.router, "/api", ["rights"]),
    # Slice 14 (#4935): hands -- who wrote the ink -- and attributions of segments to them.
    (document_hands.router, "/api", ["hands"]),
    # Slice 14 (#4935): editorial facts -- unclear, lost, supplied... -- drawn as the editor's signs.
    (document_editorial.router, "/api", ["editorial"]),
    # Slice 14 (#4935): letterforms -- allographs, described marks, gathered to compare.
    (document_letterforms.router, "/api", ["letterforms"]),
    # Slice 14 (#4935): campaigns of writing -- what lies over what.
    (document_campaigns.router, "/api", ["campaigns"]),
    # #5545: a page marked checked for names or statements -- the pages a names set may learn from.
    # No endpoints of its own: included so importing it registers `page.mark_checked` / `page.restore_checked`.
    (document_page_checked.router, "/api", ["pages"]),
    # Source-model (#4943): a file becomes a pass. The export half lives in
    # `page_export`; this is the way in, so `source.format.everywhere` has both
    # directions from the app rather than an export-only surface.
    (document_format_import.router, "/api", ["formats"]),
    # Renditions — alternative pixels of one node; ordered engine-side so the
    # preview and any card surface agree what "next" means (2026-08-20).
    (renditions.router, "/api", ["renditions"]),
    (renditions.pages_router, "/api", ["renditions"]),
    (notes.router, "/api", ["notes"]),
    (projects.router, "/api", ["projects"]),
    (artifacts.router, "/api/artifacts", ["artifacts"]),
    (bookmarks.router, "/api/bookmarks", ["bookmarks"]),
    (bibliography.router, "/api", ["bibliography"]),
    (batch.router, "/api", ["batches"]),
    (chat.router, "/api/chat", ["chat"]),
    # Recipes (#4951): the job registry, checking a recipe, and assembling one from setup's answers.
    (recipes.router, "/api", ["recipes"]),
    (prepare_images.router, "/api", ["recipes"]),
    (recipe_cloud_cap.router, "/api", ["recipes"]),  # #6295: its own module, recipes.py is over a thousand lines
    # Topics (#5471): each topic's and each recipe job's explanation, written once.
    (topics.router, "/api", ["topics"]),
    (citations.router, "/api", ["citations"]),
    (classifications.router, "/api", ["classifications"]),
    (claim_links.router, "/api", ["claim-links"]),
    (library_links.router, "/api", ["library-links"]),
    (library_items.router, "/api", ["library-items"]),
    (claims.router, "/api", ["claims"]),
    # #5657: a selection copied into another open project (or planned, `dry_run`). Before
    # `documents.router` so `/transfer` is never read as a document id.
    (document_transfer.router, "/api/documents", ["documents"]),
    # #5657: the paired machines a copy to another machine goes to (its routes are in `document_transfer.router`).
    (document_transfer.machines_router, "/api", ["machines"]),
    (documents.router, "/api/documents", ["documents"]),
    # Mandate 1 (2026-08-24): the ONE outline endpoint — ancestors + node +
    # level-aware children + attachment summary in one response.
    (document_view.router, "/api/documents", ["documents"]),
    # Datasets Stage 2 (spec §3/§4): the one renderer query — grid paging,
    # typed filters, date bins, facet counts — over attribute JSON.
    (dataset.router, "/api/documents", ["documents"]),
    (document_templates.router, "/api/documents", ["documents"]),
    (references.router, "/api", ["references"]),
    # Inspectors mount under /documents/* and /entities/* — tag with the
    # owning resource so the OpenAPI generator groups operations under
    # the correct Swift service file (was incorrectly tagged
    # "knowledge-graph" pre-2026-05-15 cleanup).
    (document_inspector.router, "/api", ["documents"]),
    (entity_inspector.router, "/api", ["entities"]),
    (kg_search.router, "/api", ["knowledge-graph"]),
    # kg.interact.comment (#4643): a human comment on a claim, entity, source or segment.
    (_lazy("fichero_server.api.routes.kg.comments", "router", "/api/kg"), "/api", ["knowledge-graph"]),
    (entities.router, "/api", ["entities"]), (entity_taxonomy_routes.router, "/api", ["taxonomy"]),
    (export.router, "/api", ["export"]),
    (folders.router, "/api/folders", ["folders"]),
    (ingest.router, "/api/ingest", ["ingest"]),
    (image_editing.router, "/api", ["images"]),
    (locations.router, "/api", ["locations"]),
    # /api/library — bootstrap a fresh .fichero package from the CLI
    # without going through SwiftUI's NSDocument flow (#1075 follow-up).
    (library.router, "/api", ["library"]),
    # /api/registry — known library registry persistence (#1131).
    # CLI list/switch uses these endpoints to manage the set of known libraries.
    (library_registry.router, "/api", ["library"]),
    # /api/libraries/{lib}/entity-types — per-library entity type customization (#874).
    (library_entity_types.router, "/api", ["library"]),
    # /api/library/sync/* — pull-only library-sync (manifest + object) for the
    # resumable clone keystone. Reuses get_library_database (read role +
    # device-token), no new auth surface (hpc-remote-library-sync design §2.2).
    (library_sync.router, "/api", ["library-sync"]),
    (migrations.router, "/api/migrations", ["migrations"]),
    (mcp_tools.router, "/api/mcp/tools", ["mcp"]),
    (multilingual.router, "/api", ["multilingual"]),
    (providers.router, "/api/providers", ["providers"]),
    # /api/hpc/clusters — configure/test an HPC (Slurm) cluster connection and
    # dry-run-submit a workflow run as an array job (HPC live-connection plan).
    (hpc.router, "/api/hpc", ["hpc"]),
    (cloud_caps.router, "/api", ["ai"]),
    # /api/registries/epistemic-statuses and /api/registries/claim-kinds —
    # user-extensible vocabulary for KnowledgeClaim fields (#1102).
    (registries.router, "/api", ["registries"]),
    (search.router, "/api/search", ["search"]),
    (settings.router, "", ["settings"]),
    (sources.router, "/api/sources", ["sources"]),
    (models.router, "/api/models", ["models"]),
    # Model comparison is part of the shipped chat/LLM surface for #1262.
    # It was already implemented but remained dev-tier gated, so release
    # engines returned 404 for /api/model-comparison/*.
    (model_comparison.router, "/api", ["model-comparison"]),
    # claim_curation: KnowledgeClaim curation_state machine
    # (transition / shortlist / curate / reject). Mounts under /api/claims.
    # Renamed from review_queue 2026-05-15 — the file is unrelated to the
    # entity-pair review queue in kg_review.py.
    (claim_curation.router, "/api", ["claim-curation"]),
    (claim_curation.kg_claims_router, "/api", ["knowledge-graph"]),
    (storage.router, "/api/storage", ["storage"]),
    (tasks.router, "/api/tasks", ["tasks"]),
    (workflow_execution.router, "/api/workflow-execution", ["workflow-execution"]),
    (workflows.router, "/api/workflows", ["workflows"]),
    (views.router, "", ["views"]),
    # /api/conversion/status -- the whole-library conversion, for the app's pill (#5222).
    (conversion.router, "", ["conversion"]),
    # /api/fonts -- bundled fallback fonts for the Reader and the app (#5210).
    (fonts.router, "", ["fonts"]),
    # /api/kg/* — promoted from dev-tier to core 2026-05-12 (#967).
    # The Swift OntologyBrowser + DocumentInspector consume these
    # endpoints unconditionally; gating them behind FICHERO_FEATURE_TIER=dev
    # meant default-tier engines silently 404'd every KG request and
    # the UI degraded to empty state without telling the user. Each of
    # these has a Swift caller and ships in the OpenAPI client; they
    # belong in core.
    (kg_rebuild.router, "/api", ["knowledge-graph"]),
    (kg_triangulation.router, "/api", ["knowledge-graph"]),
    (kg_graph.router, "/api", ["knowledge-graph"]),
    (kg_render.router, "/api", ["knowledge-graph"]),
    (kg_render.bio_router, "/api", ["knowledge-graph"]),
    (kg_entity_curation.kg_entities_router, "/api", ["knowledge-graph"]),
    (kg_pykeen.router, "/api", ["knowledge-graph"]),
    (kg_predictions.router, "/api", ["knowledge-graph"]),
    (kg_review.router, "/api", ["knowledge-graph"]),
    (kg_review_precision.router, "/api", ["knowledge-graph"]),
    # citation_rendering: APA / Chicago / MLA / BibTeX string formatting.
    # Renamed from kg_citations 2026-05-15 — it is a renderer, not the
    # citation graph (that lives in citations.py / DocumentCitation #906).
    (citation_rendering.router, "/api", ["citation-rendering"]),
    (kg_claim_search.router, "/api", ["knowledge-graph"]),
    (kg_claim_analysis.router, "/api", ["knowledge-graph"]),
    (kg_curation_rules.router, "/api", ["knowledge-graph"]),
    (kg_entity_curation.router, "/api", ["knowledge-graph"]),
    # No endpoints of its own (#4823 S3) -- included only so importing it
    # here registers its `@action("provider.purge_nlp_draft")` at startup,
    # the same way every other kg action module's import doubles as its
    # registration.
    (kg_nlp_draft_purge.router, "/api", ["knowledge-graph"]),
    (kg_sparql.router, "/api", ["knowledge-graph"]),
    (kg_inclusion.router, "/api", ["knowledge-graph"]),
    # Hermeneutics is the interpretation-reading layer on top of KG —
    # PatternInstance + hermeneutic-circle navigation + LLM suggestions
    # share entity/claim ids with KnowledgeEntity/KnowledgeClaim. Promoted
    # to release for 0.0.2 alongside the rest of the KG surface so end-
    # users get the full epistemology layer in shipped builds. (#997)
    # ONE mount only: the /api/kg/interpretations alias (#1126) duplicated
    # every hermeneutics endpoint in the spec with zero callers — removed
    # in the endpoint cleanup (2026-07-27).
    (hermeneutics.router, "/api/hermeneutics", ["knowledge-graph"]),
    # Workflow chains: multi-step sequenced pipelines with output mappings.
    # Promoted from dev-tier to core for 0.0.2 (#1151).
    (chains.router, "/api", ["chains"]),
    # ── Promoted dev→release for 0.0.2 (2026-05-28): ship ALL gated
    #    features so they're reviewable in release builds; demote individually
    #    if one isn't ready. Safe re #1298 — openapi is exported at dev tier
    #    (core+dev union, invariant under this move) and the NodeDef→Input/
    #    Output Swift fix landed (adb1603e). ──
    (search_explain.router, "/api", ["search-explanation"]),
    (citation_usages.router, "/api", ["citation-usages"]),
    (canvas.router, "/api/canvas", ["canvas"]),
    (research_agents.router, "/api/research", ["research"]),
    # Action layer registry (EPIC #1848 keystone #2013). Registered BEFORE
    # actions.router so its static /actions/{invoke,registry,audit/...} paths win
    # over the Action Library's /actions/{action_id} dynamic segment.
    (actions_registry.router, "/api", ["actions"]),
    (actions.router, "/api", ["actions"]),
    (integrations.router, "/api", ["integrations"]),
    (local_inference.router, "/api", ["local-inference"]),
    (local_models.router, "/api", ["local-models"]),
    (mcp_servers.router, "/api", ["mcp-servers"]),
    (orchestration.router, "", ["orchestration"]),
    (schedules.router, "/api", ["schedules"]),
    (triggers.router, "/api", ["triggers"]),
    (iiif.router, "/api/iiif", ["iiif"]),
    (iiif.source_router, "/api/iiif", ["iiif"]),
]

_VALID_FEATURE_TIERS = ("release", "beta", "alpha", "dev")
_CUMULATIVE_ROUTE_PREFIX_SET = {
    tier: set(prefixes) for tier, prefixes in CUMULATIVE_ROUTE_PREFIXES.items()
}


def _route_spec_public_prefix(route_spec: RouteSpec) -> str:
    """Resolve the public URL prefix a RouteSpec exposes."""
    router, include_prefix, _ = route_spec
    if isinstance(router, _LazyRouter):
        return router.public_prefix
    router_prefix = getattr(router, "prefix", "") or ""
    exposed_prefix = f"{include_prefix}{router_prefix}" if router_prefix else include_prefix
    for public_prefix in sorted(ROUTE_PREFIX_TIERS, key=len, reverse=True):
        if exposed_prefix == public_prefix or exposed_prefix.startswith(f"{public_prefix}/"):
            return public_prefix
    # Non-"/api" include prefixes (e.g. "/api/iiif") are usually already the
    # declared public prefix. Do not concatenate inner route paths here.
    if include_prefix != "/api":
        return include_prefix

    first_segments = {
        "/" + path.lstrip("/").split("/", 1)[0]
        for route in getattr(router, "routes", [])
        if (path := getattr(route, "path", "")).lstrip("/")
    }
    if len(first_segments) == 1:
        return f"{include_prefix}{first_segments.pop()}"
    return include_prefix


def _route_spec_enabled_for_tier(route_spec: RouteSpec, feature_tier: str) -> bool:
    public_prefix = _route_spec_public_prefix(route_spec)
    if public_prefix not in ROUTE_PREFIX_TIERS:
        return True
    return public_prefix in _CUMULATIVE_ROUTE_PREFIX_SET[feature_tier]


def resolve_feature_tier() -> str:
    """Resolve active API feature tier from env with release-safe default."""
    configured_tier = os.environ.get("FICHERO_FEATURE_TIER", "release").strip().lower()
    if configured_tier not in _VALID_FEATURE_TIERS:
        logger.warning(
            "Unknown FICHERO_FEATURE_TIER=%s, defaulting to release", configured_tier
        )
        tier = "release"
    else:
        tier = configured_tier

    logger.info("FICHERO_FEATURE_TIER resolved to: %s", tier)
    return tier


def get_route_specs_for_tier(feature_tier: str) -> Sequence[RouteSpec]:
    """Return routers enabled for the given feature tier."""
    normalized_tier = feature_tier if feature_tier in _VALID_FEATURE_TIERS else "release"
    return [
        (route_spec[0].resolve() if isinstance(route_spec[0], _LazyRouter) else route_spec[0], *route_spec[1:])
        for route_spec in _CORE_ROUTE_SPECS
        if _route_spec_enabled_for_tier(route_spec, normalized_tier)
    ]


def register_tiered_routes(feature_tier: str | None = None) -> str:
    """Register API routers for the selected feature tier."""
    tier = feature_tier or resolve_feature_tier()
    for router, prefix, tags in get_route_specs_for_tier(tier):
        app.include_router(router, prefix=prefix, tags=tags)
    logger.info("Registered API routes for tier: %s", tier)
    return tier


ACTIVE_FEATURE_TIER = register_tiered_routes()
_api_stamp("register_tiered_routes() complete")


def tier_hidden_prefix(path: str, active_tier: str) -> tuple[str, str] | None:
    """(route_group, required_tier) when ``path`` belongs to a route group
    that exists in code but is NOT registered at ``active_tier`` — else None.

    #4470: a release-tier engine hides 20 route groups, and a request to one
    got a bare 404 — indistinguishable from a typo'd path. "This engine does
    not expose workflows at its tier" is a state the system knows and must
    say. This only *names* the gate; it never widens what a tier exposes.
    """
    normalized = active_tier if active_tier in _VALID_FEATURE_TIERS else "release"
    enabled = _CUMULATIVE_ROUTE_PREFIX_SET[normalized]
    for prefix, required in ROUTE_PREFIX_TIERS.items():
        if prefix in enabled:
            continue
        if path == prefix or path.startswith(prefix + "/"):
            return prefix, required
    return None


def install_tier_aware_not_found(target_app: FastAPI, active_tier: str) -> None:
    """404s under a tier-hidden route group say WHICH tier would expose it.

    Safe with route-raised 404s ("Document not found"): a hidden prefix has
    no handlers registered, so any 404 for a path under it can only be the
    router's unmatched-path 404 — everything else passes through with its
    original detail and headers.
    """

    @target_app.exception_handler(404)
    async def _tier_aware_not_found(request: Request, exc: Exception) -> JSONResponse:
        hidden = tier_hidden_prefix(request.url.path, active_tier)
        if hidden is not None:
            route_group, required_tier = hidden
            return JSONResponse(
                status_code=404,
                content={
                    "detail": (
                        f"{route_group} exists but is not registered at this "
                        f"engine's feature tier: it requires tier "
                        f"'{required_tier}', and this engine is running tier "
                        f"'{active_tier}' (FICHERO_FEATURE_TIER)."
                    ),
                    "code": "feature_tier_gated",
                    "route_group": route_group,
                    "required_tier": required_tier,
                    "active_tier": active_tier,
                },
            )
        detail = getattr(exc, "detail", None) or "Not Found"
        # A refusal that carries its own body (an undo's `reason`, #5658) keeps it.
        body = getattr(exc, "refusal_body", None)
        return JSONResponse(
            status_code=404,
            content=body if isinstance(body, dict) else {"detail": detail},
            headers=getattr(exc, "headers", None),
        )


install_tier_aware_not_found(app, ACTIVE_FEATURE_TIER)
