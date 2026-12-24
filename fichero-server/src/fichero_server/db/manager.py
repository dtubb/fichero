"""
DatabaseManager — connection pool for multi-library Fichero packages.

Each .fichero package directory gets its own Database instance.
"""

from __future__ import annotations

import functools
import logging

import duckdb
import os
import threading
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from fichero_server.api.change_stream import emit_change
from fichero_server.db.library_paths import nfc_path, canonical_library_key

if TYPE_CHECKING:
    from fichero_server.db import Database

logger = logging.getLogger(__name__)


_VOLUMES_ROOT = Path("/Volumes")
VOLUME_NOT_CONNECTED = "volume_not_connected"
LIBRARY_MOVED_OR_DELETED = "library_moved_or_deleted"


def unmounted_volume_name(package_path: str | Path) -> str | None:
    """The name of the drive a path under ``/Volumes`` lives on when that drive is not mounted, else None."""
    parts = Path(package_path).expanduser().parts
    root = _VOLUMES_ROOT.parts
    if len(parts) <= len(root) or parts[: len(root)] != root:
        return None
    volume = _VOLUMES_ROOT / parts[len(root)]
    return None if volume.is_dir() else volume.name


class LibraryNotFoundError(FileNotFoundError):
    """A request named a ``.fichero`` package that does not exist (#5136).

    Opening a library never creates one: only ``POST /api/library`` (and the
    engine's own global library) pass ``create=True``. The API maps this to
    a 404 whose detail names the missing path. ``code`` tells the two cases
    apart (#6384, ``image.ops.missing-library-says-so``): the drive is not
    connected (``volume_name`` names it), or the drive is there and the
    library was moved or deleted.
    """

    def __init__(self, package_path: str | Path):
        self.package_path = str(package_path)
        self.volume_name = unmounted_volume_name(package_path)
        if self.volume_name is not None:
            self.code = VOLUME_NOT_CONNECTED
            super().__init__(
                f"The drive \u201c{self.volume_name}\u201d is not connected. "
                "Connect it and Fichero will open this library."
            )
        else:
            self.code = LIBRARY_MOVED_OR_DELETED
            super().__init__(
                f"Library does not exist: {self.package_path}. "
                "Create it with POST /api/library (New Library) first."
            )

    @property
    def body(self) -> dict[str, str | None]:
        return {"detail": str(self), "code": self.code, "volume_name": self.volume_name}


class RealLibraryRefused(PermissionError):
    """A dev engine was asked to open a project in the owner's real library folders
    (`runtime.dev-engine-refuses-real-data`, #6588). Nothing is opened; the API maps it to a 403 in words."""


class DatabaseBusy(RuntimeError):
    """A consistent copy of a library's database could not be taken in time: another connection
    held a write transaction open past the wait (#5185). Named, so a caller refuses with the reason
    instead of a 500 -- and nothing was copied."""


class OpenGate:
    """At most `cap` library opens at once, admitted in the order they asked (`sharing.launch.opens-few-at-a-time`, #6430).

    A launch that restores several large libraries used to open them all together and starve a small machine. A waiter that
    arrives first is let in first, so the library the app asks for first (the last one used) opens first. An open that
    needs another library (a move resuming) is already inside the gate and passes, so one cap never deadlocks itself."""

    def __init__(self, cap: int):
        self._cap = max(1, cap)
        self._running = 0
        self._queue: list[object] = []
        self._cond = threading.Condition()
        self._inside = threading.local()
        #: The most opens ever running together; read by the test that pins the cap.
        self.peak = 0

    def __enter__(self) -> "OpenGate":
        if getattr(self._inside, "held", False):
            self._inside.nested = getattr(self._inside, "nested", 0) + 1
            return self
        ticket = object()
        with self._cond:
            self._queue.append(ticket)
            while self._running >= self._cap or self._queue[0] is not ticket:
                self._cond.wait()
            self._queue.pop(0)
            self._running += 1
            self.peak = max(self.peak, self._running)
            self._cond.notify_all()
        self._inside.held = True
        return self

    def __exit__(self, *exc: object) -> None:
        if getattr(self._inside, "nested", 0):
            self._inside.nested -= 1
            return
        self._inside.held = False
        with self._cond:
            self._running -= 1
            self._cond.notify_all()


def _through_open_gate(get_database):
    """An open library is returned at once; one that must be opened waits its turn at the gate (#6430)."""

    @functools.wraps(get_database)
    def gated(self, package_path, *, create=False):
        if self.is_open(package_path):
            return get_database(self, package_path, create=create)
        with self._open_gate:
            return get_database(self, package_path, create=create)

    return gated


