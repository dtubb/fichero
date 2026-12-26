"""Backups of `app.duckdb` (`data.backup.app-database`, `data.backup.before-a-migration`, #8052).

The app database holds accounts, paired devices, client keys, roles, settings and the account audit chain; nothing else
can rebuild it. After a successful open and checkpoint the main file (no `.wal` needed: a checkpoint folded it in) is
copied beside itself as `app.duckdb.last-good-<UTC stamp>`; the copy is written under a temporary name, chmod 0600, and
renamed into place, so a failure leaves no partial backup. The newest `KEEP` are kept. The first open by a new release
makes one more copy, `app.duckdb.before-<release>`, before any migration runs.
"""

from __future__ import annotations

import logging
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from fichero_server import __version__
from fichero_server.core.duckdb_session import checkpoint_tolerating_writers, connect_utc, rebuild_secondary_indexes, rebuilt_after_replay

logger = logging.getLogger(__name__)

#: How many `last-good` copies are kept.
KEEP = 3
#: A staged release engine's "<version> <build>" (`api/main.py:RELEASE_STAMP`); absent in a source checkout.
_RELEASE_STAMP = Path(__file__).resolve().parents[1] / "release-stamp.txt"


def _release() -> str:
    if _RELEASE_STAMP.is_file():
        return "-".join(_RELEASE_STAMP.read_text(encoding="utf-8").split())
    return __version__


def _copy_atomically(source: Path, target: Path) -> None:
    partial = target.with_name(target.name + ".partial")
    try:
        shutil.copyfile(source, partial)
        os.chmod(partial, 0o600)  # accounts and client keys: the owner only (`perms-ext-sql-guard`)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def backups(path: Path) -> list[Path]:
    """The `last-good` copies of `path`, newest first."""
    return sorted(path.parent.glob(f"{path.name}.last-good-*"), reverse=True)


def newest_backup(path: Path) -> Path | None:
    found = backups(path)
    return found[0] if found else None


def back_up(path: Path) -> Path:
    """Copy the checkpointed `path` to a new `last-good` file and drop all but the newest `KEEP`."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = path.with_name(f"{path.name}.last-good-{stamp}")
    _copy_atomically(path, target)
    for old in backups(path)[KEEP:]:
        old.unlink(missing_ok=True)
    return target


def back_up_before_migration(path: Path) -> Path | None:
    """Copy `path` once per release, before this release migrates it; None when this release already did."""
    target = path.with_name(f"{path.name}.before-{_release()}")
    if target.exists():
        return None
    _copy_atomically(path, target)
    return target


def connect(path: Path):
    """Open the app database: keep its WAL short (`data.durability.app-database-wal-is-short`), and when the file
    existed, fold its WAL in and copy it before this release migrates it."""
    existed = path.exists()
    conn = connect_utc(str(path))
    conn.execute("SET checkpoint_threshold='256KB'")
    if existed:
        checkpoint_tolerating_writers(conn, "app database before a migration")
        back_up_before_migration(path)
    return conn


def after_open(conn, path: Path) -> None:
    """After a successful open and migration: checkpoint, then copy the file. A checkpoint that cannot run copies nothing."""
    if checkpoint_tolerating_writers(conn, "app database backup"):
        back_up(path)


INDEXES_REPAIRED_SETTING = "indexes_rebuilt_after_wal_replay_5644"


def repair_indexes_once(db) -> None:
    """Rebuild the app database's secondary indexes once, repairing any a WAL replay wrote stale before `connect_utc`
    rebuilt them at open (#5644). Every later open rebuilds only after a replay, in `connect_utc` (#8258)."""
    if db.get_setting(INDEXES_REPAIRED_SETTING):
        return
    failed = 0 if rebuilt_after_replay(db.path) else rebuild_secondary_indexes(db.conn)[1]
    if not failed:  # a failed index is tried again next open
        db.set_setting(INDEXES_REPAIRED_SETTING, "1")
