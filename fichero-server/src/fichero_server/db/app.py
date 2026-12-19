"""
App-Wide Database

Stores app-level configuration that is shared across all libraries:
- Provider configurations (Anthropic, OpenAI, etc.)
- API keys (stored in Keychain, referenced here)
- App preferences
- User settings

Location: ~/Library/Application Support/com.fichero.fichero/app.duckdb

This is separate from library databases which store:
- Documents, workflows, conversations
- Provider references (which providers this library uses)
"""

import contextlib
import json
import logging
import sys
import threading
import traceback
from datetime import datetime, timedelta
from fichero_server.core.timeutil import ensure_utc, utc_now
from pathlib import Path

import duckdb

from fichero_server.core.duckdb_session import checkpoint_tolerating_writers, connect_utc, rebuild_secondary_indexes
from pydantic import BaseModel
from fichero_server.db.storage import settings
from fichero_server.security import mcp_secrets
from fichero_server.models import (
    ML_DSA_65_ALGORITHM, P256_ALGORITHM,
    ActionAudit,
    AccountClient,
    AccountInvite,
    AccountSession,
    AccountUser,
    Device,
    EnrollmentSecret,
    LibraryAclOverride,
    LibraryRole,
    Model,
    Provider,
)
from fichero_server.llm.model_profiles import (
    ModelProfile,
    ModelProfileParams,
    ModelProfilePrivacy,
    ModelProfileRole,
)
from fichero_server.core.duckdb_session import fetch_one

logger = logging.getLogger(__name__)

# =============================================================================
# Factory AI tier defaults — THE single source of truth (#4325).
#
# Imported by api/main.py (first-launch seeding) and
# api/routes/system/settings.py (gap repair endpoint); used below by
# reset_ai_defaults. Previously this table was triplicated across those three
# call sites and drifted.
#
# Every tier is ON-DEVICE (Apple) so a fresh install with ZERO API keys can
# run every default workflow. $medium historically pointed at
# openrouter/openai/gpt-4o-mini, which crashed keyless installs mid-run; a
# user who wants a cloud $medium sets it in Settings ▸ AI Defaults.
#
# This is the baseline for a build that carries every Apple runtime. What is
# actually seeded is `local_model_choice.machine_ai_defaults()`: this table less
# any provider this build lacks (#5520 — an engine without the fm-bridge has no
# Apple Intelligence, and every text tier pointing at it failed).
# =============================================================================
FACTORY_AI_DEFAULTS: dict[str, str] = {
    "default_text_provider": "apple",
    "default_text_model": "apple-intelligence",
    "default_small_provider": "apple",
    "default_small_model": "apple-intelligence",
    "default_medium_provider": "apple",
    "default_medium_model": "apple-intelligence",
    "default_large_provider": "apple",
    "default_large_model": "apple-intelligence",
    "default_vision_provider": "apple",
    "default_vision_model": "apple-vision",
    "default_vision_small_provider": "apple",
    "default_vision_small_model": "apple-vision",
    "default_vision_medium_provider": "apple",
    "default_vision_medium_model": "apple-vision",
    "default_vision_large_provider": "apple",
    "default_vision_large_model": "apple-vision",
    "default_audio_provider": "apple",
    "default_audio_model": "apple-speech",
}


class AppSetting(BaseModel):
    """Typed row wrapper for settings-table write paths."""

    key: str
    value: str
    updated_at: datetime


def get_db_path() -> str:
    """Get the path to the app-wide database."""
    return str(settings.app_db_path)


#: How long a wait on the app-DB lock lasts before it says who holds it, and again every interval after.
LOCK_LOG_AFTER_SECONDS = 5.0


class _OwnedLock:
    """The app-DB lock (a reentrant one) that knows its holder: an unbounded wait logs the holder's thread and stack every
    `log_after` seconds and keeps waiting (`activity.engine.app-db-lock-names-its-holder`). A thread dump of a hang showed
    the waiters and no holder; this names it. Bounded waits (`timeout=`) behave as `threading.RLock`'s do."""

    def __init__(self, log_after: float = LOCK_LOG_AFTER_SECONDS) -> None:
        self._lock = threading.RLock()
        self.log_after = log_after
        self._owner: int | None = None
        self._depth = 0

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        if not blocking:
            got = self._lock.acquire(False)
        elif timeout is not None and timeout >= 0:
            got = self._lock.acquire(timeout=timeout)
        else:
            got = self._lock.acquire(timeout=self.log_after)
            while not got:
                self._say_who_holds_it()
                got = self._lock.acquire(timeout=self.log_after)
        if got:
            self._owner = threading.get_ident()
            self._depth += 1
        return got

    def release(self) -> None:
        self._depth -= 1
        if self._depth == 0:
            self._owner = None
        self._lock.release()

    def __enter__(self) -> bool:
        return self.acquire()

    def __exit__(self, *exc) -> None:
        self.release()

    def _say_who_holds_it(self) -> None:
        owner = self._owner
        names = {t.ident: t.name for t in threading.enumerate()}
        frame = sys._current_frames().get(owner) if owner is not None else None
        logger.warning(
            "app-DB lock: %s has waited %g s; held by %s%s",
            names.get(threading.get_ident(), "a thread"), self.log_after,
            names.get(owner, f"thread {owner}") if owner is not None else "no Python thread (just released, or a C-level call)",
            ":\n" + "".join(traceback.format_stack(frame)) if frame else "",
        )


class AppDatabaseBusy(RuntimeError):
    """The app-DB lock was not free within the wait a caller allowed (`activity.engine.auth-never-hangs`)."""