def _open_cap() -> int:
    try:
        return int(os.environ.get("FICHERO_LIBRARY_OPEN_CAP", "2"))
    except ValueError:
        return 2


def resume_pending_derivatives(db: "Database", package_path: str) -> None:
    """The open's re-queue of stranded pages' derivatives (not new material: `arrived=False`). It queues nothing twice
    (`activity.engine.open-queues-nothing-twice`): a row of the kind already waiting or paused is reused, and a page whose
    row of that kind the person deleted is not queued again."""
    try:
        from fichero_server.execution import jobs
        from fichero_server.importers.derivatives import queue_derivatives
        # Of each pending page only what the re-queue asks about, never its text whole (`Database.pending_document_stubs`).
        stranded = db.pending_document_stubs()
        if stranded:
            logger.info("Resuming derivatives for %d pending document(s)", len(stranded))
            with jobs.not_what_was_deleted():
                queue_derivatives(stranded, library_path=package_path, db=db, arrived=False)
    except Exception:
        logger.exception("Pending-derivative resume failed")


class DatabaseManager:
    """Manages Database instances for package documents — ONE per package,
    shared across all threads (#2508).

    Each .fichero package contains its own database files:
    - MyLibrary.fichero/fichero.duckdb
    - MyLibrary.fichero/lance/

    A DuckDB ``Connection`` is not safe for *concurrent* use, but it IS safe
    when serialized by a lock. The manager keeps exactly one ``Database`` (one
    connection, one ``RLock``) per package; ``Database`` already wraps every
    typed read/write in ``with self._lock``, so a single shared instance makes
    that serialization globally effective and read-after-write deterministic
    across threads. Previously the pool was keyed by ``(package, thread_ident)``
    — each thread got its own connection+lock, so the locking never serialized
    across threads and cross-thread correctness rode on DuckDB MVCC alone (the
    root of #2430 per-page loss and #2462 phantom 404s).
    """

    def __init__(self):
        # Key: package_str -> Database. ONE shared connection per package across
        # all threads (#2508); Database._lock then serializes every access
        # globally. NEVER re-introduce a thread_ident in this key — that is the
        # exact hazard #2508 removed (see test_single_connection_guardrail).
        self._databases: dict[str, Database] = {}
        #: One lock PER LIBRARY for its open (#5228). The manager-wide `_lock` was held for a whole
        #: open (~1-6 s), so while one library opened, a request for any OTHER library -- and every
        #: other launch-time open -- waited behind it. Two requests for the same library still get one
        #: open; `_lock` now guards only the dictionaries.
        self._open_locks: dict[str, threading.Lock] = {}
        #: Each open package's database file as it was opened (device, inode): a package deleted and made again on disk
        #: is a different file, and only then is its open connection stale (#1668, #6588).
        self._file_ids: dict[str, tuple[int, int]] = {}
        self._lock = threading.Lock()
        self._open_gate = OpenGate(_open_cap())
        logger.info("DatabaseManager initialized")

    def open_database(self, cache_key: str) -> "Database | None":
        """The package's open Database for a key from `_cache_key`, or None -- a dict read, no lock
        and no path resolution, for a caller that looks its library up on every short statement
        (the workflow NodeCache, #5189). A None means "not open now": call `get_database`."""
        return self._databases.get(cache_key)

    def is_open(self, package_path: str | Path) -> bool:
        """Whether this package already has its shared connection -- without opening it (#5257)."""
        return self._cache_key(Path(nfc_path(package_path))) in self._databases

    @_through_open_gate
    def get_database(
        self, package_path: str | Path, *, create: bool = False
    ) -> "Database":
        """Get or open the one shared Database instance for a package.

        The same instance (one DuckDB connection + one RLock) is returned on
        every thread (#2508); all access serializes on that lock.

        Args:
            package_path: Path to the .fichero package directory
                         (e.g., /Users/name/Documents/MyLibrary.fichero)
            create: Create the package (and missing parent folders) when it
                does not exist. Only library creation passes this (#5136):
                every request carries a library header, and opening one used
                to create any path it named -- a health probe with a
                mistyped path made an empty library on disk.

        Raises:
            LibraryNotFoundError: the package directory does not exist and
                ``create`` is False. Nothing is written to disk.

        Returns:
            The single shared Database instance for this package.
        """
        from fichero_server.db import Database
        from fichero_server.db.migrations.schema import (
            migrate_catalogue_chunk_artifact_type,
            migrate_checkpoint_tables,
            migrate_provider_refs_table,
            migrate_saved_search_table,
            migrate_workflow_table,
        )
        from fichero_server.db.paths import is_global_library_package
        from fichero_server.workflows.default_workflows import (
            heal_default_workflow_tree,
            prune_default_workflows,
            seed_default_workflows,
        )

        package_path = Path(nfc_path(package_path))
        package_str = str(package_path)
        cache_key = self._cache_key(package_path)

        with self._lock:
            open_lock = self._open_locks.setdefault(cache_key, threading.Lock())
        with open_lock:
            if cache_key not in self._databases:
                from fichero_server.security.real_data_guard import library_refusal

                refused = library_refusal(package_path)
                if refused:
                    logger.warning(refused)
                    raise RealLibraryRefused(refused)
                if (
                    not create
                    and not package_path.expanduser().is_dir()
                    and not self._is_engine_global_library(cache_key)
                ):
                    raise LibraryNotFoundError(package_str)
                db_path = package_path / "fichero.duckdb"
                logger.info(
                    f"Creating shared database connection for package: {package_str}"
                )
                from fichero_server.db.volume_kind import volume_kind

                kind, volume_warning = volume_kind(package_path)
                logger.info("Library volume kind for %s: %s", package_str, kind)
                if volume_warning:
                    logger.warning("%s (%s)", volume_warning, package_str)
                import time as _time

                open_started = _time.monotonic()

                db = Database(path=db_path)
                try:
                    # #4983 phase 1: same shared `db.migration_failures` list
                    # `Database.__init__` populated, and the same
                    # `migrate_workflow_table` re-raises on failure (the one
                    # migration that still fails loudly) — an atomic
                    # rollback + ERROR log + recorded failure happen inside
                    # each function now (`_run_atomic_migration`), so this
                    # `except` below only ever fires for that one function,
                    # exactly as before this phase.
                    migrate_workflow_table(db.conn, db.migration_failures)
                    migrate_saved_search_table(db.conn, db.migration_failures)
                    migrate_provider_refs_table(db.conn, db.migration_failures)
                    # #5645: the activity store keeps its rows as models now; the old `activities` table is no
                    # longer made at every open (a library that has one keeps it, and folds it once).
                    # #4426: collapse unbounded catalogue.chunk.N types.
                    migrate_catalogue_chunk_artifact_type(db.conn, db.migration_failures)
                    migrate_checkpoint_tables(db.conn, db.migration_failures)
                    # #5599 (ruled 2026-10-08): a narrative an earlier Catalogue run wrote over a
                    # folder's text becomes its description reading; reported in the log.
                    try:
                        from fichero_server.db.migrations.runner import (
                            move_catalogue_narratives_on_open,
                        )

                        move_catalogue_narratives_on_open(db)
                    except Exception:
                        logger.exception("Catalogue narrative migration could not run")

                    # A classifier's JSON that replaced a PDF page's text (the metadata-tools-never-write-page-text fix)
                    # is replaced by the page's transcription: counted first, audited, a person's text never touched.
                    try:
                        from fichero_server.maintenance.page_text_repair import repair_on_open

                        repair_on_open(db)
                    except Exception:
                        logger.exception("Page text repair could not run")

                    # A path into an earlier location of this package (a copied or moved project) becomes relative (#7093).
                    try:
                        from fichero_server.maintenance.package_paths import relativize_on_open

                        relativize_on_open(db)
                    except Exception:
                        logger.exception("Package paths could not be made relative")

                    # Words packed before their `PackedWord` index existed are found by id again (#5395), once.
                    try:
                        from fichero_server.models.packed_words import backfill_packed_word_index

                        if added := backfill_packed_word_index(db):
                            logger.info("Packed word index: %d row(s) added for words packed before it existed", added)
                    except Exception:
                        logger.exception("Packed word index could not be backfilled")

                    # Agent notes stored with the old anchor shape are anchored on the source (#8185), once.
                    try:
                        from fichero_server.maintenance.agent_note_anchors import migrate_agent_note_anchors

                        if moved := migrate_agent_note_anchors(db):
                            logger.info("Agent notes: %d anchor(s) moved onto the source", moved)
                    except Exception:
                        logger.exception("Agent note anchors could not be migrated")

                    # The text a reading's document field lost to the artifact's provenance: a background job, never in the open
                    # (queue_if_needed reads one setting and never raises).
                    from fichero_server.maintenance import image_marker_repair

                    image_marker_repair.queue_if_needed(db)

                    # Seed default workflow presets (Transcribe, Catalogue) into
                    # the GLOBAL library only (#4102) — they're app-level presets,
                    # and a per-library copy made the same "Default Workflows"
                    # folder appear under every library in the sidebar. A library
                    # keeps its own custom workflows; it just doesn't get the
                    # shipped ones. Seeding is idempotent by workflow name, so a
                    # user who deleted a preset doesn't get it back. Non-global
                    # libraries seeded before this rule are healed by the prune.
                    # Tests set FICHERO_SKIP_DEFAULT_WORKFLOWS=1 so fixtures that
                    # assert on "empty library" keep working without per-test cleanup.
                    import os

                    if os.environ.get("FICHERO_SKIP_DEFAULT_WORKFLOWS") != "1":
                        if is_global_library_package(package_path):
                            seeded = seed_default_workflows(db)
                            if seeded:
                                logger.info(f"Seeded {seeded} default workflow preset(s)")
                            # Libraries seeded before the locked container hold
                            # the preset folders at the tree ROOT — seeding is
                            # name-idempotent so it never fixes them. Re-home
                            # the mirrors + sweep emptied legacy folders (#4102).
                            heal_default_workflow_tree(db)
                        else:
                            prune_default_workflows(db)

                    # NO Inbox seeding here, and none anywhere else (ruling
                    # 2026-08-31): a library opens EMPTY and stays that way
                    # until the user puts something in it. `ensure_inbox_folder`
                    # ran here and re-seeded a deleted Inbox on every open; it
                    # and its module are deleted. The library ROOT is the drop
                    # zone — loose files land there and both root-listing
                    # surfaces show them — so the folder bought nothing.
                    # Existing libraries keep the Inbox they were seeded with,
                    # as ordinary user content.
                    #
                    # Sources (#5413, ruled 2026-10-04) is NOT that Inbox: it is where an
                    # import that names no folder lands, so every project has one. Made here
                    # once per project (a new one, or an existing one on its next open),
                    # never re-made after a delete, and nothing already in the project moves.
                    # Tests set FICHERO_SKIP_SOURCES_FOLDER=1 (conftest) for the same reason
                    # as the workflow skip above; the tests of this rule switch it back on.
                    # The global library too (maintainer, 2026-10-10): a first launch shows its Sources.
                    if os.environ.get("FICHERO_SKIP_SOURCES_FOLDER") != "1":
                        from fichero_server.importers.sources_folder import (
                            ensure_sources_folder_on_open,
                        )

                        try:
                            ensure_sources_folder_on_open(db)
                        except Exception:
                            logger.exception("Could not give the project its Sources folder")
                    # A transfer between projects left half-way by a crash (#5657, the journal):
                    # `writing` is rolled back, a finished copy left `verified` is closed.
                    from fichero_server.transfer.copy import recover_interrupted_transfers

                    try:
                        recover_interrupted_transfers(db)
                    except Exception:
                        logger.exception("Could not recover an interrupted transfer")
                except Exception as exc:
                    db.close()
                    logger.exception("Failed to initialize library database: %s", package_str)
                    raise RuntimeError(
                        f"Failed to initialize library database: {package_str}"
                    ) from exc

                with self._lock:
                    self._databases[cache_key] = db
                    try:
                        stat = os.stat(db_path)
                        self._file_ids[cache_key] = (stat.st_dev, stat.st_ino)
                    except OSError:
                        self._file_ids.pop(cache_key, None)
                # A move a crash left between its checked copy and its source step (#5657): finished
                # now if the other project is open too (it needs both, so after this one is registered).
                from fichero_server.transfer.move import resume_pending_moves

                try:
                    resume_pending_moves(db)
                except Exception:
                    logger.exception("Could not finish an interrupted move")
                opened_in = _time.monotonic() - open_started
                # The whole open, named when slow (#5228): the steps inside are timed one by one
                # in Database; this catches the manager's own migrations and seeding too.
                if opened_in > 2.0:
                    logger.warning(
                        "slow library open: %.2fs for %s -- see the 'slow library open step' lines (#5228)",
                        opened_in, package_str,
                    )
                logger.info(f"Database connection created: {db_path}")

                # Resume interrupted post-ingest work (user, live 2026-08-19):
                # the derivative/embed queue is in-memory, so quitting mid-
                # import stranded every still-queued document in `pending` —
                # never embedded, invisible to semantic search. Re-queue them
                # on open; the stages are idempotent (thumbnail is ensure-
                # style, embed skips already-embedded rows).
                # Runs the engine did not finish are marked interrupted, said with when (#5555): here,
                # on every open, not left to the activity tracker's sweep, which is skipped when the
                # tracker is first made off an event loop (and a ghost run then said "running" for good).
                try:
                    from fichero_server.workflows.run_account import mark_interrupted_runs

                    interrupted = mark_interrupted_runs(db)
                    if interrupted:
                        logger.warning("Marked %d run(s) interrupted: %s", len(interrupted), interrupted)
                        from fichero_server.execution.runner import on_background_loop
                        from fichero_server.workflows.activity import _settle_recovered_run_documents

                        on_background_loop(_settle_recovered_run_documents(interrupted, str(db.path)))
                except Exception:
                    logger.exception("Could not mark the project's unfinished runs interrupted")

                # Jobs left running at quit or crash go back to waiting and carry on (#5357).
                try:
                    from fichero_server.execution import jobs

                    jobs.resume(db)
                    # A synced folder may have changed while the engine was off (#4952).
                    from fichero_server import sync_folder

                    sync_folder.rescan(db, hold=True)  # held for the launch alert: nothing starts by itself (#6584)
                except Exception:
                    logger.exception("Could not resume the library's jobs")

                # After `jobs.resume`, so a page whose job the quit left running is a held row to reuse, not a twin
                # (`importer.resume.no-twin-rows-at-open`); the rows it adds are held for Continue.
                if os.environ.get("FICHERO_SKIP_DERIVATIVE_RESUME") != "1":
                    resume_pending_derivatives(db, package_path)

                # Run logs from before #5711 move into lines in the background, never at open.
                try:
                    from fichero_server.workflows import run_log_tidy

                    run_log_tidy.queue_if_needed(db)
                except Exception:
                    logger.exception("Could not queue the run history's housekeeping")

                # Convert the library's stored geometry to the page model, in the background,
                # after the migrations above (#5222, ruled 2026-09-20). Returns at once; it
                # never delays the open, and unconverted pages read through as before.
                try:
                    from fichero_server.maintenance import conversion_on_open

                    conversion_on_open.start(db, cache_key)
                except Exception:
                    logger.exception("Could not start the project conversion")

                emit_change(
                    package_str,
                    type="library.opened",
                    actor="system",
                    metadata={
                        "library_name": package_path.name,
                        "source": "db_manager",
                    },
                )

            return self._databases[cache_key]

    def _is_engine_global_library(self, cache_key: str) -> bool:
        """The engine's OWN global library (the registry and shipped presets) is the one
        package opening may create: it is the engine's state, not a library a request named,
        and a fresh install has none until first use. Matched by the exact configured path,
        never by name, so a header naming some other `global.fichero` is still refused."""
        from fichero_server.db.storage import settings

        return cache_key == self._cache_key(settings.global_library_path)

    @staticmethod
    def _cache_key(package_path: str | Path) -> str:
        """The ONE `_databases` key form for a package: NFC + realpath, so
        `/var/…` and `/private/var/…` spellings of one package share one
        connection (#2518, proven live 2026-08-25: the create flow opened the
        same temp package under both and held two). get/close/quiesce all
        funnel through this — close previously `.resolve()`d while quiesce
        did not, so a `/var`-spelled quiesce could miss the open handle.
        The Database keeps the caller's spelling; only the KEY canonicalizes.
        """
        return canonical_library_key(Path(nfc_path(package_path)).expanduser())

    def file_replaced(self, package_path: str | Path) -> bool:
        """Whether the package's open connection points at a database file that is gone or was replaced on disk (#1668):
        only then must it close before the package is used again. A package not open, or the same file, is False: an
        open project with work in flight is never closed for being initialised again (#6588)."""
        key = self._cache_key(package_path)
        with self._lock:
            if key not in self._databases:
                return False
            opened = self._file_ids.get(key)
        try:
            stat = os.stat(Path(nfc_path(package_path)).expanduser() / "fichero.duckdb")
        except OSError:
            return True
        return opened is None or opened != (stat.st_dev, stat.st_ino)

    def close_database(self, package_path: str | Path):
        """Close the shared connection for a package."""
        package_str = self._cache_key(package_path)
        _stop_conversion(package_str)
        _stop_jobs(package_str)

        with self._lock:
            closing = [self._databases.pop(k) for k in [k for k in self._databases if k == package_str]]
            self._file_ids.pop(package_str, None)
        # Outside the manager's lock: a close waits for the statement in flight (#6247), and other libraries open meanwhile.
        for db in closing:
            db.close()
            logger.info(f"Closed database connection: {package_str}")

    def quiesce_database(
        self,
        package_path: str | Path,
        *,
        checkpoint: bool = True,
        close: bool = False,
        timeout: float | None = 120.0,
    ) -> None:
        """Checkpoint and optionally close a package DB.

        This is the safety seam for filesystem-level snapshot/restore work. All
        writes serialize on the package's single shared connection lock (#2508),
        so taking that lock to CHECKPOINT is sufficient to quiesce managed
        writes; independent direct DuckDB connections outside the manager remain
        outside this lock's scope.
        """
        package_str = self._cache_key(package_path)
        if close:
            _stop_conversion(package_str)
            _stop_jobs(package_str)

        with self._lock:
            keys = [k for k in self._databases if k == package_str]
            dbs = [self._databases[k] for k in keys]
        # Outside the manager lock (#8053): a checkpoint waiting on a transaction must not block other libraries' lookups. A
        # timeout leaves every library registered and open; one is dropped from the table only once its checkpoint succeeded.
        for key, db in zip(keys, dbs):
            if checkpoint:
                try:
                    db.checkpoint(timeout if timeout is not None else 120.0)
                except TimeoutError as exc:
                    raise DatabaseBusy(f"Could not quiesce database before restore: {exc}") from exc
                logger.info("Checkpointed database: %s", package_str)
            if close:
                with self._lock:
                    if self._databases.get(key) is db:
                        del self._databases[key]
                db.close()
                logger.info("Closed database connection: %s", package_str)

    def copy_database_file(
        self,
        package_path: str | Path,
        dest: str | Path,
        *,
        source: str | Path | None = None,
        wait: float = 10.0,
        database: Any = None,
        count_rows: Callable[[], dict[str, int]] | None = None,
        rows_at_copy: dict[str, int] | None = None,
    ) -> Path:
        """A CONSISTENT copy of this library's database file.

        `database` is the CALLER'S connection to this library, held and checkpointed with the
        managed ones (#5562). A caller holding a `Database` the manager does not (a test, a
        private manager) otherwise copied with no writer excluded at all.

        `count_rows` + `rows_at_copy` (#5562): the library's row counts AT THE POINT OF THE COPY,
        filled into `rows_at_copy`. A snapshot is proved by comparing the copy with the library;
        counting the library afterwards compared it with a library that had moved on (Marshall:
        a whole page set of dates artifacts and live job rows written while the snapshot's
        exports and vectors were still being copied, refused as "does not read back"). Counted
        under the same locks, once before the CHECKPOINT and once after: connections outside the
        manager (the workflow checkpointer, the activity store) still commit, so the two counts
        agreeing is what says the checkpointed file holds exactly those rows. If they differ the
        copy is retried, bounded by `wait`, and then refused as busy -- never taken against a
        count that is not the copy's.

        Checkpoint and copy as ONE step, without releasing the lock in between
        (#5070 review). `quiesce_database` cannot be used for this: it takes the
        locks, checkpoints, and RETURNS — so a caller that then copies the file
        has given every other writer a window, and the copy can be torn.

        That was survivable while the copy was a belt-and-braces artefact nobody
        proved. It stops being survivable the moment the copy becomes the thing a
        snapshot exports from and a restore restores: a torn copy either fails to
        open or, worse, opens and restores a state the library was never in. That
        is the one thing the record of "what this operation was about to destroy"
        must not be.

        THE LOCK THAT MATTERS IS THE CONNECTION'S, not the registry's. Writes
        serialize on each `Database._lock` (#2508); `self._lock` only protects the
        manager's own cache. So both are held, the inner ones across the copy.

        A library with no managed connection is copied directly — there is no
        writer to exclude, which is the case for a `Database` built outside the
        manager. Such a caller must checkpoint its own connection first; that is
        what `Database.checkpoint()` is for and what the conversion runner does.
        """
        import contextlib
        import shutil

        package = Path(nfc_path(str(package_path)))
        src = Path(source) if source is not None else package / "fichero.duckdb"
        destination = Path(dest)
        package_str = self._cache_key(package_path)

        import time

        # A WRITE IN FLIGHT ON ANOTHER CONNECTION TO THE SAME DATABASE (#5185): a cursor's open
        # transaction, which `Database._lock` does not cover. DuckDB then refuses CHECKPOINT ("there
        # are other write transactions active"), and that surfaced as a 500 from the snapshot route.
        # FORCE CHECKPOINT is NOT the answer: it aborts those transactions -- the write is lost. So
        # WAIT for them: retry, releasing every lock between tries (a writer that needs one to
        # finish must be able to take it), and copy only once a checkpoint succeeded, still under
        # the locks. Bounded: past `wait` seconds the copy is REFUSED by name (`DatabaseBusy`),
        # never taken half-flushed.
        # The ENGINE'S OWN transactions come first: an audited action on another thread holds its
        # connection's `_transaction_gate` from BEGIN to COMMIT and takes `_lock` only per statement,
        # so holding `_lock` alone let this CHECKPOINT run on the shared connection INSIDE that
        # transaction ("the current transaction has transaction local changes" -- a 500, and a
        # checkpoint issued inside someone else's unit of work). Each gate is waited for, bounded
        # by the same deadline, and held across the checkpoint and the copy.
        callers = database  # the loops below rebind `database`
        deadline = time.monotonic() + wait
        pause = 0.02
        busy: Exception | str = "a managed transaction did not finish"
        while True:
            with self._lock:
                managed = [
                    self._databases[key] for key in list(self._databases) if key == package_str
                ]
            if callers is not None and not any(held is callers for held in managed):
                managed.append(callers)
            with contextlib.ExitStack() as stack:
                gated = True
                for database in managed:
                    if not database._transaction_gate.acquire(timeout=max(0.0, deadline - time.monotonic())):
                        gated = False
                        break
                    stack.callback(database._transaction_gate.release)
                if gated:
                    with contextlib.ExitStack() as locks:
                        # Every managed connection's write lock, held across BOTH the
                        # checkpoint and the copy. Normally there is exactly one. BOUNDED like the
                        # gate: a statement holding the lock past the deadline (a slow write through
                        # the shared connection -- the NodeCache now writes there, #5189) is a
                        # refusal by name, never a hang.
                        locked = True
                        for database in managed:
                            if not database._lock.acquire(timeout=max(0.0, deadline - time.monotonic())):
                                locked = False
                                busy = "a statement held the connection's lock"
                                break
                            locks.callback(database._lock.release)
                        if locked:
                            before = count_rows() if count_rows is not None else None
                            checkpointed = False
                            try:
                                for held in managed:
                                    with held._volume_guard():
                                        held.conn.execute("CHECKPOINT")
                                checkpointed = True
                            except Exception as exc:  # noqa: BLE001 -- only the busy case is retried
                                if "other write transactions" not in str(exc):
                                    raise
                                busy = exc
                            after = count_rows() if checkpointed and count_rows is not None else None
                            if checkpointed and after != before:
                                # A connection outside these locks committed across the checkpoint
                                # (#5562): the file and the counts need not agree. Wait and retry.
                                moved = sorted(
                                    t for t in set(after or {}) | set(before or {})
                                    if (after or {}).get(t) != (before or {}).get(t)
                                )
                                busy = f"rows were written while the copy was checkpointed ({', '.join(moved)})"
                                checkpointed = False
                            if checkpointed:
                                if rows_at_copy is not None and after is not None:
                                    rows_at_copy.clear()
                                    rows_at_copy.update(after)
                                if managed:
                                    logger.info(
                                        "Checkpointed %d connection(s) and copied %s under one lock",
                                        len(managed), package_str,
                                    )
                                shutil.copy2(src, destination)
                                return destination
            if time.monotonic() >= deadline:
                holders = [held for database in managed if (held := database.open_transaction())]
                if holders:
                    holder = f"; holding it: {'; '.join(holders)}"
                else:
                    # Only on a refusal: not worth a module at every engine start (#3950 budget).
                    from fichero_server.db.busy_evidence import threads_in_a_database_call

                    writing = threads_in_a_database_call()
                    holder = ("; no managed transaction is open; in a database call now: "
                              + ("; ".join(writing) or "no thread"))
                raise DatabaseBusy(
                    f"a write transaction stayed open for more than {wait:g}s, so {package_str} could "
                    f"not be checkpointed for a consistent copy{holder} ({busy})"
                )
            time.sleep(pause)
            pause = min(pause * 2, 0.5)

    def close_current_thread(self) -> None:
        """No-op under the single-connection model (#2508).

        Previously each thread owned its own connection and a workflow worker
        closed it in its ``finally`` to avoid leaking. Now there is ONE shared
        connection per package owned by the manager — a worker thread must NOT
        close it (the event loop and every other thread share it). Connection
        teardown is owned by ``close_database`` / ``close_all`` /
        ``quiesce_database``. Kept as a no-op so existing ``finally`` callers
        (e.g. task_workers) need no change.
        """
        return

    @property
    def active_count(self) -> int:
        """Number of packages with an open shared connection."""
        return len(self._databases)

    def open_library_paths(self) -> list[str]:
        """Return a stable snapshot of package paths with live connections."""
        with self._lock:
            return sorted(self._databases)

    def checkpoint_all(self) -> None:
        """At quit, before runs are stopped: write every open project's WAL into its file (#5644). Stopping the
        runs can take longer than the app waits before SIGKILL (2026-10-10: one run in flight, three projects
        left with a WAL). A project whose connection is busy for more than a moment is skipped, not waited on:
        `close_all` still closes it, and its WAL replays safely at the next open."""
        with self._lock:
            databases = list(self._databases.items())
        for key, db in databases:
            try:
                db.checkpoint(0.2)
            except (TimeoutError, duckdb.Error) as exc:
                logger.info("Not checkpointed at quit (%s): %s", key, exc)

    def close_all(self):
        """Close every package's shared connection."""
        _stop_conversion(None)
        _stop_jobs(None)
        with self._lock:
            databases = list(self._databases.items())
            self._databases.clear()
        # Closed outside the manager lock (#8053): a close waiting on a transaction must not block other libraries' lookups.
        for cache_key, db in databases:
            try:
                db.close()
                logger.info(f"Closed database: {cache_key}")
            except TimeoutError as exc:
                logger.warning("Not closed at quit (%s): %s", cache_key, exc)
        logger.info("All database connections closed")


