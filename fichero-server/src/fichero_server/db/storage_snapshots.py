"""Library snapshot management.

Creates, lists, restores, and deletes point-in-time snapshots of Fichero libraries.
Each snapshot exports DuckDB tables to Parquet and copies the LanceDB vector directory.

Snapshot metadata is stored as JSON alongside snapshot data:
    ~/Library/Application Support/com.fichero.fichero/snapshots/{library_name}/{snapshot_id}/
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
from datetime import datetime, timedelta, timezone
from fichero_server.core.timeutil import utc_now
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from fichero_server.core.duckdb_session import connect_utc

from fichero_server.db.library_paths import nfc_path
from fichero_server.security.path_security import resolve_snapshot_record_path
from fichero_server.db.storage import settings  # settings from core storage module

if TYPE_CHECKING:
    from fichero_server.models import LibrarySnapshot

logger = logging.getLogger(__name__)

DEFAULT_RETAINED_SNAPSHOTS = 10


def _file_size(path: Path) -> int:
    return path.stat().st_size if path.exists() and path.is_file() else 0


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        return _file_size(path)
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def _copy_model_file(src: str, dst: str) -> str:
    """Copy one file of a project's `models/` into a snapshot (#5539).

    Weights are written once when a model lands and never rewritten, so a hard link holds them
    at no disk cost (and survives the original's deletion); a card or any other JSON is rewritten
    in place (evaluations are added to it), so it is copied. A link that cannot be made (another
    volume) falls back to a copy.
    """
    if not src.endswith(".json"):
        try:
            os.link(src, dst)
            return dst
        except OSError:
            pass
    return shutil.copy2(src, dst)


def _restore_models(models_src: Path, lib_path: Path) -> list[str]:
    """Bring back every model the snapshot holds that the project no longer has (#5539).

    Never overwrites or removes: a model trained after the snapshot stays, and a model present in
    both is the same model (its id names its training job), so the project's copy is kept.
    """
    restored: list[str] = []
    if not models_src.is_dir():
        return restored
    target = lib_path / "models"
    for folder in sorted(models_src.iterdir()):
        dest = target / folder.name
        if dest.exists():
            continue
        target.mkdir(parents=True, exist_ok=True)
        if folder.is_dir():
            shutil.copytree(folder, dest)
        else:
            shutil.copy2(folder, dest)
        restored.append(folder.name)
    return restored


def _write_manifest(snapshot_root: Path, manifest: dict) -> None:
    (snapshot_root / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True),
        encoding="utf-8",
    )


def _quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _quiesce_library_database(library_path: Path, *, close: bool) -> None:
    """Drain/checkpoint manager-owned DuckDB work before file-level operations."""
    from fichero_server.db.manager import db_manager

    db_manager.quiesce_database(library_path, checkpoint=True, close=close)


def _load_known_library_config(library_path: Path):
    """Return the registered KnownLibrary row for a package, if any."""
    from fichero_server.db import Database
    from fichero_server.models import KnownLibrary

    registry_db_path = settings.global_library_path / "fichero.duckdb"
    if not registry_db_path.exists():
        return None

    registry_db = Database(registry_db_path)
    try:
        matches = registry_db.query(
            KnownLibrary,
            path=nfc_path(str(library_path.resolve())),
        )
        return matches[0] if matches else None
    finally:
        registry_db.conn.close()


def _list_known_libraries():
    """Return every known library; each gets a daily snapshot unless its interval says otherwise."""
    from fichero_server.db import Database
    from fichero_server.models import KnownLibrary

    registry_db_path = settings.global_library_path / "fichero.duckdb"
    if not registry_db_path.exists():
        return []

    registry_db = Database(registry_db_path)
    try:
        libraries = registry_db.all(KnownLibrary)
    finally:
        registry_db.conn.close()

    return list(libraries)


def _effective_interval(library) -> float:
    """A stored interval <= 0 (every registry row written before the daily default) means daily."""
    interval = library.snapshot_interval_seconds
    return interval if interval > 0 else DAILY_SNAPSHOT_INTERVAL_SECONDS


def _changed_since(library_path: Path, since: datetime) -> bool:
    """True when the library's database file or its write-ahead log was written after `since` (plus the copy's own checkpoint)."""
    # DuckDB keeps recent writes in fichero.duckdb.wal until a checkpoint, so the newer of the two files counts.
    mtimes = [
        f.stat().st_mtime for f in (library_path / "fichero.duckdb", library_path / "fichero.duckdb.wal") if f.exists()
    ]
    if not mtimes:
        return False
    modified = datetime.fromtimestamp(max(mtimes), tz=timezone.utc)
    return modified > since + timedelta(seconds=SNAPSHOT_OWN_CHECKPOINT_GRACE_S)


def _resolve_offsite_dir(
    library_path: Path,
    offsite_dir: str | Path | None,
) -> Path | None:
    if offsite_dir is not None:
        raw_value = str(offsite_dir).strip()
        return Path(raw_value).expanduser() if raw_value else None

    try:
        known_library = _load_known_library_config(library_path)
    except Exception:
        logger.exception("Could not load backup config for %s", library_path)
        return None

    if known_library is None or not known_library.snapshot_offsite_path:
        return None
    return Path(known_library.snapshot_offsite_path).expanduser()


def _copy_snapshot_offsite(
    snapshot_root: Path,
    library_name: str,
    snapshot_id: str,
    offsite_dir: Path,
) -> str:
    """Mirror a completed snapshot into a user-configured filesystem path."""
    target_root = offsite_dir / library_name / snapshot_id
    target_root.parent.mkdir(parents=True, exist_ok=True)
    if target_root.exists():
        shutil.rmtree(target_root)
    shutil.copytree(snapshot_root, target_root)
    return str(target_root)


def snapshot_library(
    library_path: str,
    reason: str = "",
    initiator: str = "user",
    initiator_id: str | None = None,
    run_id: str | None = None,
    auto_expire_days: int | None = None,
    max_snapshots: int = DEFAULT_RETAINED_SNAPSHOTS,
    offsite_dir: str | Path | None = None,
    include_files: bool = False,
    database: Any = None,
    rows_at_copy: dict[str, int] | None = None,
) -> "LibrarySnapshot":
    """Create a point-in-time snapshot of a library.

    Exports DuckDB tables to Parquet and copies the LanceDB vector directory.
    Snapshot metadata is stored in app.duckdb and the data lives in:
        ~/Library/Application Support/com.fichero.fichero/snapshots/{library_name}/{snapshot_id}/

    Args:
        library_path: Path to the .fichero package
        reason: Human-readable reason for the snapshot
        initiator: Who created this — "user", "ai", or "system"
        initiator_id: Optional agent_id or user_id
        run_id: Optional AI run_id for auto-created snapshots
        auto_expire_days: If set, snapshot auto-deletes after this many days
        database: The caller's own connection to this library, held and checkpointed with
            the managed ones while the file is copied (#5562).
        rows_at_copy: If given (with `database`), filled with every table's row count at
            the point the file was copied -- what a proof must compare the copy against,
            not a count taken after the exports and vectors, by which time live tables
            have moved on (#5562).

    Returns:
        LibrarySnapshot record with paths and sizes

    Raises:
        FileNotFoundError: If library_path doesn't exist
        RuntimeError: If DuckDB export or LanceDB copy fails
    """
    from fichero_server.models import LibrarySnapshot, SnapshotInitiatorType

    library_path_p = Path(nfc_path(library_path))
    if not library_path_p.exists():
        raise FileNotFoundError(f"Library not found: {library_path}")

    library_name = nfc_path(library_path_p.stem)  # "MyLibrary" from "MyLibrary.fichero"
    snapshot_id = str(uuid4())

    created_at = utc_now()

    # Snapshot directory: snapshots/{library_name}/{snapshot_id}/
    snapshot_root = settings.snapshots_dir / library_name / snapshot_id
    duckdb_export_dir = snapshot_root / "duckdb_export"
    duckdb_file_dir = snapshot_root / "duckdb_file"
    vectors_copy_dir = snapshot_root / "vectors_copy"
    lance_copy_dir = snapshot_root / "lance_copy"
    files_copy_dir = snapshot_root / "files_copy"
    models_copy_dir = snapshot_root / "models_copy"

    snapshot_root.mkdir(parents=True, exist_ok=True)
    duckdb_export_dir.mkdir(parents=True, exist_ok=True)
    duckdb_file_dir.mkdir(parents=True, exist_ok=True)

    # 1. Copy the DuckDB file as the restore source and keep the existing
    # Parquet export as a portable diagnostic sidecar for older callers.
    duckdb_size = 0
    db_path = library_path_p / "fichero.duckdb"
    if db_path.exists():
        try:
            # ONE atomic step: checkpoint and copy without releasing the lock
            # (#5070 review). The old pair — `_quiesce_library_database(...)` then
            # `shutil.copy2(...)` — released the write lock between them, so a
            # managed write could land in the window and tear the copy. That
            # mattered little while the copy was an unproved spare; it matters
            # entirely now that the copy is what the export reads and what a
            # restore restores.
            from fichero_server.db.manager import db_manager

            duckdb_copy_path = duckdb_file_dir / "fichero.duckdb"
            db_manager.copy_database_file(
                library_path_p, duckdb_copy_path, source=db_path, wait=SNAPSHOT_WRITE_WAIT_S,
                database=database,
                count_rows=(
                    database.table_row_counts
                    if database is not None and rows_at_copy is not None else None
                ),
                rows_at_copy=rows_at_copy,
            )
            duckdb_size = duckdb_copy_path.stat().st_size

            # EXPORT FROM THE COPY, never from the live file (#5070).
            #
            # This used to open `db_path` read-only — and DuckDB refuses a
            # read-only connection to a file that is already open read-write
            # with a different configuration, which is the state a library is in
            # WHENEVER ANYONE IS USING THE APP. `_quiesce_library_database`
            # above checkpoints the managed connection but deliberately does not
            # release it (see `quiesce_database`: taking the lock to CHECKPOINT
            # quiesces managed WRITES, which is not the same as freeing the file
            # for a second connection). So every snapshot taken from inside a
            # request failed here.
            #
            # The copy above is a complete, quiesced, private file. Opening THAT
            # conflicts with nothing, and it is the better thing to read anyway:
            # the export now describes the artifact a restore would actually use
            # rather than a sidecar derived from a file that may have moved on.
            export_conn = connect_utc(str(duckdb_copy_path), read_only=True)
            # Get list of tables
            tables = export_conn.execute("SHOW TABLES").fetchall()

            # PROVE THE COPY BEFORE CALLING IT A SNAPSHOT (#5070, second defect).
            #
            # A copy taken while a connection outside the manager holds unflushed
            # writes contains NO TABLES — a valid-looking, entirely empty DuckDB
            # file. Measured: copy without CHECKPOINT gives `NO TABLES`, copy
            # after CHECKPOINT gives the full schema. `_quiesce_library_database`
            # only checkpoints MANAGER-owned connections (`quiesce_database`
            # iterates its own cache), so any other live connection's writes are
            # not flushed and the copy silently loses them.
            #
            # That is worse than failing: `duckdb_size` is non-zero, the record is
            # written, and the snapshot looks fine right up until somebody
            # restores it and gets an empty library. So a copy with no tables is
            # not a snapshot and must not be reported as one.
            if not tables:
                export_conn.close()
                raise RuntimeError(
                    f"the snapshot copy at {duckdb_copy_path} has NO TABLES, so it "
                    "would restore an empty library. The usual cause is unflushed "
                    "writes on a connection the manager does not own: CHECKPOINT "
                    "it before snapshotting."
                )

            for (table_name,) in tables:
                out_path = duckdb_export_dir / f"{table_name}.parquet"
                safe_out_path = str(out_path).replace("'", "''")
                export_conn.execute(
                    f"COPY {_quote_identifier(table_name)} TO '{safe_out_path}' (FORMAT parquet)"
                )
            export_conn.close()
            logger.info(
                "Copied DuckDB (%0.1f MB) to %s",
                duckdb_size / 1024 / 1024,
                duckdb_copy_path,
            )
        except Exception as e:
            _discard(snapshot_root)
            from fichero_server.db.manager import DatabaseBusy

            if isinstance(e, DatabaseBusy):
                raise SnapshotBusy(f"the library is being written to; no snapshot was taken: {e}") from e
            raise RuntimeError(f"DuckDB snapshot failed: {e}") from e
    else:
        logger.warning(f"No DuckDB found at {db_path}, skipping export")

    # 2. Copy LanceDB vectors. Current libraries use "vectors"; older comments
    # and snapshots used "lance", so preserve both when present.
    lance_size = 0
    copied_embeddings: dict[str, str] = {}
    for dirname, target_dir in (("vectors", vectors_copy_dir), ("lance", lance_copy_dir)):
        embedding_src = library_path_p / dirname
        if not embedding_src.exists():
            continue
        try:
            shutil.copytree(embedding_src, target_dir, dirs_exist_ok=True)
            copied_embeddings[dirname] = str(target_dir.relative_to(settings.snapshots_dir))
            lance_size += _dir_size(target_dir)
            logger.info("Copied %s embeddings to %s", dirname, target_dir)
        except Exception as e:
            _discard(snapshot_root)
            raise RuntimeError(f"LanceDB copy failed: {e}") from e
    if not copied_embeddings:
        logger.info("No LanceDB directory found, skipping vector export")

    primary_lance_path = copied_embeddings.get("vectors") or copied_embeddings.get("lance")
    if primary_lance_path is None:
        # Keep the model field stable even for libraries with no embeddings.
        vectors_copy_dir.mkdir(parents=True, exist_ok=True)
        primary_lance_path = str(vectors_copy_dir.relative_to(settings.snapshots_dir))

    files_size = 0
    files_path = None
    if include_files:
        originals_dir = library_path_p / "files"
        files_copy_dir.mkdir(parents=True, exist_ok=True)
        if originals_dir.exists():
            shutil.copytree(originals_dir, files_copy_dir, dirs_exist_ok=True)
        files_size = _dir_size(files_copy_dir)
        files_path = str(files_copy_dir.relative_to(settings.snapshots_dir))

    # 3. The project's trained models, card and weights (#5539): a model lives inside its
    # project, so a snapshot that left `models/` out would lose it. Always taken, not opt-in.
    models_path = None
    models_size = 0
    models_src = library_path_p / "models"
    if models_src.is_dir():
        try:
            shutil.copytree(models_src, models_copy_dir, copy_function=_copy_model_file)
        except Exception as e:
            _discard(snapshot_root)
            raise RuntimeError(f"models copy failed: {e}") from e
        models_size = _dir_size(models_copy_dir)
        models_path = str(models_copy_dir.relative_to(settings.snapshots_dir))

    # Count files
    file_count = sum(1 for _ in snapshot_root.rglob("*") if _.is_file())

    # Build snapshot record
    expires_at = None
    if auto_expire_days is not None:
        expires_at = utc_now() + timedelta(days=auto_expire_days)

    snapshot = LibrarySnapshot(
        id=snapshot_id,
        library_path=str(library_path),
        library_name=library_name,
        reason=reason,
        initiator=SnapshotInitiatorType(initiator),
        initiator_id=initiator_id,
        run_id=run_id,
        snapshot_path=str(snapshot_root),
        duckdb_path=str(duckdb_file_dir.relative_to(settings.snapshots_dir)),
        lance_path=primary_lance_path,
        files_path=files_path,
        includes_files=include_files,
        offsite_path=None,
        file_count=file_count,
        duckdb_size_bytes=duckdb_size,
        lance_size_bytes=lance_size,
        files_size_bytes=files_size,
        created_at=created_at,
        expires_at=expires_at,
    )

    manifest = {
        "id": snapshot_id,
        "created_at": created_at.isoformat(),
        "library_path": str(library_path_p),
        "library_name": library_name,
        "reason": reason,
        "initiator": initiator,
        "initiator_id": initiator_id,
        "run_id": run_id,
        "paths": {
            "duckdb": snapshot.duckdb_path,
            "duckdb_export": str(duckdb_export_dir.relative_to(settings.snapshots_dir)),
            "embeddings": copied_embeddings,
            "files": files_path,
            "models": models_path,
            "offsite": None,
        },
        "sizes": {
            "duckdb_size_bytes": duckdb_size,
            "lance_size_bytes": lance_size,
            "files_size_bytes": files_size,
            "models_size_bytes": models_size,
            "total_size_bytes": duckdb_size + lance_size + files_size + models_size,
        },
        "includes_files": include_files,
        "file_count": file_count,
    }
    _write_manifest(snapshot_root, manifest)
    snapshot.file_count = sum(1 for _ in snapshot_root.rglob("*") if _.is_file())

    resolved_offsite_dir = _resolve_offsite_dir(library_path_p, offsite_dir)
    if resolved_offsite_dir is not None:
        try:
            snapshot.offsite_path = _copy_snapshot_offsite(
                snapshot_root,
                library_name,
                snapshot_id,
                resolved_offsite_dir,
            )
            manifest["paths"]["offsite"] = snapshot.offsite_path
            _write_manifest(snapshot_root, manifest)
        except Exception as exc:
            logger.warning(
                "Offsite snapshot mirror failed for %s to %s: %s",
                library_path_p,
                resolved_offsite_dir,
                exc,
            )

    # Save snapshot metadata
    _save_snapshot_record(snapshot)

    # Enforce retention policy
    _enforce_retention(library_name, max_snapshots=max_snapshots)

    logger.info(
        f"Created snapshot {snapshot_id} for {library_name}: {file_count} files"
    )
    return snapshot


def list_snapshots(
    library_name: str | None = None,
    include_expired: bool = False,
) -> list["LibrarySnapshot"]:
    """List snapshots, optionally filtered by library.

    Args:
        library_name: If set, only return snapshots for this library
        include_expired: If False (default), filter out expired snapshots

    Returns:
        List of LibrarySnapshot records, newest first
    """
    snapshots = _load_all_snapshot_records()

    if library_name:
        snapshots = [s for s in snapshots if s.library_name == library_name]

    if not include_expired:
        now = utc_now()
        snapshots = [s for s in snapshots if s.expires_at is None or s.expires_at > now]

    snapshots.sort(key=lambda s: s.created_at, reverse=True)
    return snapshots


def restore_snapshot(snapshot_id: str) -> dict:
    """Restore a library from a snapshot.

    Restores the captured DuckDB file and LanceDB vectors into the original
    library package. A snapshot of the current state ("before restoring") is
    taken first, so going back is one more restore of that snapshot. The
    current files are held under temporary names only while the swap runs, to
    undo a failed swap, and are deleted when it succeeds.

    Args:
        snapshot_id: ID of the snapshot to restore

    Returns:
        Dict with paths to restored db and lance directories and the id of
        the "before restoring" snapshot

    Raises:
        FileNotFoundError: If snapshot_id not found
    """
    snapshots = _load_all_snapshot_records()
    snapshot = next((s for s in snapshots if s.id == snapshot_id), None)

    if not snapshot:
        raise FileNotFoundError(f"Snapshot not found: {snapshot_id}")

    lib_path = Path(snapshot.library_path)
    if not lib_path.exists():
        raise FileNotFoundError(f"Library not found: {lib_path}")

    # The snapshot of now is taken before anything is changed; a failure here stops the restore.
    # max_snapshots=0 keeps retention from deleting the snapshot being restored.
    before = snapshot_library(
        str(lib_path),
        reason="before restoring",
        initiator="system",
        include_files=snapshot.includes_files,
        max_snapshots=0,
    )

    # Drain/checkpoint and drop cached connections before swapping files.
    # Existing open OS handles may still read the old inode, but new
    # DatabaseManager calls will reopen the restored files.
    try:
        _quiesce_library_database(lib_path, close=True)
    except Exception as exc:
        raise RuntimeError(f"Could not quiesce database before restore: {exc}") from exc

    try:
        db_src_dir = resolve_snapshot_record_path(
            settings.snapshots_dir, snapshot.duckdb_path
        )
        lance_src = resolve_snapshot_record_path(
            settings.snapshots_dir, snapshot.lance_path
        )
    except ValueError as exc:
        raise FileNotFoundError(str(exc)) from exc
    db_src = db_src_dir / "fichero.duckdb" if db_src_dir.is_dir() else db_src_dir
    ts = utc_now().strftime("%Y%m%d_%H%M%S")

    current_db_path = lib_path / "fichero.duckdb"
    restored_db_path = current_db_path if db_src.exists() else None
    db_backup_path = None
    db_backup_candidate = None
    tmp_db_path = None
    if db_src.exists():
        tmp_db_path = lib_path / f".fichero.duckdb.restore-{ts}.tmp"
        db_backup_candidate = lib_path / f"fichero.duckdb.swap-aside-{ts}"
        shutil.copy2(db_src, tmp_db_path)

    restored_lance_path = None
    lance_backup_path = None
    lance_backup_candidate = None
    tmp_lance_path = None
    current_lance_path = lib_path / "vectors"
    if lance_src.exists():
        tmp_lance_path = lib_path / f".vectors.restore-{ts}.tmp"
        lance_backup_candidate = lib_path / f"vectors.swap-aside-{ts}"
        if tmp_lance_path.exists():
            shutil.rmtree(tmp_lance_path)
        shutil.copytree(lance_src, tmp_lance_path)

    restored_files_path = None
    files_backup_path = None
    files_backup_candidate = None
    tmp_files_path = None
    current_files_path = lib_path / "files"
    if snapshot.includes_files:
        if not snapshot.files_path:
            raise FileNotFoundError(
                f"Snapshot {snapshot_id} does not include a files/ copy"
            )
        try:
            files_src = resolve_snapshot_record_path(
                settings.snapshots_dir, snapshot.files_path
            )
        except ValueError as exc:
            raise FileNotFoundError(str(exc)) from exc
        if not files_src.exists():
            raise FileNotFoundError(
                f"Snapshot {snapshot_id} is missing files/ data at {files_src}"
            )
        tmp_files_path = lib_path / f".files.restore-{ts}.tmp"
        files_backup_candidate = lib_path / f"files.swap-aside-{ts}"
        if tmp_files_path.exists():
            shutil.rmtree(tmp_files_path)
        shutil.copytree(files_src, tmp_files_path)

    try:
        if tmp_db_path is not None:
            assert db_backup_candidate is not None
            assert restored_db_path is not None
            if current_db_path.exists():
                os.replace(current_db_path, db_backup_candidate)
                db_backup_path = db_backup_candidate
            os.replace(tmp_db_path, current_db_path)
            logger.info(
                "Restored DuckDB snapshot %s to %s", snapshot_id, current_db_path
            )

        if tmp_lance_path is not None:
            assert lance_backup_candidate is not None
            if current_lance_path.exists():
                os.replace(current_lance_path, lance_backup_candidate)
                lance_backup_path = lance_backup_candidate
            os.replace(tmp_lance_path, current_lance_path)
            restored_lance_path = current_lance_path
            logger.info(
                "Restored LanceDB snapshot %s to %s", snapshot_id, current_lance_path
            )

        if tmp_files_path is not None:
            assert files_backup_candidate is not None
            if current_files_path.exists():
                os.replace(current_files_path, files_backup_candidate)
                files_backup_path = files_backup_candidate
            os.replace(tmp_files_path, current_files_path)
            restored_files_path = current_files_path
            logger.info(
                "Restored files snapshot %s to %s", snapshot_id, current_files_path
            )
    except Exception:
        if tmp_db_path is not None and tmp_db_path.exists():
            tmp_db_path.unlink()
        if tmp_lance_path is not None and tmp_lance_path.exists():
            shutil.rmtree(tmp_lance_path)
        if tmp_files_path is not None and tmp_files_path.exists():
            shutil.rmtree(tmp_files_path)
        if db_backup_path is not None and db_backup_path.exists() and current_db_path.exists():
            current_db_path.unlink()
        if db_backup_path is not None and db_backup_path.exists():
            os.replace(db_backup_path, current_db_path)
        if (
            lance_backup_path is not None
            and lance_backup_path.exists()
            and current_lance_path.exists()
        ):
            shutil.rmtree(current_lance_path)
        if lance_backup_path is not None and lance_backup_path.exists():
            os.replace(lance_backup_path, current_lance_path)
        if (
            files_backup_path is not None
            and files_backup_path.exists()
            and current_files_path.exists()
        ):
            shutil.rmtree(current_files_path)
        if files_backup_path is not None and files_backup_path.exists():
            os.replace(files_backup_path, current_files_path)
        raise

    for aside in (db_backup_path, lance_backup_path, files_backup_path):
        if aside is None:
            continue
        if aside.is_dir():
            shutil.rmtree(aside)
        else:
            aside.unlink()

    models_restored = _restore_models(Path(snapshot.snapshot_path) / "models_copy", lib_path)

    return {
        "snapshot_id": snapshot_id,
        "library_path": snapshot.library_path,
        "duckdb_restored_path": str(restored_db_path) if restored_db_path else None,
        "lance_restored_path": str(restored_lance_path)
        if restored_lance_path
        else None,
        "before_restore_snapshot_id": before.id,
        "files_restored_path": str(restored_files_path) if restored_files_path else None,
        "models_restored": models_restored,
        "note": "Restored snapshot into the library package. The state before it was kept as a snapshot (before restoring).",
    }


def delete_snapshot(snapshot_id: str) -> bool:
    """Delete a snapshot and its data files.

    Args:
        snapshot_id: ID of the snapshot to delete

    Returns:
        True if deleted, False if not found
    """
    snapshots = _load_all_snapshot_records()
    snapshot = next((s for s in snapshots if s.id == snapshot_id), None)

    if not snapshot:
        return False

    # Remove data files — duckdb_path is "library_name/snapshot_id/duckdb_export"
    snapshot_data_dir = settings.snapshots_dir / snapshot.duckdb_path
    # The snapshot root is the parent of the duckdb_export dir
    snapshot_root = snapshot_data_dir.parent
    if snapshot_root.exists():
        shutil.rmtree(snapshot_root)
        logger.info(f"Deleted snapshot files: {snapshot_root}")

    # Remove record
    _delete_snapshot_record(snapshot_id)
    return True


def _snapshot_records_path() -> Path:
    """Path to the snapshot metadata JSON file."""
    return settings.snapshots_dir / ".snapshot_records.json"


def _load_all_snapshot_records() -> list["LibrarySnapshot"]:
    """Load all snapshot records from the JSON registry."""
    from fichero_server.models import LibrarySnapshot, SnapshotInitiatorType

    records_path = _snapshot_records_path()
    if not records_path.exists():
        return []

    try:
        data = json.loads(records_path.read_text())
    except (json.JSONDecodeError, OSError) as exc:
        # An unreadable/corrupt registry is NOT the same as "no snapshots" —
        # silently returning [] masks data loss (the #2430 class of bug, #2507).
        # Log it loudly; callers still get a resilient empty list.
        logger.warning(
            "Could not read snapshot registry at %s: %s", records_path, exc
        )
        return []

    snapshots = []
    for raw in data:
        raw["initiator"] = SnapshotInitiatorType(raw.get("initiator", "user"))
        try:
            snapshots.append(LibrarySnapshot(**raw))
        except Exception as exc:
            # Skip a corrupted record, but say which one — dropping it silently
            # hides the data problem from the user (#2507).
            logger.warning(
                "Skipping corrupted snapshot record %s: %s",
                raw.get("id", "<unknown>"),
                exc,
            )
            continue
    return snapshots


def _save_snapshot_record(snapshot: "LibrarySnapshot") -> None:
    """Save a snapshot record to the JSON registry."""
    records_path = _snapshot_records_path()
    records_path.parent.mkdir(parents=True, exist_ok=True)

    snapshots = _load_all_snapshot_records()
    # Replace existing record with same id, or append
    snapshots = [s for s in snapshots if s.id != snapshot.id]
    snapshots.append(snapshot)

    records_path.write_text(
        json.dumps([s.model_dump(mode="json") for s in snapshots], indent=2)
    )


def _delete_snapshot_record(snapshot_id: str) -> None:
    """Delete a snapshot record from the JSON registry."""
    snapshots = _load_all_snapshot_records()
    snapshots = [s for s in snapshots if s.id != snapshot_id]
    records_path = _snapshot_records_path()

    if snapshots:
        records_path.write_text(
            json.dumps([s.model_dump(mode="json") for s in snapshots], indent=2)
        )
    elif records_path.exists():
        records_path.unlink()


def _enforce_retention(
    library_name: str,
    *,
    max_snapshots: int = DEFAULT_RETAINED_SNAPSHOTS,
) -> int:
    """Delete expired snapshots for a library, respecting pinned status.

    Args:
        library_name: Library to enforce retention for

    Returns:
        Number of snapshots deleted
    """
    snapshots = _load_all_snapshot_records()
    snapshots = [s for s in snapshots if s.library_name == library_name]
    now = utc_now()

    deleted = 0
    for s in snapshots:
        if s.is_pinned:
            continue
        if s.expires_at is not None and s.expires_at <= now:
            try:
                delete_snapshot(s.id)
                deleted += 1
            except Exception as e:
                logger.warning(f"Failed to delete expired snapshot {s.id}: {e}")

    snapshots = [
        s
        for s in _load_all_snapshot_records()
        if s.library_name == library_name and not s.is_pinned
    ]
    snapshots.sort(key=lambda s: s.created_at, reverse=True)
    if max_snapshots > 0:
        for s in snapshots[max_snapshots:]:
            try:
                delete_snapshot(s.id)
                deleted += 1
            except Exception as e:
                logger.warning(f"Failed to delete retained snapshot {s.id}: {e}")

    return deleted


#: How long a snapshot waits for another connection's write transaction to finish before refusing
#: (#5185). Long enough for an ordinary write; short enough that a request is answered.
SNAPSHOT_WRITE_WAIT_S = 10.0

#: One snapshot per project per day.
DAILY_SNAPSHOT_INTERVAL_SECONDS = 86400.0
#: A snapshot checkpoints the database after `created_at`; a write within this many seconds of it is not a change.
SNAPSHOT_OWN_CHECKPOINT_GRACE_S = 60.0


class SnapshotBusy(RuntimeError):
    """The library was mid-write for longer than a snapshot waits (#5185): no snapshot was taken,
    nothing partial was left behind, and the write goes on. Try again when it has finished."""


def _discard(snapshot_root: Path) -> None:
    """A snapshot that failed part-way leaves NOTHING: a half-copied directory with no record is
    not a snapshot, and one found later could be mistaken for one."""
    shutil.rmtree(snapshot_root, ignore_errors=True)


class SnapshotRefused(RuntimeError):
    """No snapshot could be taken, so the destructive operation must not run.

    **This used to be a warning and a `None` nobody checked (#5070), and that is
    why it went unnoticed for so long.** Every caller treated the snapshot as a
    bonus: call it, ignore the result, proceed. Under that contract a silent
    failure is not merely unlikely, it is STRUCTURALLY UNREPORTABLE — a safety
    net nobody depends on cannot be observed to be missing. It took the first
    caller whose own rules said "no snapshot, no conversion" (source-model slice
    8b) to notice that snapshots had not been happening at all while a library
    was open, which is whenever anyone is using the app.

    So the posture is inverted: refusing loudly beats proceeding quietly. A
    recursive hard delete with no way back is not a degraded success.
    """


def auto_snapshot_before_risky_operation(
    library_path: str | Path,
    *,
    reason: str,
    initiator: str = "system",
    include_files: bool = False,
    required: bool = True,
) -> "LibrarySnapshot":
    """Take the snapshot a destructive operation depends on, or REFUSE.

    Raises :class:`SnapshotRefused` when no usable snapshot could be made.
    Callers must not proceed with the destructive work — that is the whole point
    of calling this.

    `required=False` is for callers that genuinely want best-effort (a scheduled
    background snapshot, where the next attempt is minutes away and nothing is
    about to be destroyed). It returns `None` and logs, the old behaviour, and it
    must never be used before something irreversible.
    """
    try:
        return snapshot_library(
            str(library_path),
            reason=reason,
            initiator=initiator,
            auto_expire_days=14,
            include_files=include_files,
        )
    except Exception as exc:
        if not required:
            logger.warning(
                "Auto-snapshot skipped (not required) for %s: %s", library_path, exc
            )
            return None  # type: ignore[return-value]
        logger.error(
            "REFUSING a destructive operation on %s: no snapshot could be taken (%s)",
            library_path,
            exc,
        )
        raise SnapshotRefused(
            f"no snapshot could be taken of {library_path}, so this operation is "
            f"refused rather than done without a way back: {exc}"
        ) from exc


def has_scheduled_snapshots_enabled() -> bool:
    """True when at least one library is known; every known library is snapshotted daily."""
    try:
        return any(_list_known_libraries())
    except Exception:
        logger.exception("Could not inspect scheduled snapshot configuration")
        return False


def run_due_scheduled_snapshots(
    *,
    now: datetime | None = None,
) -> list["LibrarySnapshot"]:
    """Create any periodic snapshots that are currently due."""
    current_time = now or utc_now()
    created: list["LibrarySnapshot"] = []

    for library in _list_known_libraries():
        library_path = Path(nfc_path(library.path)).expanduser()
        if library_path.suffix != ".fichero":
            logger.warning("Skipping scheduled snapshot for non-library path: %s", library_path)
            continue
        if not library_path.exists():
            logger.warning("Skipping scheduled snapshot for missing library: %s", library_path)
            continue

        latest_snapshot = next(
            iter(
                list_snapshots(
                    library_name=nfc_path(library_path.stem),
                    include_expired=True,
                )
            ),
            None,
        )
        if latest_snapshot is not None:
            next_due_at = latest_snapshot.created_at + timedelta(
                seconds=_effective_interval(library)
            )
            if next_due_at > current_time:
                continue
            if not _changed_since(library_path, latest_snapshot.created_at):
                continue

        try:
            created.append(
                snapshot_library(
                    str(library_path),
                    reason="scheduled periodic snapshot",
                    initiator="system",
                    max_snapshots=max(library.snapshot_retention_count, 0),
                    offsite_dir=library.snapshot_offsite_path,
                )
            )
        except Exception:
            logger.exception("Scheduled snapshot failed for %s", library_path)

    return created


async def periodic_snapshot_loop(
    *,
    poll_interval_seconds: float | None = None,
) -> None:
    """Background loop that runs due scheduled snapshots until cancelled."""
    interval = poll_interval_seconds
    if interval is None:
        interval = getattr(settings, "scheduled_snapshot_poll_interval_seconds", 60.0)
    interval = max(float(interval), 0.01)

    while True:
        await asyncio.to_thread(run_due_scheduled_snapshots)
        try:
            await asyncio.sleep(interval)
        except asyncio.CancelledError:
            logger.info("Periodic snapshot loop cancelled")
            raise


def start_periodic_snapshot_task() -> asyncio.Task[None] | None:
    """Create the background periodic snapshot task when any library is known."""
    if not has_scheduled_snapshots_enabled():
        return None
    return asyncio.create_task(periodic_snapshot_loop())


async def stop_periodic_snapshot_task(task: asyncio.Task[None] | None) -> None:
    """Cancel and await the periodic snapshot task."""
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