class AppDatabase:
    """App-wide database for providers and settings."""
    _TABLE_BY_MODEL_NAME: dict[str, str] = {
        "ActionAudit": "actionaudits",
        "AccountInvite": "invites",
        "AccountUser": "users",
        "AccountSession": "sessions",
        "Device": "devices",
        "LibraryRole": "library_roles",
        "LibraryAclOverride": "library_acl_overrides",
        "Provider": "providers",
        "Model": "models",
        "ModelProfile": "model_profiles",
        "MCPServer": "mcp_servers",
        "AppSetting": "settings",
    }

    def __init__(self, path: str | Path | None = None):
        """
        Initialize app-wide database connection.

        Args:
            path: Path to app database file. Defaults to ~/Library/Application Support/com.fichero.fichero/app.duckdb
        """
        if path is None:
            path = settings.app_db_path
        else:
            path = Path(path)

        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.conn = connect_utc(str(path))
        # DuckDB writes wrong indexes after replaying a WAL (#5644, `core/duckdb_session.py`). The app
        # database is small, so every open rebuilds them: after a replay, and any written before.
        rebuild_secondary_indexes(self.conn)
        # DuckDB connections are not thread-safe and the Python binding leaves a
        # "pending query result" on the connection if a prior `.execute()`
        # didn't have its `.fetchone()` consumed. Under FastAPI's threadpool,
        # concurrent requests using `self.conn` collide and raise
        # `InvalidInputException: Attempting to execute an unsuccessful or
        # closed pending query result`. A reentrant lock around every conn
        # operation serializes access on this single shared connection. (#704
        # follow-up observed on 2026-04-25.)
        self._lock = _OwnedLock()
        #: `get_setting` reads each key once; `set_setting` / `delete_setting` replace it (single engine process).
        self._settings: dict[str, str | None] = {}

        logger.info(f"Opened app-wide database: {path}")
        self._initialize_schema()
        #: The error TYPE of a failed device-token migration (None when it ran), shown by /api/health (#5799).
        self.device_token_migration_error: str | None = None
        try:
            self.migrate_device_tokens_to_clients()
        except Exception as exc:
            # A failed migration must never stop the app db opening: old device tokens keep working, and the
            # migration runs again on the next open (it is idempotent). Health says it is pending.
            self.device_token_migration_error = type(exc).__name__
            logger.exception("device-token migration to clients failed; continuing without it")

    def commit(self) -> None:
        """Commit pending app-wide database work through the typed wrapper."""
        with self._lock:
            self.conn.commit()

    def _initialize_schema(self):
        """Create tables if they don't exist."""

        # Providers table (app-wide)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS providers (
                id VARCHAR PRIMARY KEY,
                name VARCHAR NOT NULL,
                provider_type VARCHAR NOT NULL,
                api_base VARCHAR,
                enabled BOOLEAN DEFAULT TRUE,
                sort_order INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Models table (app-wide, associated with providers)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS models (
                id VARCHAR PRIMARY KEY,
                provider_id VARCHAR NOT NULL,
                name VARCHAR NOT NULL,
                model_id VARCHAR NOT NULL,
                capabilities VARCHAR,
                is_default BOOLEAN DEFAULT FALSE,
                enabled BOOLEAN DEFAULT TRUE,
                sort_order INTEGER DEFAULT 0,
                input_cost FLOAT,
                output_cost FLOAT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (provider_id) REFERENCES providers(id)
            )
        """)

        # MCP Servers table (app-wide)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS mcp_servers (
                id VARCHAR PRIMARY KEY,
                name VARCHAR NOT NULL UNIQUE,
                description VARCHAR DEFAULT '',
                transport VARCHAR NOT NULL,
                command VARCHAR,
                args JSON DEFAULT '[]',
                env JSON DEFAULT '{}',
                url VARCHAR,
                headers JSON DEFAULT '{}',
                tool_name_prefix BOOLEAN DEFAULT TRUE,
                enabled BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Settings table (key-value store for app preferences)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key VARCHAR PRIMARY KEY,
                value VARCHAR NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS actionaudits (
                id VARCHAR PRIMARY KEY,
                action_name VARCHAR NOT NULL,
                actor VARCHAR NOT NULL,
                target_ids JSON DEFAULT '[]',
                params JSON DEFAULT '{}',
                before JSON,
                after JSON,
                run_id VARCHAR,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                chain_seq BIGINT,
                undone BOOLEAN DEFAULT FALSE,
                inverse_of VARCHAR,
                prev_hash VARCHAR,
                row_hash VARCHAR DEFAULT ''
            )
        """)

        # The agent-write policy engine's rules and audit trail (#4161): `llm/orchestration_policy.py`
        # reads both at start and writes each change through, so a restart keeps them.
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS orchestration_rules (
                id VARCHAR PRIMARY KEY,
                name VARCHAR NOT NULL,
                definition JSON NOT NULL,
                enabled BOOLEAN NOT NULL,
                created_at TIMESTAMP NOT NULL,
                updated_at TIMESTAMP NOT NULL
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS agent_write_audit (
                id VARCHAR PRIMARY KEY,
                actor VARCHAR NOT NULL,
                action VARCHAR NOT NULL,
                payload JSON NOT NULL,
                decision VARCHAR NOT NULL,
                rule_id VARCHAR,
                created_at TIMESTAMP NOT NULL
            )
        """)

        # Named AI model/provider profiles (app-wide)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS model_profiles (
                id VARCHAR PRIMARY KEY,
                name VARCHAR NOT NULL UNIQUE,
                provider VARCHAR NOT NULL,
                model VARCHAR NOT NULL,
                role VARCHAR NOT NULL DEFAULT 'text',
                privacy VARCHAR NOT NULL DEFAULT 'standard',
                local_only BOOLEAN DEFAULT FALSE,
                temperature DOUBLE,
                max_tokens INTEGER,
                timeout INTEGER,
                reasoning_effort VARCHAR,
                api_base VARCHAR,
                extra JSON DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Users table (app-wide identity directory)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id VARCHAR PRIMARY KEY,
                username VARCHAR NOT NULL UNIQUE,
                display_name VARCHAR NOT NULL,
                password_hash VARCHAR NOT NULL,
                is_owner BOOLEAN DEFAULT FALSE,
                active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Sessions table (app-wide session store)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id VARCHAR PRIMARY KEY,
                user_id VARCHAR NOT NULL,
                token_hash VARCHAR NOT NULL UNIQUE,
                device_label VARCHAR DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                revoked BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS clients (
                id VARCHAR PRIMARY KEY,
                user_id VARCHAR NOT NULL,
                kind VARCHAR NOT NULL,
                name VARCHAR NOT NULL,
                host VARCHAR DEFAULT '',
                public_key_pem VARCHAR NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                revoked_at TIMESTAMP
            )
        """)

        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS invites (
                id VARCHAR PRIMARY KEY,
                username VARCHAR NOT NULL,
                display_name VARCHAR NOT NULL,
                token_hash VARCHAR NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                channel VARCHAR NOT NULL DEFAULT 'qr',
                consumed_at TIMESTAMP,
                revoked BOOLEAN DEFAULT FALSE
            )
        """)

        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS enrollment_secrets (
                id VARCHAR PRIMARY KEY,
                user_id VARCHAR NOT NULL,
                token_hash VARCHAR NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                revoked BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Devices table (app-wide paired-device token store)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                id VARCHAR PRIMARY KEY,
                name VARCHAR NOT NULL,
                user_id VARCHAR NOT NULL,
                token_hash VARCHAR NOT NULL UNIQUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                revoked BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        # Migration: app.duckdb persists across versions, so `CREATE TABLE IF NOT
        # EXISTS` will NOT add a new column to a devices table created before
        # expires_at existed (#2173). Add it idempotently and backfill existing
        # paired devices with a finite TTL derived from their creation time so the
        # NOT-NULL invariant of fresh schemas is preserved for migrated rows.
        # The algorithm of a client's sign-in key (crypto.signin.algorithm-per-key). NULL means ecdsa-p256-sha256, so
        # no existing row is rewritten.
        _client_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(clients)").fetchall()}
        if "key_algorithm" not in _client_cols:
            self.conn.execute("ALTER TABLE clients ADD COLUMN key_algorithm VARCHAR")
            checkpoint_tolerating_writers(self.conn, "app database")  # an ALTER must not sit in the WAL (see below, #8041)
        _device_cols = {
            row[1] for row in self.conn.execute("PRAGMA table_info(devices)").fetchall()
        }
        if "expires_at" not in _device_cols:
            self.conn.execute("ALTER TABLE devices ADD COLUMN expires_at TIMESTAMP")
            self.conn.execute(
                "UPDATE devices SET expires_at = created_at + INTERVAL 90 DAY "
                "WHERE expires_at IS NULL"
            )
            # Flush the DDL into the main DB file immediately. DuckDB cannot
            # REPLAY an ALTER ... ADD COLUMN from the WAL on recovery (internal
            # error "GetDefaultDatabase with no default database set"), so if the
            # process dies before the next checkpoint the WAL is poisoned and every
            # restart crashes natively. CHECKPOINT here keeps the migration durable
            # and out of the recovery WAL. See app-db migration incident 2026-06-12.
            self.conn.execute("CHECKPOINT")

        # Revoke cascades (#5351): which paired device minted the code that paired this one.
        if "paired_by_device_id" not in _device_cols:
            self.conn.execute("ALTER TABLE devices ADD COLUMN paired_by_device_id VARCHAR")
            self.conn.execute("CHECKPOINT")  # an ALTER must not sit in the WAL (see above)

        # Which route the device paired over ("lan" or "tailnet"); unset for devices paired before this existed.
        if "paired_route" not in _device_cols:
            self.conn.execute("ALTER TABLE devices ADD COLUMN paired_route VARCHAR")
            self.conn.execute("CHECKPOINT")  # an ALTER must not sit in the WAL (see above)

        # The client a session was signed in through (multiuser-always-on); NULL for password and device sessions.
        _session_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(sessions)").fetchall()}
        if "client_id" not in _session_cols:
            self.conn.execute("ALTER TABLE sessions ADD COLUMN client_id VARCHAR")
            self.conn.execute("CHECKPOINT")  # an ALTER must not sit in the WAL (see above)

        # Who made an account change, and from which paired device (review 76): the app audit rows kept neither.
        _audit_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(actionaudits)").fetchall()}
        for _col, _type in (("client", "VARCHAR"), ("device", "JSON")):
            if _col not in _audit_cols:
                self.conn.execute(f"ALTER TABLE actionaudits ADD COLUMN {_col} {_type}")
                self.conn.execute("CHECKPOINT")

        # An external MCP server's tools reach the in-app chat only when the owner switches this on (#5761).
        _mcp_cols = {row[1] for row in self.conn.execute("PRAGMA table_info(mcp_servers)").fetchall()}
        if "available_to_chat" not in _mcp_cols:
            self.conn.execute("ALTER TABLE mcp_servers ADD COLUMN available_to_chat BOOLEAN DEFAULT FALSE")
            self.conn.execute("CHECKPOINT")

        self._move_mcp_secrets_out()

        _invite_cols = {
            row[1] for row in self.conn.execute("PRAGMA table_info(invites)").fetchall()
        }
        if "channel" not in _invite_cols:
            self.conn.execute("ALTER TABLE invites ADD COLUMN channel VARCHAR DEFAULT 'qr'")
            self.conn.execute("UPDATE invites SET channel = 'qr' WHERE channel IS NULL")
            self.conn.execute("CHECKPOINT")

        # Per-library ACL tables (global identity scope, not per-library DB).
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS library_roles (
                id VARCHAR PRIMARY KEY,
                user_id VARCHAR NOT NULL,
                library_path VARCHAR NOT NULL,
                role VARCHAR NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, library_path),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS library_acl_overrides (
                id VARCHAR PRIMARY KEY,
                user_id VARCHAR NOT NULL,
                library_path VARCHAR NOT NULL,
                target_id VARCHAR NOT NULL,
                effect VARCHAR NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, library_path, target_id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # App-wide identity migration.  This runs only when both historical
        # owner rows exist, so a real pre-existing owner is never replaced.
        from fichero_server.db.migrations.schema import migrate_paired_device_owner

        migrate_paired_device_owner(self.conn)

        # Create indexes
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_providers_type ON providers(provider_type)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_models_provider ON models(provider_id)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_mcp_servers_enabled ON mcp_servers(enabled)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_actionaudits_created_at "
            "ON actionaudits(created_at)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_model_profiles_name ON model_profiles(name)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_users_owner ON users(is_owner, active)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_token_hash ON sessions(token_hash)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON sessions(expires_at)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_invites_username ON invites(username)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_invites_expires_at ON invites(expires_at)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_devices_user_id ON devices(user_id)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_devices_token_hash ON devices(token_hash)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_devices_expires_at ON devices(expires_at)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_library_roles_user_library "
            "ON library_roles(user_id, library_path)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_library_roles_library "
            "ON library_roles(library_path)"
        )
        self.conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_library_acl_overrides_user_library "
            "ON library_acl_overrides(user_id, library_path)"
        )

        # One CHECKPOINT after every migration, before the database is handed out: whatever an ALTER above did is in
        # the file, not the WAL, so a process killed later never leaves DuckDB a WAL it cannot replay (#8041).
        checkpoint_tolerating_writers(self.conn, "app database")
        logger.info("App database schema initialized")

    def save_provider(self, provider: Provider) -> Provider:
        """Save or update a provider."""
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO providers (id, name, provider_type, api_base, enabled, sort_order, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    name = excluded.name,
                    provider_type = excluded.provider_type,
                    api_base = excluded.api_base,
                    enabled = excluded.enabled,
                    sort_order = excluded.sort_order,
                    updated_at = excluded.updated_at
            """,
                [
                    provider.id,
                    provider.name,
                    provider.provider_type.value
                    if hasattr(provider.provider_type, "value")
                    else provider.provider_type,
                    provider.api_base,
                    provider.enabled,
                    provider.sort_order,
                    utc_now(),
                ],
            )
            self.conn.commit()
        return provider

    def get_provider(self, provider_id: str) -> Provider | None:
        """Get a provider by ID."""
        from fichero_server.models import ProviderType

        with self._lock:
            result = fetch_one(self.conn.execute(
                "SELECT * FROM providers WHERE id = ?", [provider_id]
            ))

        if not result:
            return None

        return Provider(
            id=result[0],
            name=result[1],
            provider_type=ProviderType(result[2]),
            api_base=result[3],
            enabled=result[4],
            sort_order=result[5],
            created_at=ensure_utc(result[6]),
            updated_at=ensure_utc(result[7]),
        )

    def list_providers(self) -> list[Provider]:
        """List all providers."""
        from fichero_server.models import ProviderType

        with self._lock:
            results = self.conn.execute(
                "SELECT * FROM providers ORDER BY sort_order, created_at"
            ).fetchall()

        return [
            Provider(
                id=row[0],
                name=row[1],
                provider_type=ProviderType(row[2]),
                api_base=row[3],
                enabled=row[4],
                sort_order=row[5],
                created_at=ensure_utc(row[6]),
                updated_at=ensure_utc(row[7]),
            )
            for row in results
        ]

    def delete_provider(self, provider_id: str):
        """Delete a provider and its associated models."""
        with self._lock:
            for model in self.list_models(provider_id=provider_id):
                self._delete_typed(model)

            provider = self.get_provider(provider_id)
            if provider:
                self._delete_typed(provider)
            self.conn.commit()

    def get_model(self, model_id: str) -> Model | None:
        """Get a model by ID."""
        from fichero_server.models import Model

        with self._lock:
            result = fetch_one(self.conn.execute(
                "SELECT * FROM models WHERE id = ?", [model_id]
            ))

        if not result:
            return None

        return Model(
            id=result[0],
            provider_id=result[1],
            name=result[2],
            model_id=result[3],
            capabilities=json.loads(result[4]) if result[4] else [],
            is_default=result[5],
            enabled=result[6],
            sort_order=result[7],
            input_cost=result[8],
            output_cost=result[9],
            created_at=ensure_utc(result[10]),
            updated_at=ensure_utc(result[11]),
        )

    def reparent_model(self, model_id: str, new_provider_id: str) -> Model | None:
        """Re-parent a model to a different provider. Used during provider dedup collapse."""
        with self._lock:
            self.conn.execute(
                "UPDATE models SET provider_id = ? WHERE id = ?",
                [new_provider_id, model_id],
            )
            self.conn.commit()
        return self.get_model(model_id)

    def save_model(self, model: Model) -> Model:
        """Save or update a model.

        Idempotent on (provider_id, model_id) — adding a model whose
        model_id already exists on the same provider updates the
        existing row instead of inserting a duplicate. Pre-fix, the
        UI's '+ Add Model' button on Settings → Providers could add
        the same Apple Vision row N times because conflict resolution
        was only keyed on `id` (the row primary key, which is fresh
        per add). Reproduced in #937.
        """
        # Check (provider_id, model_id) for an existing row. If found
        # and it's NOT the same id we're trying to write, redirect the
        # write to update that existing id — preserving its history
        # (created_at, sort_order, etc.) while accepting the caller's
        # name + capabilities + flags. (#937)
        #
        # When the caller's capabilities list is empty but the existing
        # row has caps, preserve the existing caps. This guards against
        # a UI that calls save_model without setting capabilities
        # (e.g. the +Add Model button on Settings → Providers) wiping
        # the badges that the seeded row or a prior save established.
        # (#939 follow-up — the providers route now sets canonical caps
        # for known model_ids; this is the belt-and-braces.)
        with self._lock:
            existing_row = fetch_one(self.conn.execute(
                "SELECT id, capabilities FROM models WHERE provider_id = ? AND model_id = ?",
                [model.provider_id, model.model_id],
            ))
            if existing_row and existing_row[0] != model.id:
                model = model.model_copy(update={"id": existing_row[0]})
            if existing_row and not (model.capabilities or []):
                # Preserve the existing caps when the incoming model
                # didn't carry any. \\\`capabilities\\\` is stored as a JSON
                # text column; decode it back to a list for the model
                # field. Falls back to [] on any decode error.
                try:
                    existing_caps = json.loads(existing_row[1] or "[]")
                    if isinstance(existing_caps, list) and existing_caps:
                        model = model.model_copy(update={"capabilities": existing_caps})
                except (json.JSONDecodeError, TypeError):
                    pass

            # Compute capabilities_json AFTER the preservation pass so
            # the JSON reflects the final model.capabilities (which may
            # have been re-hydrated from the existing row above).
            capabilities_json = (
                json.dumps(model.capabilities) if model.capabilities else "[]"
            )

            self.conn.execute(
                """
                INSERT INTO models (
                    id, provider_id, name, model_id, capabilities,
                    is_default, enabled, sort_order, input_cost, output_cost, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    provider_id = excluded.provider_id,
                    name = excluded.name,
                    model_id = excluded.model_id,
                    capabilities = excluded.capabilities,
                    is_default = excluded.is_default,
                    enabled = excluded.enabled,
                    sort_order = excluded.sort_order,
                    input_cost = excluded.input_cost,
                    output_cost = excluded.output_cost,
                    updated_at = excluded.updated_at
            """,
                [
                    model.id,
                    model.provider_id,
                    model.name,
                    model.model_id,
                    capabilities_json,
                    model.is_default,
                    model.enabled,
                    model.sort_order,
                    model.input_cost,
                    model.output_cost,
                    utc_now(),
                ],
            )
            self.conn.commit()
        return model

    def list_models(self, provider_id: str | None = None) -> list[Model]:
        """List models, optionally filtered by provider."""
        with self._lock:
            if provider_id:
                results = self.conn.execute(
                    "SELECT * FROM models WHERE provider_id = ? ORDER BY sort_order, name",
                    [provider_id],
                ).fetchall()
            else:
                results = self.conn.execute(
                    "SELECT * FROM models ORDER BY sort_order, name"
                ).fetchall()

        return [
            Model(
                id=row[0],
                provider_id=row[1],
                name=row[2],
                model_id=row[3],
                capabilities=json.loads(row[4]) if row[4] else [],
                is_default=row[5],
                enabled=row[6],
                sort_order=row[7],
                input_cost=row[8],
                output_cost=row[9],
                created_at=ensure_utc(row[10]),
                updated_at=ensure_utc(row[11]),
            )
            for row in results
        ]

    def get_default_model(self) -> tuple[str, str] | None:
        """Get the default provider and model.

        Checks category defaults first (text), then falls back to
        the legacy is_default column on models table.

        Returns:
            Tuple of (provider_type, model_id) or None if no default is set.
        """
        # Try text default from settings table first
        cat_default = self.get_default_model_for_category("llm")
        if cat_default:
            return cat_default

        # Legacy fallback: check is_default column on models table
        with self._lock:
            result = fetch_one(self.conn.execute("""
                SELECT p.provider_type, m.model_id
                FROM models m
                JOIN providers p ON m.provider_id = p.id
                WHERE m.is_default = TRUE AND m.enabled = TRUE AND p.enabled = TRUE
                ORDER BY m.updated_at DESC
                LIMIT 1
            """))

        if result:
            return (result[0], result[1])
        return None

    # =========================================================================
    # Settings (key-value store)
    # =========================================================================

    def get_setting(self, key: str) -> str | None:
        """Get a setting value by key (from memory after the first read)."""
        if key in self._settings:
            return self._settings[key]
        with self._lock:
            result = fetch_one(self.conn.execute(
                "SELECT value FROM settings WHERE key = ?", [key]
            ))
            self._settings[key] = result[0] if result else None
        return self._settings[key]

    def set_setting(self, key: str, value: str):
        """Set a setting value (upsert)."""


        now = utc_now()
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO settings (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT (key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = excluded.updated_at
            """,
                [key, value, now],
            )
            self.conn.commit()
            self._settings[key] = value

    def delete_setting(self, key: str):
        """Delete a setting."""
        with self._lock:  # the read, the delete, the commit and the cached value are one step
            value = self.get_setting(key)
            if value is None:
                return
            self._delete_typed(
                AppSetting(key=key, value=value, updated_at=utc_now()),
                key_field="key",
                table_name="settings",
            )
            self.conn.commit()
            self._settings[key] = None

    def get_ai_defaults(self) -> dict[str, str]:
        """Get all AI default settings as a dict.

        Use one set-based query rather than N per-key lookups so reads
        remain stable under concurrent workflow/API traffic.
        """
        keys = [
            "default_vision_provider",
            "default_vision_model",
            "default_text_provider",
            "default_text_model",
            "default_audio_provider",
            "default_audio_model",
            "default_video_provider",
            "default_video_model",
            "default_embeddings_provider",
            "default_embeddings_model",
            "default_small_provider",
            "default_small_model",
            "default_medium_provider",
            "default_medium_model",
            "default_large_provider",
            "default_large_model",
            "default_vision_small_provider",
            "default_vision_small_model",
            "default_vision_medium_provider",
            "default_vision_medium_model",
            "default_vision_large_provider",
            "default_vision_large_model",
            "default_primary_language",
            "default_temperature",
            "default_max_tokens",
            "default_prompt_prefix",
            "default_local_model",
        ]
        placeholders = ",".join(["?"] * len(keys))
        with self._lock:
            rows = self.conn.execute(
                f"SELECT key, value FROM settings WHERE key IN ({placeholders})",
                keys,
            ).fetchall()
        return {key: value for key, value in rows if value}

    def get_default_model_for_category(self, category: str) -> tuple[str, str] | None:
        """Get default (provider_type, model_id) for a tool category.

        Category mapping:
        - "vision" -> default_vision_provider / default_vision_model
        - "llm"    -> default_text_provider / default_text_model
        - "audio"  -> default_audio_provider / default_audio_model
        - "video"  -> default_video_provider / default_video_model

        Returns:
            Tuple of (provider_type, model_id) or None if not configured.
        """
        cat_map = {
            "vision": "vision",
            "llm": "text",
            "audio": "audio",
            "video": "video",
        }
        prefix = cat_map.get(category)
        if not prefix:
            return None
        provider = self.get_setting(f"default_{prefix}_provider")
        model = self.get_setting(f"default_{prefix}_model")
        if provider and model:
            return (provider, model)
        return None

    def reset_ai_defaults(self):
        """Reset AI defaults to factory values.

        Pre-fix this just deleted every default_* key, leaving the user
        with blank AI Defaults until the next engine launch re-ran
        bootstrap. Between reset and restart the Catalogue workflow
        would fail with the first-run "no $small model" error (#932
        reprise). Now we delete the bag and immediately re-seed
        with the Apple Intelligence factory baseline, so 'Reset' really
        means 'back to defaults' rather than 'empty everything.'

        Scope guarantee (#933): touches ONLY the default_* setting keys.
        Never modifies the providers or models tables — those have
        their own reset surface (per-screen \"Reset Providers and
        Models\" button — separate feature when shipped).
        """
        keys_to_delete = [
            "default_vision_provider", "default_vision_model",
            "default_text_provider", "default_text_model",
            "default_audio_provider", "default_audio_model",
            "default_video_provider", "default_video_model",
            "default_embeddings_provider", "default_embeddings_model",
            "default_small_provider", "default_small_model",
            "default_medium_provider", "default_medium_model",
            "default_large_provider", "default_large_model",
            "default_vision_small_provider", "default_vision_small_model",
            "default_vision_medium_provider", "default_vision_medium_model",
            "default_vision_large_provider", "default_vision_large_model",
            "default_primary_language",
            "default_temperature", "default_max_tokens", "default_prompt_prefix",
            "default_local_model", "default_chosen_because",
        ]
        for key in keys_to_delete:
            self.delete_setting(key)

        # Re-seed with the factory baseline for THIS Mac and build (#5520):
        # FACTORY_AI_DEFAULTS (the single tier-default table, #4325) less any
        # provider this build lacks, chosen by the one function the first-launch
        # bootstrap and the repair endpoint also use. The local model is left
        # unset: it then follows what this Mac runs and has installed.
        from fichero_server.llm.local_model_choice import machine_ai_defaults, record_chosen_because

        values, because = machine_ai_defaults()
        for key, value in values.items():
            self.set_setting(key, value)
        record_chosen_because(self, because)

    # =========================================================================
    # Model Profiles
    # =========================================================================

    def _row_to_model_profile(self, row) -> ModelProfile:
        params = ModelProfileParams(
            temperature=row[7],
            max_tokens=row[8],
            timeout=row[9],
            reasoning_effort=row[10],
        )
        try:
            extra = json.loads(row[12] or "{}")
        except (json.JSONDecodeError, TypeError):
            extra = {}
        if not isinstance(extra, dict):
            extra = {}
        return ModelProfile(
            id=row[0],
            name=row[1],
            provider=row[2],
            model=row[3],
            role=ModelProfileRole(row[4]),
            privacy=ModelProfilePrivacy(row[5]),
            local_only=bool(row[6]),
            params=params,
            api_base=row[11],
            extra=extra,
            created_at=ensure_utc(row[13]),
            updated_at=ensure_utc(row[14]),
        )

    def save_model_profile(self, profile: ModelProfile) -> ModelProfile:
        """Save or update a named model/provider profile."""
        now = utc_now()
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO model_profiles (
                    id, name, provider, model, role, privacy, local_only,
                    temperature, max_tokens, timeout, reasoning_effort,
                    api_base, extra, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    name = excluded.name,
                    provider = excluded.provider,
                    model = excluded.model,
                    role = excluded.role,
                    privacy = excluded.privacy,
                    local_only = excluded.local_only,
                    temperature = excluded.temperature,
                    max_tokens = excluded.max_tokens,
                    timeout = excluded.timeout,
                    reasoning_effort = excluded.reasoning_effort,
                    api_base = excluded.api_base,
                    extra = excluded.extra,
                    updated_at = excluded.updated_at
            """,
                [
                    profile.id,
                    profile.name,
                    profile.provider,
                    profile.model,
                    profile.role.value,
                    profile.privacy.value,
                    profile.local_only,
                    profile.params.temperature,
                    profile.params.max_tokens,
                    profile.params.timeout,
                    profile.params.reasoning_effort,
                    profile.api_base,
                    json.dumps(profile.extra or {}),
                    now,
                ],
            )
            self.conn.commit()
        return profile.model_copy(update={"updated_at": now})

    def get_model_profile(self, profile_id: str) -> ModelProfile | None:
        """Get a model profile by id."""
        with self._lock:
            row = fetch_one(self.conn.execute(
                "SELECT * FROM model_profiles WHERE id = ?", [profile_id]
            ))
        return self._row_to_model_profile(row) if row else None

    def get_model_profile_by_name(self, name: str) -> ModelProfile | None:
        """Get a model profile by exact display name."""
        with self._lock:
            row = fetch_one(self.conn.execute(
                "SELECT * FROM model_profiles WHERE name = ?", [name]
            ))
        return self._row_to_model_profile(row) if row else None

    def list_model_profiles(self) -> list[ModelProfile]:
        """List named model profiles in stable display order."""
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM model_profiles ORDER BY name, created_at"
            ).fetchall()
        return [self._row_to_model_profile(row) for row in rows]

    def delete_model_profile(self, profile_id: str) -> ModelProfile | None:
        """Delete a model profile by id."""
        profile = self.get_model_profile(profile_id)
        if profile is None:
            return None
        with self._lock:
            self._delete_typed(profile)
            self.conn.commit()
        return profile

    # =========================================================================
    # Users and sessions
    # =========================================================================

    def create_user(
        self,
        *,
        username: str,
        display_name: str,
        password_hash: str,
        is_owner: bool = False,
        active: bool = True,
        id: str | None = None,
    ) -> AccountUser:
        """Insert a new user row and return the typed record. ``id`` lets a caller audit the new id first."""
        user = AccountUser(
            **({"id": id} if id else {}),
            username=username.strip(),
            display_name=display_name.strip(),
            password_hash=password_hash,
            is_owner=is_owner,
            active=active,
        )
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO users (
                    id, username, display_name, password_hash,
                    is_owner, active, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                [
                    user.id,
                    user.username,
                    user.display_name,
                    user.password_hash,
                    user.is_owner,
                    user.active,
                    user.created_at,
                ],
            )
            self.conn.commit()
        if is_owner:
            self.grant_owner_on_known_libraries(user.id)
        return user

    def grant_owner_on_known_libraries(self, user_id: str) -> None:
        """An owner account owns every library this Mac has roles for (#5755). Idempotent; never
        lowers an existing role."""
        with self._lock:
            paths = [r[0] for r in self.conn.execute("SELECT DISTINCT library_path FROM library_roles").fetchall()]
        for path in paths:
            if self.get_library_role(user_id, path) is None:
                self.set_library_role(user_id=user_id, library_path=path, role="owner")

    def owner_user_ids(self) -> list[str]:
        """Ids of the active owner accounts."""
        with self._lock:
            return [r[0] for r in self.conn.execute("SELECT id FROM users WHERE is_owner AND active").fetchall()]

    def _row_to_user(self, row) -> AccountUser:
        return AccountUser(
            id=row[0],
            username=row[1],
            display_name=row[2],
            password_hash=row[3],
            is_owner=row[4],
            active=row[5],
            created_at=ensure_utc(row[6]),
        )

    def get_user_by_username(self, username: str) -> AccountUser | None:
        """Get a user row by username, EXACTLY: sign-in and authorization resolve the name as it was made, so 'Carol'
        and 'carol' that already exist side by side each stay themselves."""
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, username, display_name, password_hash,
                       is_owner, active, created_at
                FROM users
                WHERE username = ?
                """,
                [username.strip()],
            ))
        return self._row_to_user(result) if result else None

    def username_taken(self, username: str) -> bool:
        """Is this name taken, whatever its case? Asked only when a name is MADE (create, invite, redeem): a new
        'CAROL' beside 'carol' is refused, while lookups stay exact."""
        with self._lock:
            row = fetch_one(self.conn.execute(
                "SELECT 1 FROM users WHERE lower(username) = lower(?) LIMIT 1", [username.strip()]
            ))
        return row is not None

    @contextlib.contextmanager
    def _lock_within(self, wait: float | None):
        """The lock, waiting at most `wait` seconds (None: as long as it takes). Raises `AppDatabaseBusy`."""
        if wait is None:
            with self._lock:
                yield
            return
        if not self._lock.acquire(timeout=wait):
            raise AppDatabaseBusy(f"the app database was busy for {wait:g} s")
        try:
            yield
        finally:
            self._lock.release()

    def get_user(self, user_id: str, *, wait: float | None = None) -> AccountUser | None:
        """Get a user by ID."""
        with self._lock_within(wait):
            result = fetch_one(self.conn.execute(
                """
                SELECT id, username, display_name, password_hash,
                       is_owner, active, created_at
                FROM users
                WHERE id = ?
                """,
                [user_id],
            ))
        return self._row_to_user(result) if result else None

    def list_users(self) -> list[AccountUser]:
        """List all users, owner-first."""
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT id, username, display_name, password_hash,
                       is_owner, active, created_at
                FROM users
                ORDER BY is_owner DESC, created_at, username
                """
            ).fetchall()
        return [self._row_to_user(row) for row in rows]

    def set_password(self, user_id: str, password_hash: str) -> AccountUser | None:
        """Update a user's password hash."""
        self._update_user_fk_safe(
            "password_hash = ?",
            [password_hash],
            user_id,
        )
        return self.get_user(user_id)

    def set_active(self, user_id: str, active: bool) -> AccountUser | None:
        """Enable or disable a user."""
        self._update_user_fk_safe(
            "active = ?",
            [active],
            user_id,
        )
        return self.get_user(user_id)

    def set_display_name(self, user_id: str, display_name: str) -> AccountUser | None:
        """Update one user's display name."""
        self._update_user_fk_safe("display_name = ?", [display_name.strip()], user_id)
        return self.get_user(user_id)

    def set_is_owner(self, user_id: str, is_owner: bool) -> AccountUser | None:
        """Update one user's app-wide owner status."""
        self._update_user_fk_safe("is_owner = ?", [is_owner], user_id)
        if is_owner:
            self.grant_owner_on_known_libraries(user_id)
        return self.get_user(user_id)

    def delete_user(self, user_id: str) -> bool:
        """Delete a user and the credentials and grants that depend on it."""
        with self._lock:
            exists = fetch_one(self.conn.execute("SELECT 1 FROM users WHERE id = ?", [user_id]))
            if exists is None:
                return False
            for table in (
                "library_acl_overrides",
                "library_roles",
                "sessions",
                "devices",
                "enrollment_secrets",
            ):
                self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", [user_id])
            self.conn.execute("DELETE FROM users WHERE id = ?", [user_id])
            self.conn.commit()
        return True

    #: Every table whose rows point at ``users`` (#5347). A new one must be added here, or
    #: updating a person who has rows in it fails -- see ``_update_user_fk_safe``.
    _USER_REFERENCING_TABLES = (
        "sessions",
        "enrollment_secrets",
        "devices",
        "library_roles",
        "library_acl_overrides",
    )

    def _update_user_fk_safe(
        self,
        set_clause: str,
        params: list[object],
        user_id: str,
    ) -> None:
        """Update one user row while preserving every reference to it across DuckDB FK limits.

        DuckDB turns an UPDATE of an indexed column (``idx_users_owner``) into delete + insert,
        which a foreign key refuses while any row still points at the user. So every referencing
        row is set aside and put back around the update. Only ACL rows were set aside before, so
        promoting anyone who had ever signed in or paired a device failed (#5347).

        NOT one transaction, deliberately: DuckDB's foreign-key check does not see deletes made
        earlier in the same transaction, so the update would still be refused. Each statement
        commits on its own; if anything fails part way, the rows set aside are put back before
        the error is raised, so a person never loses their sessions, devices or roles.
        """
        with self._lock:
            kept: list[tuple[str, list[str], list[tuple]]] = []
            for table in self._USER_REFERENCING_TABLES:
                cursor = self.conn.execute(f"SELECT * FROM {table} WHERE user_id = ?", [user_id])
                columns = [d[0] for d in cursor.description]
                kept.append((table, columns, cursor.fetchall()))

            def put_back() -> None:
                for table, columns, rows in kept:
                    have = {r[0] for r in self.conn.execute(
                        f"SELECT {columns[0]} FROM {table} WHERE user_id = ?", [user_id]).fetchall()}
                    missing = [r for r in rows if r[0] not in have]
                    if missing:
                        marks = ", ".join("?" for _ in columns)
                        self.conn.executemany(
                            f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})", missing
                        )

            try:
                for table in reversed(self._USER_REFERENCING_TABLES):
                    self.conn.execute(f"DELETE FROM {table} WHERE user_id = ?", [user_id])
                self.conn.execute(f"UPDATE users SET {set_clause} WHERE id = ?", [*params, user_id])
            finally:
                put_back()
            self.conn.commit()

    # =========================================================================
    # Library ACLs
    # =========================================================================

    def _row_to_library_role(self, row) -> LibraryRole:
        return LibraryRole(
            id=row[0],
            user_id=row[1],
            library_path=row[2],
            role=row[3],
            created_at=ensure_utc(row[4]),
            updated_at=ensure_utc(row[5]),
        )

    def _row_to_library_acl_override(self, row) -> LibraryAclOverride:
        return LibraryAclOverride(
            id=row[0],
            user_id=row[1],
            library_path=row[2],
            target_id=row[3],
            effect=row[4],
            created_at=ensure_utc(row[5]),
            updated_at=ensure_utc(row[6]),
        )

    def set_library_role(
        self,
        *,
        user_id: str,
        library_path: str,
        role: str,
    ) -> LibraryRole:
        """Create or update a user's role for one library."""
        now = utc_now()
        existing = self.get_library_role(user_id, library_path)
        row = LibraryRole(
            user_id=user_id,
            library_path=library_path,
            role=role,
            updated_at=now,
        )
        if existing:
            row.id = existing.id
            row.created_at = existing.created_at
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO library_roles (
                    id, user_id, library_path, role, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (user_id, library_path) DO UPDATE SET
                    role = excluded.role,
                    updated_at = excluded.updated_at
                """,
                [
                    row.id,
                    row.user_id,
                    row.library_path,
                    row.role,
                    row.created_at,
                    row.updated_at,
                ],
            )
            self.conn.commit()
        return self.get_library_role(user_id, library_path) or row

    def get_library_role(
        self, user_id: str, library_path: str
    ) -> LibraryRole | None:
        """Return a user's role for one library."""
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, user_id, library_path, role, created_at, updated_at
                FROM library_roles
                WHERE user_id = ? AND library_path = ?
                """,
                [user_id, library_path],
            ))
        return self._row_to_library_role(result) if result else None

    def list_library_roles(self, library_path: str) -> list[LibraryRole]:
        """Return all roles for a library."""
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT id, user_id, library_path, role, created_at, updated_at
                FROM library_roles
                WHERE library_path = ?
                ORDER BY created_at, user_id
                """,
                [library_path],
            ).fetchall()
        return [self._row_to_library_role(row) for row in rows]

    def list_library_roles_for_user(self, user_id: str) -> list[LibraryRole]:
        """Return all whole-library roles for one user."""
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT id, user_id, library_path, role, created_at, updated_at
                FROM library_roles
                WHERE user_id = ?
                ORDER BY created_at, library_path
                """,
                [user_id],
            ).fetchall()
        return [self._row_to_library_role(row) for row in rows]

    def delete_library_role(self, user_id: str, library_path: str) -> None:
        """Remove a user's role for one library (revoke). Idempotent."""
        with self._lock:
            self.conn.execute(
                "DELETE FROM library_roles WHERE user_id = ? AND library_path = ?",
                [user_id, library_path],
            )
            self.conn.commit()

    def set_library_acl_override(
        self,
        *,
        user_id: str,
        library_path: str,
        target_id: str,
        effect: str,
    ) -> LibraryAclOverride:
        """Create or update a grant/deny override for one target subtree."""
        now = utc_now()
        existing = self.get_library_acl_override(user_id, library_path, target_id)
        row = LibraryAclOverride(
            user_id=user_id,
            library_path=library_path,
            target_id=target_id,
            effect=effect,
            updated_at=now,
        )
        if existing:
            row.id = existing.id
            row.created_at = existing.created_at
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO library_acl_overrides (
                    id, user_id, library_path, target_id, effect, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (user_id, library_path, target_id) DO UPDATE SET
                    effect = excluded.effect,
                    updated_at = excluded.updated_at
                """,
                [
                    row.id,
                    row.user_id,
                    row.library_path,
                    row.target_id,
                    row.effect,
                    row.created_at,
                    row.updated_at,
                ],
            )
            self.conn.commit()
        return self.get_library_acl_override(user_id, library_path, target_id) or row

    def get_library_acl_override(
        self, user_id: str, library_path: str, target_id: str
    ) -> LibraryAclOverride | None:
        """Return one exact-target ACL override, if any."""
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, user_id, library_path, target_id, effect, created_at, updated_at
                FROM library_acl_overrides
                WHERE user_id = ? AND library_path = ? AND target_id = ?
                """,
                [user_id, library_path, target_id],
            ))
        return self._row_to_library_acl_override(result) if result else None

    def list_library_acl_overrides(
        self, user_id: str, library_path: str
    ) -> list[LibraryAclOverride]:
        """Return a user's target overrides for one library."""
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT id, user_id, library_path, target_id, effect, created_at, updated_at
                FROM library_acl_overrides
                WHERE user_id = ? AND library_path = ?
                ORDER BY created_at, target_id
                """,
                [user_id, library_path],
            ).fetchall()
        return [self._row_to_library_acl_override(row) for row in rows]

    def create_session(
        self,
        user_id: str,
        token_hash: str,
        device_label: str | None,
        ttl: timedelta,
        client_id: str | None = None,
    ) -> AccountSession:
        """Insert a new session row and return the typed record."""
        now = utc_now()
        session = AccountSession(
            user_id=user_id,
            token_hash=token_hash,
            device_label=(device_label or "").strip(),
            created_at=now,
            last_seen_at=now,
            expires_at=now + ttl,
        )
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO sessions (
                    id, user_id, token_hash, device_label,
                    created_at, last_seen_at, expires_at, revoked, client_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                [
                    session.id,
                    session.user_id,
                    session.token_hash,
                    session.device_label,
                    session.created_at,
                    session.last_seen_at,
                    session.expires_at,
                    session.revoked,
                    client_id,
                ],
            )
            self.conn.commit()
        return session

    def _row_to_session(self, row) -> AccountSession:
        return AccountSession(
            id=row[0],
            user_id=row[1],
            token_hash=row[2],
            device_label=row[3] or "",
            created_at=ensure_utc(row[4]),
            last_seen_at=ensure_utc(row[5]),
            expires_at=ensure_utc(row[6]),
            revoked=row[7],
        )

    def get_session_by_token_hash(self, token_hash: str) -> AccountSession | None:
        """Get a session by its stored token hash."""
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, user_id, token_hash, device_label,
                       created_at, last_seen_at, expires_at, revoked
                FROM sessions
                WHERE token_hash = ?
                """,
                [token_hash],
            ))
        return self._row_to_session(result) if result else None

    def get_session(self, session_id: str) -> AccountSession | None:
        """Get a session by its row id."""
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, user_id, token_hash, device_label,
                       created_at, last_seen_at, expires_at, revoked
                FROM sessions
                WHERE id = ?
                """,
                [session_id],
            ))
        return self._row_to_session(result) if result else None

    def list_sessions(self, user_id: str | None = None) -> list[AccountSession]:
        """List active sessions, optionally scoped to one user."""
        now = utc_now()
        with self._lock:
            if user_id is None:
                rows = self.conn.execute(
                    """
                    SELECT id, user_id, token_hash, device_label,
                           created_at, last_seen_at, expires_at, revoked
                    FROM sessions
                    WHERE revoked = FALSE AND expires_at > ?
                    ORDER BY last_seen_at DESC, created_at DESC
                    """,
                    [now],
                ).fetchall()
            else:
                rows = self.conn.execute(
                    """
                    SELECT id, user_id, token_hash, device_label,
                           created_at, last_seen_at, expires_at, revoked
                    FROM sessions
                    WHERE user_id = ? AND revoked = FALSE AND expires_at > ?
                    ORDER BY last_seen_at DESC, created_at DESC
                    """,
                    [user_id, now],
                ).fetchall()
        return [self._row_to_session(row) for row in rows]

    def touch_session(
        self,
        token_hash: str,
        when: datetime | None = None,
        expires_at: datetime | None = None,
    ) -> None:
        """Update the last-seen timestamp for a session."""
        now = when or utc_now()
        with self._lock:
            if expires_at is None:
                self.conn.execute(
                    "UPDATE sessions SET last_seen_at = ? WHERE token_hash = ?",
                    [now, token_hash],
                )
            else:
                self.conn.execute(
                    "UPDATE sessions SET last_seen_at = ?, expires_at = ? WHERE token_hash = ?",
                    [now, expires_at, token_hash],
                )
            self.conn.commit()
        return None

    def revoke_session(self, token_hash: str) -> AccountSession | None:
        """Mark one session as revoked."""
        with self._lock:
            self.conn.execute(
                "UPDATE sessions SET revoked = TRUE WHERE token_hash = ?",
                [token_hash],
            )
            self.conn.commit()
        return self.get_session_by_token_hash(token_hash)

    def revoke_session_by_id(self, session_id: str) -> AccountSession | None:
        """Mark one session as revoked by row id."""
        with self._lock:
            self.conn.execute(
                "UPDATE sessions SET revoked = TRUE WHERE id = ?",
                [session_id],
            )
            self.conn.commit()
        return self.get_session(session_id)

    def revoke_all_for_user(self, user_id: str, *, keep_token_hash: str | None = None) -> None:
        """Drop all session rows for one user, except the one named by `keep_token_hash` (the caller's own, on a password change)."""
        with self._lock:
            self.conn.execute(
                "DELETE FROM sessions WHERE user_id = ? AND token_hash IS DISTINCT FROM ?",
                [user_id, keep_token_hash],
            )
            self.conn.commit()

    def revoke_all_devices_for_user(self, user_id: str) -> None:
        """Drop all paired-device rows for one user."""
        with self._lock:
            self.conn.execute(
                "DELETE FROM devices WHERE user_id = ?",
                [user_id],
            )
            self.conn.commit()

    # =========================================================================
    # Invites
    # =========================================================================

    def create_invite(
        self,
        *,
        username: str,
        display_name: str,
        token_hash: str,
        channel: str,
        ttl: timedelta,
        id: str | None = None,
    ) -> AccountInvite:
        """Insert a new invite row and return the typed record. ``id`` lets a caller audit the new id first."""
        now = utc_now()
        invite = AccountInvite(
            **({"id": id} if id else {}),
            username=username.strip(),
            display_name=display_name.strip(),
            token_hash=token_hash,
            created_at=now,
            expires_at=now + ttl,
            channel=channel,
        )
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO invites (
                    id, username, display_name, token_hash,
                    created_at, expires_at, channel, consumed_at, revoked
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    invite.id,
                    invite.username,
                    invite.display_name,
                    invite.token_hash,
                    invite.created_at,
                    invite.expires_at,
                    invite.channel,
                    invite.consumed_at,
                    invite.revoked,
                ],
            )
            self.conn.commit()
        return invite

    def _row_to_invite(self, row) -> AccountInvite:
        return AccountInvite(
            id=row[0],
            username=row[1],
            display_name=row[2],
            token_hash=row[3],
            created_at=ensure_utc(row[4]),
            expires_at=ensure_utc(row[5]),
            channel=row[6],
            consumed_at=ensure_utc(row[7]),
            revoked=row[8],
        )

    def get_invite(self, invite_id: str) -> AccountInvite | None:
        """Get an invite by row id."""
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, username, display_name, token_hash,
                       created_at, expires_at, channel, consumed_at, revoked
                FROM invites
                WHERE id = ?
                """,
                [invite_id],
            ))
        return self._row_to_invite(result) if result else None

    def get_invite_by_token_hash(self, token_hash: str) -> AccountInvite | None:
        """Get an invite by stored token hash."""
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, username, display_name, token_hash,
                       created_at, expires_at, channel, consumed_at, revoked
                FROM invites
                WHERE token_hash = ?
                """,
                [token_hash],
            ))
        return self._row_to_invite(result) if result else None

    def list_pending_invites(self) -> list[AccountInvite]:
        """List invites that are still redeemable."""
        now = utc_now()
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT id, username, display_name, token_hash,
                       created_at, expires_at, channel, consumed_at, revoked
                FROM invites
                WHERE revoked = FALSE AND consumed_at IS NULL AND expires_at > ?
                ORDER BY created_at DESC, username
                """,
                [now],
            ).fetchall()
        return [self._row_to_invite(row) for row in rows]

    def get_pending_invite_for_username(self, username: str) -> AccountInvite | None:
        """Get the latest redeemable invite for one username, if any."""
        now = utc_now()
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, username, display_name, token_hash,
                       created_at, expires_at, channel, consumed_at, revoked
                FROM invites
                WHERE username = ? AND revoked = FALSE AND consumed_at IS NULL AND expires_at > ?
                ORDER BY created_at DESC
                LIMIT 1
                """,
                [username.strip(), now],
            ))
        return self._row_to_invite(result) if result else None

    def revoke_invite(self, invite_id: str) -> AccountInvite | None:
        """Mark one invite as revoked."""
        with self._lock:
            self.conn.execute(
                "UPDATE invites SET revoked = TRUE WHERE id = ?",
                [invite_id],
            )
            self.conn.commit()
        return self.get_invite(invite_id)

    def consume_invite(self, invite_id: str, *, when: datetime | None = None) -> AccountInvite | None:
        """Mark one invite as consumed."""
        consumed_at = when or utc_now()
        with self._lock:
            self.conn.execute(
                "UPDATE invites SET consumed_at = ? WHERE id = ?",
                [consumed_at, invite_id],
            )
            self.conn.commit()
        return self.get_invite(invite_id)

    # =========================================================================
    # Enrollment secrets
    # =========================================================================

    def create_enrollment_secret(self, *, user_id: str, token_hash: str) -> EnrollmentSecret:
        """Persist a hashed grant that can mint independent device credentials."""
        secret = EnrollmentSecret(user_id=user_id, token_hash=token_hash)
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO enrollment_secrets (id, user_id, token_hash, created_at, revoked)
                VALUES (?, ?, ?, ?, ?)
                """,
                [secret.id, secret.user_id, secret.token_hash, secret.created_at, secret.revoked],
            )
            self.conn.commit()
        return secret

    def revoke_enrollment_secrets(self, user_id: str | None = None) -> int:
        """Retire every live enrollment secret (of one person, or of all); a later redeem is refused. Returns how many."""
        sql = "UPDATE enrollment_secrets SET revoked = TRUE WHERE revoked = FALSE"
        params: list[str] = []
        if user_id is not None:
            sql += " AND user_id = ?"
            params.append(user_id)
        with self._lock:
            count = len(self.conn.execute(sql + " RETURNING id", params).fetchall())
            self.conn.commit()
        return count

    def get_enrollment_secret_by_token_hash(self, token_hash: str) -> EnrollmentSecret | None:
        """Return a persistent enrollment grant by its stored hash."""
        with self._lock:
            row = fetch_one(self.conn.execute(
                """
                SELECT id, user_id, token_hash, created_at, revoked
                FROM enrollment_secrets
                WHERE token_hash = ?
                """,
                [token_hash],
            ))
        if row is None:
            return None
        return EnrollmentSecret(
            id=row[0],
            user_id=row[1],
            token_hash=row[2],
            created_at=ensure_utc(row[3]),
            revoked=row[4],
        )

    # =========================================================================
    # Devices
    # =========================================================================

    def create_client(
        self, *, user_id: str, kind: str, name: str, host: str = "", public_key_pem: str, key_algorithm: str = ML_DSA_65_ALGORITHM,
    ) -> AccountClient:
        """Register a client's public key for a person (multiuser-always-on)."""
        client = AccountClient(
            user_id=user_id, kind=kind, name=name.strip(), host=host.strip(), public_key_pem=public_key_pem,
            key_algorithm=key_algorithm,
        )
        with self._lock:
            self.conn.execute(
                "INSERT INTO clients (id, user_id, kind, name, host, public_key_pem, created_at, key_algorithm) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [client.id, client.user_id, client.kind, client.name, client.host,
                 client.public_key_pem, client.created_at, client.key_algorithm],
            )
            self.conn.commit()
        return client

    def live_clients_by_public_key(self, public_key_pem: str) -> list[AccountClient]:
        """Every live client holding exactly this public key, oldest first (the synced key's other devices)."""
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, user_id, kind, name, host, public_key_pem, created_at, revoked_at, key_algorithm "
                "FROM clients WHERE public_key_pem = ? AND revoked_at IS NULL ORDER BY created_at, id",
                [public_key_pem],
            ).fetchall()
        return [
            AccountClient(
                id=r[0], user_id=r[1], kind=r[2], name=r[3], host=r[4] or "", public_key_pem=r[5],
                created_at=ensure_utc(r[6]), revoked_at=None, key_algorithm=r[8] or P256_ALGORITHM,
            )
            for r in rows
        ]

    def public_key_was_revoked(self, public_key_pem: str) -> bool:
        """True when any client holding this key was revoked: the key can no longer register new devices."""
        with self._lock:
            row = fetch_one(self.conn.execute(
                "SELECT 1 FROM clients WHERE public_key_pem = ? AND revoked_at IS NOT NULL LIMIT 1", [public_key_pem]
            ))
        return row is not None

    def user_has_key(self, user_id: str) -> bool:
        with self._lock:
            row = fetch_one(self.conn.execute(
                "SELECT 1 FROM clients WHERE user_id = ? AND public_key_pem <> '' AND revoked_at IS NULL AND key_algorithm = ? LIMIT 1",
                [user_id, ML_DSA_65_ALGORITHM],
            ))
        return row is not None

    def migrate_device_tokens_to_clients(self) -> int:
        """Give each live paired device a keyless `device` client with the device's id (multiuser.migrate-device-tokens).

        The old token keeps working; nothing can sign in as the client until it registers a key. Idempotent."""
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, user_id, name, created_at FROM devices "
                "WHERE revoked = FALSE AND id NOT IN (SELECT id FROM clients)"
            ).fetchall()
            for device_id, user_id, name, created_at in rows:
                self.conn.execute(
                    "INSERT INTO clients (id, user_id, kind, name, host, public_key_pem, created_at) "
                    "VALUES (?, ?, 'device', ?, '', '', ?)",
                    [device_id, user_id, name, created_at],
                )
            self.conn.commit()
        return len(rows)

    def get_client(self, client_id: str) -> AccountClient | None:
        with self._lock:
            row = fetch_one(self.conn.execute(
                "SELECT id, user_id, kind, name, host, public_key_pem, created_at, revoked_at, key_algorithm "
                "FROM clients WHERE id = ?",
                [client_id],
            ))
        if row is None:
            return None
        return AccountClient(
            id=row[0], user_id=row[1], kind=row[2], name=row[3], host=row[4] or "", public_key_pem=row[5],
            created_at=ensure_utc(row[6]), revoked_at=ensure_utc(row[7]) if row[7] else None,
            key_algorithm=row[8] or P256_ALGORITHM,
        )

    def replace_client_key(self, client_id: str, public_key_pem: str, key_algorithm: str) -> bool:
        """Swap a live client's sign-in key in one statement; False when the client is revoked or unknown."""
        with self._lock:
            live = fetch_one(self.conn.execute(
                "SELECT 1 FROM clients WHERE id = ? AND revoked_at IS NULL AND public_key_pem <> ''", [client_id]
            ))
            if live is None:
                return False
            self.conn.execute(
                "UPDATE clients SET public_key_pem = ?, key_algorithm = ? WHERE id = ?",
                [public_key_pem, key_algorithm, client_id],
            )
            self.conn.commit()
        return True

    def revoke_client(self, client_id: str) -> None:
        """End a client: it can no longer sign in and every session it opened stops working."""
        with self._lock:
            self.conn.execute(
                "UPDATE clients SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL", [utc_now(), client_id]
            )
            self.conn.execute("UPDATE sessions SET revoked = TRUE WHERE client_id = ?", [client_id])
            self.conn.commit()

    def session_client(self, token_hash: str) -> AccountClient | None:
        """The client a session was signed in through, in one read (None for password and device sessions)."""
        with self._lock:
            row = fetch_one(self.conn.execute(
                "SELECT c.id, c.user_id, c.kind, c.name, c.host, c.public_key_pem, c.created_at, c.revoked_at, c.key_algorithm "
                "FROM sessions s JOIN clients c ON c.id = s.client_id WHERE s.token_hash = ?",
                [token_hash],
            ))
        if row is None:
            return None
        return AccountClient(
            id=row[0], user_id=row[1], kind=row[2], name=row[3], host=row[4] or "", public_key_pem=row[5],
            created_at=ensure_utc(row[6]), revoked_at=ensure_utc(row[7]) if row[7] else None,
            key_algorithm=row[8] or P256_ALGORITHM,
        )

    def create_device(
        self,
        *,
        name: str,
        user_id: str,
        token_hash: str,
        ttl: timedelta = timedelta(days=90),
    ) -> Device:
        """Insert a paired device credential and return the typed record."""
        now = utc_now()
        device = Device(
            name=name.strip(),
            user_id=user_id,
            token_hash=token_hash,
            created_at=now,
            last_seen=now,
            expires_at=now + ttl,
        )
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO devices (
                    id, name, user_id, token_hash,
                    created_at, last_seen, expires_at, revoked
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    device.id,
                    device.name,
                    device.user_id,
                    device.token_hash,
                    device.created_at,
                    device.last_seen,
                    device.expires_at,
                    device.revoked,
                ],
            )
            self.conn.commit()
        return device

    def _row_to_device(self, row) -> Device:
        return Device(
            id=row[0],
            name=row[1],
            user_id=row[2],
            token_hash=row[3],
            created_at=ensure_utc(row[4]),
            last_seen=ensure_utc(row[5]),
            expires_at=ensure_utc(row[6]),
            revoked=row[7],
        )

    def get_device(self, device_id: str) -> Device | None:
        """Return one paired device by id."""
        with self._lock:
            result = fetch_one(self.conn.execute(
                """
                SELECT id, name, user_id, token_hash,
                       created_at, last_seen, expires_at, revoked
                FROM devices
                WHERE id = ?
                """,
                [device_id],
            ))
        return self._row_to_device(result) if result else None

    def get_device_by_token_hash(self, token_hash: str, *, wait: float | None = None) -> Device | None:
        """Return one paired device by stored token hash. `wait` bounds the lock (auth must never hang)."""
        with self._lock_within(wait):
            result = fetch_one(self.conn.execute(
                """
                SELECT id, name, user_id, token_hash,
                       created_at, last_seen, expires_at, revoked
                FROM devices
                WHERE token_hash = ?
                """,
                [token_hash],
            ))
        return self._row_to_device(result) if result else None

    def list_devices(self) -> list[Device]:
        """List all paired devices."""
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT id, name, user_id, token_hash,
                       created_at, last_seen, expires_at, revoked
                FROM devices
                ORDER BY revoked, created_at, name
                """
            ).fetchall()
        return [self._row_to_device(row) for row in rows]

    def touch_device(
        self,
        token_hash: str,
        when: datetime | None = None,
    ) -> None:
        """Update the last-seen timestamp for a device token."""
        now = when or utc_now()
        with self._lock:
            self.conn.execute(
                "UPDATE devices SET last_seen = ? WHERE token_hash = ?",
                [now, token_hash],
            )
            self.conn.commit()
        return None

    def set_device_paired_by(self, device_id: str, paired_by_device_id: str | None) -> None:
        """Record which paired device minted the code that paired `device_id` (#5351)."""
        with self._lock:
            self.conn.execute(
                "UPDATE devices SET paired_by_device_id = ? WHERE id = ?", [paired_by_device_id, device_id]
            )
            self.conn.commit()

    def set_device_route(self, device_id: str, route: str | None) -> None:
        """Record the route a device paired over: "lan" (direct, .local or the LAN) or "tailnet"."""
        with self._lock:
            self.conn.execute("UPDATE devices SET paired_route = ? WHERE id = ?", [route, device_id])
            self.conn.commit()

    def device_route(self, device_id: str) -> str | None:
        with self._lock:
            row = fetch_one(self.conn.execute("SELECT paired_route FROM devices WHERE id = ?", [device_id]))
        return row[0] if row else None

    def device_paired_by(self) -> dict[str, str]:
        """device id -> the paired device that paired it (devices paired by the host are absent)."""
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, paired_by_device_id FROM devices WHERE paired_by_device_id IS NOT NULL"
            ).fetchall()
        return {row[0]: row[1] for row in rows}

    def devices_paired_through(self, device_id: str) -> list[str]:
        """Every device `device_id` paired, and theirs, down the chain (not `device_id` itself)."""
        parents = self.device_paired_by()
        found: list[str] = []
        frontier = [device_id]
        while frontier:
            frontier = [d for d, by in parents.items() if by in frontier and d not in found and d != device_id]
            found.extend(frontier)
        return found

    def revoke_device(self, device_id: str) -> Device | None:
        """Mark one paired device as revoked, and every device it paired (#5351)."""
        ids = [device_id, *self.devices_paired_through(device_id)]
        with self._lock:
            for one in ids:
                self.conn.execute("UPDATE devices SET revoked = TRUE WHERE id = ?", [one])
            self.conn.commit()
            for one in ids:
                self.revoke_client(one)
        from fichero_server.security import revocation

        revocation.notify(ids)  # open change streams of these devices end now (#5913)
        return self.get_device(device_id)

    def renew_device(
        self,
        device_id: str,
        *,
        token_hash: str,
        when: datetime | None = None,
        ttl: timedelta = timedelta(days=90),
    ) -> Device | None:
        """Rotate one paired device token and extend its expiry."""
        now = when or utc_now()
        expires_at = now + ttl
        with self._lock:
            self.conn.execute(
                """
                UPDATE devices
                SET token_hash = ?, last_seen = ?, expires_at = ?
                WHERE id = ? AND revoked = FALSE
                """,
                [token_hash, now, expires_at, device_id],
            )
            self.conn.commit()
        return self.get_device(device_id)

    def delete_model(self, model_id: str):
        """Delete a model."""
        model = self.get_model(model_id)
        if model:
            self._delete_typed(model)
        self.conn.commit()

    def _move_mcp_secrets_out(self) -> None:
        """Rows saved before #8070 hold real env/header values: move them to memory, leave references, note it, checkpoint."""
        moved = []
        for sid, name, env_json, headers_json in self.conn.execute("SELECT id, name, env, headers FROM mcp_servers").fetchall():
            env, headers = json.loads(env_json or "{}"), json.loads(headers_json or "{}")
            if not any(not mcp_secrets.is_ref(v) for v in (*env.values(), *headers.values())):
                continue
            mcp_secrets.hold_migrated(sid, env, headers)
            self.conn.execute(
                "UPDATE mcp_servers SET env = ?, headers = ? WHERE id = ?",
                [json.dumps(mcp_secrets.to_refs(sid, "env", env)), json.dumps(mcp_secrets.to_refs(sid, "headers", headers)), sid],
            )
            moved.append(name)
        if moved:
            note = "mcp_secrets_moved_out: " + ", ".join(moved)  # names only; the values went to memory for the app to take
            self.conn.execute(
                "INSERT INTO settings (key, value) VALUES ('mcp_secrets_migrated', ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value", [note])
            self.conn.execute("CHECKPOINT")

    def save_mcp_server(self, server):
        """Save or update an MCP server."""



        with self._lock:
            self.conn.execute(
                """
                INSERT INTO mcp_servers (
                    id, name, description, transport, command, args, env,
                    url, headers, tool_name_prefix, enabled, updated_at, available_to_chat
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    available_to_chat = excluded.available_to_chat,
                    name = excluded.name,
                    description = excluded.description,
                    transport = excluded.transport,
                    command = excluded.command,
                    args = excluded.args,
                    env = excluded.env,
                    url = excluded.url,
                    headers = excluded.headers,
                    tool_name_prefix = excluded.tool_name_prefix,
                    enabled = excluded.enabled,
                    updated_at = excluded.updated_at
            """,
                [
                    server.id,
                    server.name,
                    server.description,
                    server.transport,
                    server.command,
                    json.dumps(server.args),
                    json.dumps(mcp_secrets.to_refs(server.id, "env", server.env)),  # references only (#8070)
                    server.url,
                    json.dumps(mcp_secrets.to_refs(server.id, "headers", server.headers)),
                    server.tool_name_prefix,
                    server.enabled,
                    utc_now(),
                    bool(server.available_to_chat),
                ],
            )
            self.conn.commit()
        return server

    def get_mcp_server(self, server_id: str):
        """Get an MCP server by ID."""

        from fichero_server.models import MCPServer

        with self._lock:
            result = fetch_one(self.conn.execute(
                "SELECT * FROM mcp_servers WHERE id = ?", [server_id]
            ))

        if not result:
            return None

        return MCPServer(
            id=result[0],
            name=result[1],
            description=result[2],
            transport=result[3],
            command=result[4],
            args=json.loads(result[5]) if result[5] else [],
            env=mcp_secrets.resolve(result[0], "env", json.loads(result[6]) if result[6] else {}),
            url=result[7],
            headers=mcp_secrets.resolve(result[0], "headers", json.loads(result[8]) if result[8] else {}),
            tool_name_prefix=result[9],
            enabled=result[10],
            created_at=ensure_utc(result[11]),
            updated_at=ensure_utc(result[12]),
            available_to_chat=bool(result[13]) if len(result) > 13 else False,
        )

    def query_mcp_servers(self, **filters):
        """Query MCP servers with optional filters."""

        from fichero_server.models import MCPServer

        # Build WHERE clause from filters
        where_clauses = []
        params = []
        for key, value in filters.items():
            where_clauses.append(f"{key} = ?")
            params.append(value)

        where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

        with self._lock:
            results = self.conn.execute(
                f"SELECT * FROM mcp_servers {where_sql} ORDER BY name", params
            ).fetchall()

        servers = []
        for row in results:
            servers.append(
                MCPServer(
                    id=row[0],
                    name=row[1],
                    description=row[2],
                    transport=row[3],
                    command=row[4],
                    args=json.loads(row[5]) if row[5] else [],
                    env=mcp_secrets.resolve(row[0], "env", json.loads(row[6]) if row[6] else {}),
                    url=row[7],
                    headers=mcp_secrets.resolve(row[0], "headers", json.loads(row[8]) if row[8] else {}),
                    tool_name_prefix=row[9],
                    enabled=row[10],
                    created_at=ensure_utc(row[11]),
                    updated_at=ensure_utc(row[12]),
                    available_to_chat=bool(row[13]) if len(row) > 13 else False,
                )
            )

        return servers

    def delete_mcp_server(self, server_id: str):
        """Delete an MCP server."""
        server = self.get_mcp_server(server_id)
        if server:
            self._delete_typed(server)
            mcp_secrets.forget(server_id)
        self.conn.commit()

    def save_action_audit(self, audit: ActionAudit) -> ActionAudit:
        """Persist an app-scoped ActionAudit row."""
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO actionaudits (
                    id, action_name, actor, target_ids, params, before, after,
                    run_id, created_at, chain_seq, undone, inverse_of, prev_hash, row_hash,
                    client, device
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    client = excluded.client,
                    device = excluded.device,
                    action_name = excluded.action_name,
                    actor = excluded.actor,
                    target_ids = excluded.target_ids,
                    params = excluded.params,
                    before = excluded.before,
                    after = excluded.after,
                    run_id = excluded.run_id,
                    created_at = excluded.created_at,
                    chain_seq = excluded.chain_seq,
                    undone = excluded.undone,
                    inverse_of = excluded.inverse_of,
                    prev_hash = excluded.prev_hash,
                    row_hash = excluded.row_hash
                """,
                [
                    audit.id,
                    audit.action_name,
                    audit.actor,
                    json.dumps(audit.target_ids),
                    json.dumps(audit.params),
                    json.dumps(audit.before) if audit.before is not None else None,
                    json.dumps(audit.after) if audit.after is not None else None,
                    audit.run_id,
                    audit.created_at,
                    audit.chain_seq,
                    audit.undone,
                    audit.inverse_of,
                    audit.prev_hash,
                    audit.row_hash,
                    audit.client,
                    json.dumps(audit.device) if audit.device is not None else None,
                ],
            )
            self.conn.commit()
        return audit

    def save_chained_account_audit(self, audit: ActionAudit) -> ActionAudit:
        """Append an account-change row to the app audit chain: sequence, previous hash, keyed row hash.

        Same chain rules as the library's ``save_chained_audit``; the head is read and the row written
        under one lock so two changes cannot take the same sequence number.
        """
        from fichero_server.actions.audit_chain import compute_action_audit_hash, store_app_chain_anchor

        with self._lock:
            head = fetch_one(self.conn.execute(
                "SELECT chain_seq, row_hash FROM actionaudits WHERE chain_seq IS NOT NULL "
                "ORDER BY chain_seq DESC LIMIT 1"
            ))
            audit.created_at = utc_now()
            audit.chain_seq = (head[0] + 1) if head else 1
            audit.prev_hash = (head[1] or None) if head else None
            audit.row_hash = compute_action_audit_hash(audit, v2=True)
            saved = self.save_action_audit(audit)
            count = fetch_one(self.conn.execute("SELECT COUNT(*) FROM actionaudits WHERE chain_seq IS NOT NULL"))[0]
            store_app_chain_anchor(self, chain_count=count, head_row_hash=audit.row_hash)
            return saved

    def list_action_audits(self) -> list[ActionAudit]:
        """Return app-scoped ActionAudit rows in created order."""
        with self._lock:
            rows = self.conn.execute(
                """
                SELECT
                    id, action_name, actor, target_ids, params, before, after,
                    run_id, created_at, chain_seq, undone, inverse_of, prev_hash, row_hash,
                    client, device
                FROM actionaudits
                ORDER BY created_at, id
                """
            ).fetchall()
        return [
            ActionAudit(
                id=row[0],
                action_name=row[1],
                actor=row[2],
                target_ids=json.loads(row[3]) if row[3] else [],
                params=json.loads(row[4]) if row[4] else {},
                before=json.loads(row[5]) if row[5] else None,
                after=json.loads(row[6]) if row[6] else None,
                run_id=row[7],
                created_at=ensure_utc(row[8]),
                chain_seq=row[9],
                undone=row[10],
                inverse_of=row[11],
                prev_hash=row[12],
                row_hash=row[13] or "",
                client=row[14],
                device=json.loads(row[15]) if row[15] else None,
            )
            for row in rows
        ]

    def save_orchestration_rule(
        self, rule_id: str, *, name: str, definition: str, enabled: bool, created_at: datetime
    ) -> None:
        """Insert or replace one agent-write policy rule; `definition` is the whole rule as JSON."""
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO orchestration_rules (id, name, definition, enabled, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    name = excluded.name,
                    definition = excluded.definition,
                    enabled = excluded.enabled,
                    updated_at = excluded.updated_at
                """,
                [rule_id, name, definition, enabled, created_at, utc_now()],
            )
            self.conn.commit()

    def list_orchestration_rule_definitions(self) -> list[str]:
        """Every stored agent-write policy rule, as the JSON it was saved with."""
        with self._lock:
            rows = self.conn.execute(
                "SELECT definition FROM orchestration_rules ORDER BY created_at, id"
            ).fetchall()
        return [row[0] for row in rows]

    def delete_orchestration_rule(self, rule_id: str) -> None:
        """Delete one agent-write policy rule."""
        with self._lock:
            self.conn.execute("DELETE FROM orchestration_rules WHERE id = ?", [rule_id])
            self.conn.commit()

    def save_agent_write_audit(
        self,
        record_id: str,
        *,
        actor: str,
        action: str,
        payload: str,
        decision: str,
        rule_id: str | None,
        created_at: datetime,
    ) -> None:
        """Insert one agent write record, or store its new decision; `payload` is the whole record as JSON."""
        with self._lock:
            self.conn.execute(
                """
                INSERT INTO agent_write_audit (id, actor, action, payload, decision, rule_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (id) DO UPDATE SET
                    payload = excluded.payload,
                    decision = excluded.decision,
                    rule_id = excluded.rule_id
                """,
                [record_id, actor, action, payload, decision, rule_id, created_at],
            )
            self.conn.commit()

    def list_agent_write_audit_payloads(self) -> list[str]:
        """Every stored agent write record, as the JSON it was saved with."""
        with self._lock:
            rows = self.conn.execute(
                "SELECT payload FROM agent_write_audit ORDER BY created_at, id"
            ).fetchall()
        return [row[0] for row in rows]

    def _delete_typed(
        self,
        obj: BaseModel,
        *,
        key_field: str = "id",
        table_name: str | None = None,
    ) -> None:
        """Delete using a typed row object instead of raw id-only SQL."""
        table = table_name or self._TABLE_BY_MODEL_NAME.get(
            obj.__class__.__name__,
            f"{obj.__class__.__name__.lower()}s",
        )
        value = getattr(obj, key_field, None)
        if value is None:
            return
        with self._lock:
            self.conn.execute(
                f"DELETE FROM {table} WHERE {key_field} = ?",
                [value],
            )

    def close(self):
        """Close the database connection."""
        with self._lock:
            if self.conn:
                self.conn.close()
                logger.info("App database connection closed")


# Global app database instance
_app_db: AppDatabase | None = None
_app_db_create_lock = threading.Lock()


def get_app_db() -> AppDatabase:
    """Get or create the global app database instance.

    Created under a lock: at engine start the warm-up thread and the lifespan both ask for it, and two
    AppDatabase()s at once run the schema setup on two connections ("Catalog write-write conflict").
    The lock is plain, so nothing under AppDatabase.__init__ may call get_app_db (it would deadlock).
    """
    global _app_db
    if _app_db is None:
        with _app_db_create_lock:
            if _app_db is None:
                _app_db = AppDatabase()
    return _app_db


def device_token_migration_error() -> str | None:
    """The pending device-token migration's error type, without opening the app database (health must not)."""
    return _app_db.device_token_migration_error if _app_db is not None else None


def checkpoint_app_db() -> None:
    """At quit, write the app database's WAL into its file, so a quit that is cut short leaves nothing to replay
    (#5644). A checkpoint, not a close: a request still finishing may hold the connection."""
    if _app_db is None:
        return
    try:
        with _app_db._lock:
            _app_db.conn.execute("CHECKPOINT")
    except duckdb.Error as exc:
        logger.warning("app database not checkpointed at quit: %s", exc)