def _stop_conversion(package_path: str | None) -> None:
    """Stop a library's background conversion at a page boundary BEFORE its connection closes
    (#5222), outside the manager lock: the runner finishes its page, then sees the stop."""
    from fichero_server.maintenance import conversion_on_open

    conversion_on_open.stop(package_path)


def _stop_jobs(package_path: str | None) -> None:
    """Stop a library's job threads BEFORE its connection closes (#5503), outside the manager lock
    (a job may be opening a library): they forget it, and a lane left with no library ends. Opening
    it again resumes its jobs (`jobs.resume`). None: every library, the engine shutting down.

    First its runs in flight are stopped and noted (#5608, `run_account.closing_runs`), before a job thread
    could let one end in words that are not how it ended: opening it again marks them interrupted."""
    from fichero_server.execution import jobs
    from fichero_server.workflows.run_account import closing_runs, release_readers

    keys = [package_path] if package_path is not None else db_manager.open_library_paths()
    for key in keys:
        db = db_manager.open_database(key)
        if db is None:
            continue
        try:
            stopped = closing_runs(db)
            if stopped:
                logger.warning("Closing %s stopped %d run(s) in flight: %s", key, len(stopped), stopped)
        except Exception:
            logger.exception("Could not stop the runs in flight of %s", key)
    jobs.stop(package_path)
    release_readers(package_path)


# Global singleton
db_manager = DatabaseManager()


#: The file a library's managed Database keeps (`DatabaseManager.get_database`).
LIBRARY_FILE = "fichero.duckdb"
#: A loose database file a test or tool hands a store: its own Database, one per file in this process.
_LOOSE: dict[str, "Database"] = {}
_LOOSE_LOCK = threading.Lock()


def database_for_file(db_path: str | Path) -> "Database":
    """The one managed Database for a store handed a database file (#5645, `source.store.one-managed-database`):
    the open Database holding that file, else the library's through `db_manager`; a loose file (a test's, a tool's)
    gets a Database of its own, kept for the process. A store that takes this keeps no connection of its own."""
    from fichero_server.db import Database

    real = os.path.realpath(str(db_path))
    for db in list(db_manager._databases.values()):
        if os.path.realpath(str(db.path)) == real:
            return db
    path = Path(db_path)
    if path.name == LIBRARY_FILE:
        return db_manager.get_database(path.parent)
    with _LOOSE_LOCK:
        if real not in _LOOSE:
            _LOOSE[real] = Database(path)
        return _LOOSE[real]
