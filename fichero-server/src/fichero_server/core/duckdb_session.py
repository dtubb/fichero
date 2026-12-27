"""DuckDB connection factory that pins the session clock to UTC (#4347).

DuckDB's ``TIMESTAMP`` type is naive. Binding a timezone-aware datetime to a
``TIMESTAMP`` column makes DuckDB first shift the instant into the *session*
timezone and then drop the offset — so on a UTC-3 machine an aware
``12:01Z`` lands on disk as ``09:01``, indistinguishable from the old naive
local writes this issue set out to remove.

Pinning ``TimeZone='UTC'`` makes that shift a no-op: the wall clock stored in
every ``TIMESTAMP`` column is UTC, matching the read-side contract that a naive
stored value *is* UTC (see ``fichero_server.core.timeutil.ensure_utc``). It also
makes SQL ``CURRENT_TIMESTAMP`` and any ``TIMESTAMPTZ`` casts agree with the
Python writes.

Every ``duckdb.connect`` in server source goes through here.
"""

from __future__ import annotations

import contextlib
import contextvars
import hashlib
import logging
import os
import re
import tempfile
import threading
import time
import weakref
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator, Sequence

import duckdb

logger = logging.getLogger(__name__)


def checkpoint_tolerating_writers(conn: Any, what: str, *, attempts: int = 8, wait: float = 0.25) -> bool:
    """CHECKPOINT, retrying for about 2 s while another connection holds a write transaction (DuckDB refuses a
    checkpoint then). Returns False and logs a warning when it still cannot: the open goes on and the next clean
    checkpoint covers it, because a database must not fail to open for a write in flight (#8041)."""
    import time

    for attempt in range(attempts):
        try:
            conn.execute("CHECKPOINT")
            return True
        except duckdb.TransactionException as exc:
            if "other write transactions" not in str(exc):
                raise
            if attempt + 1 < attempts:
                time.sleep(wait)
    logger.warning("%s: CHECKPOINT skipped, another write transaction stayed active; the next clean checkpoint covers it", what)
    return False

_CONSTANT_DEFAULT = re.compile(r"^(NULL|TRUE|FALSE|-?\d+(\.\d+)?|'(?:[^']|'')*'(::\w+)?|CAST\('(?:[^']|'')*' AS [\w() ,]+\))$", re.IGNORECASE)


def alter_table(execute: Any, table: str, clause: str, *, checkpoint: Any = None) -> None:
    """The one door for `ALTER TABLE <table> <clause>` (`data.durability.alter-through-one-door`, #8050). DuckDB cannot
    replay an ALTER on a table that has a column with a non-constant default (`DEFAULT CURRENT_TIMESTAMP`, `nextval`, ...),
    so when this table has one the ALTER is checkpointed out of the WAL at once (#8041). `execute` is a connection's
    `execute`; `checkpoint` replaces the immediate CHECKPOINT where one cannot run (inside a transaction)."""
    execute(f"ALTER TABLE {table} {clause}")
    bare = table.strip().strip('"')
    defaults = execute(
        "SELECT column_default FROM duckdb_columns() WHERE table_name = ? AND column_default IS NOT NULL", [bare]
    ).fetchall()
    if any(not _CONSTANT_DEFAULT.match(str(row[0]).strip()) for row in defaults):
        if checkpoint is not None:
            checkpoint()
        else:
            checkpoint_tolerating_writers(SimpleNamespace(execute=execute), f"table {bare}")


__all__ = [
    "alter_table",
    "connect_utc",
    "rebuild_secondary_indexes",
    "rebuilt_after_replay",
    "wal_left_behind",
    "pin_utc_session",
    "get_query_count",
    "reset_query_count",
    "self_test_counting",
    "count_statements",
]

# Per-request SQL query counter (#4443). A context var, not a plain module
# global, because a var written in one asyncio task/thread must not leak into
# a concurrent request's count.
#
# It holds a MUTABLE one-item list, not a bare int, on purpose: most DB work
# in this codebase is synchronous and runs via Starlette's `run_in_threadpool`
# (anyio `to_thread.run_sync`), which executes it inside a *copy* of the
# current context — `ContextVar.set()` there rebinds the variable only in
# that copy, and the increment would be lost the moment the thread returns.
# Mutating the boxed list in place instead changes the same object the outer
# context's copy of the var still points at (contexts copy the var->object
# mapping, not the object's contents), so the count survives the hop back.
_query_count: contextvars.ContextVar[list[int]] = contextvars.ContextVar(
    "fichero_duckdb_query_count"
)


def _counting_enabled() -> bool:
    # Same opt-in as the timing ratchet (tests/perf_ratchet.py): off on a
    # developer's laptop, on under the gate. Checked per-connect, not per
    # query, so there is zero overhead when off — no wrapping happens at all.
    return os.environ.get("FICHERO_PERF_RATCHET") == "1"


def reset_query_count() -> None:
    """Start a fresh query counter, e.g. at the start of a request.

    A NEW box each time — reusing one across requests would let a threadpool
    call from a previous request's (already-returned) copied context keep
    mutating a box a later request is also reading.
    """
    _query_count.set([0])


def get_query_count() -> int:
    """Queries issued (via `execute`/`executemany`) since the last reset."""
    box = _query_count.get(None)
    return box[0] if box is not None else 0


def _bump_query_count() -> None:
    # No box means a connection was used with no `reset_query_count()` ever
    # called in this context (e.g. a background task, not a tracked request)
    # — nothing to add to, so this is a no-op rather than an error.
    box = _query_count.get(None)
    if box is not None:
        box[0] += 1


class _QueryCountingConnection:
    """Proxies a DuckDB connection, counting `execute`/`executemany` calls.

    `duckdb.DuckDBPyConnection` is a C extension type — its attributes are
    read-only, so a query cannot be counted by monkeypatching `conn.execute`
    directly (tried; raises `AttributeError: attribute 'execute' is
    read-only`). This wraps the connection instead and forwards everything
    else via `__getattr__`, including the common `conn.execute(...).fetchall()`
    chain: `execute` returns the *real* connection, so the trailing
    `.fetchall()` runs on it directly and needs no wrapping of its own.
    """

    __slots__ = ("_conn", "_box", "_request", "_wide")

    def __init__(self, conn: duckdb.DuckDBPyConnection, box: list[int] | None = None, *, request: bool = True,
                 wide: bool = False) -> None:
        # `request`: count into the request's context var (the query-count ratchet); `wide`: also into every box a
        # `count_statements_everywhere` block holds, whichever thread runs the statement.
        object.__setattr__(self, "_request", request)
        object.__setattr__(self, "_wide", wide)
        object.__setattr__(self, "_conn", conn)
        # With a box of its own (`count_statements`) the wrap counts into it, whichever thread or context runs the
        # statement, and wraps the cursors it hands out; without one it counts into the request's context var.
        object.__setattr__(self, "_box", box)

    def _bump(self) -> None:
        if self._box is not None:
            self._box[0] += 1
        elif self._request:
            _bump_query_count()
        if self._wide:
            for box in tuple(_everywhere_boxes):
                box[0] += 1

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        self._bump()
        return self._conn.execute(*args, **kwargs)

    def executemany(self, *args: Any, **kwargs: Any) -> Any:
        self._bump()
        return self._conn.executemany(*args, **kwargs)

    def cursor(self) -> Any:
        cur = self._conn.cursor()
        if self._box is not None:
            return _QueryCountingConnection(cur, self._box)
        return _QueryCountingConnection(cur, request=False, wide=True) if self._wide else cur

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)


#: The boxes of the `count_statements_everywhere` blocks open now; read without a lock (a tuple copy), added and removed
#: under the GIL.
_everywhere_boxes: list[list[int]] = []
STEP_COUNTING_ENV = "FICHERO_STEP_COUNTING"


def _step_counting_enabled() -> bool:
    return os.environ.get(STEP_COUNTING_ENV) == "1"


class StatementCount:
    """The statements `count_statements` has seen so far."""

    def __init__(self, box: list[int]) -> None:
        self._box = box

    @property
    def count(self) -> int:
        return self._box[0]


@contextlib.contextmanager
def count_statements(db: Any) -> Iterator[StatementCount]:
    """Count every SQL statement `db` runs inside the block, on its connection and on the read cursor it opens.

    For engine tests that hold a hot path to a statement budget that does not grow with the data (#8214). It wraps the
    already-open connection, so it needs no `FICHERO_PERF_RATCHET`, and it counts into its own box, so a statement run on
    a request thread is counted too. The connection and the read cursor are put back on exit.
    """
    box = [0]
    real, real_read = db.conn, db._read_conn
    db.conn = db.duck = _QueryCountingConnection(real, box)
    db._read_conn = None  # opened again from the counting wrap, on first use
    try:
        yield StatementCount(box)
    finally:
        db.conn = db.duck = real
        db._read_conn = real_read


@contextlib.contextmanager
def count_statements_everywhere() -> Iterator[StatementCount]:
    """Count every SQL statement run inside the block on any connection or cursor, on any thread, without touching
    `db.conn`: a step that opens its own cursors or runs workers (make-a-vector, find-regions) is counted whole.

    Only connections opened while `FICHERO_STEP_COUNTING=1` are wrapped to be counted; with it unset this raises rather
    than report 0 as a count."""
    if not _step_counting_enabled():
        raise RuntimeError(f"{STEP_COUNTING_ENV}=1 must be set before the library's connections open")
    box = [0]
    _everywhere_boxes.append(box)
    try:
        yield StatementCount(box)
    finally:
        _everywhere_boxes.remove(box)


def self_test_counting() -> int:
    """Run one known query through `connect_utc` and report how many were counted.

    Returns 0 whenever counting isn't armed (`FICHERO_PERF_RATCHET` unset) —
    that is correct, not blind: "off" and "broken" must stay distinguishable,
    which is why the caller (the query-count ratchet's session-start check,
    tests/conftest.py) only calls this once it has confirmed the ratchet is
    enabled. With it enabled, any answer other than 1 means the wrap in this
    module stopped counting, and the ratchet's "no regression" would be a lie.
    """
    reset_query_count()
    conn = connect_utc(":memory:")
    try:
        conn.execute("SELECT 1")
    finally:
        conn.close()
    return get_query_count()


def fetch_one(cur: Any) -> Any:
    """The first row of `cur`'s result, read to the end (#6236). A result left after `fetchone()` keeps its statement's
    transaction open until the connection's next statement: an idle connection (a read cursor, a second Database)
    then holds every later update's undo, which spilled to disk and made each names page slower than the last."""
    rows = cur.fetchall()
    return rows[0] if rows else None


def pin_utc_session(conn: duckdb.DuckDBPyConnection) -> duckdb.DuckDBPyConnection:
    """Set ``TimeZone='UTC'`` on an existing connection and return it.

    A DuckDB build without the ICU extension has no ``TimeZone`` setting at all;
    such a build also performs no timezone conversion on bind, so the UTC
    contract already holds and the failure is logged rather than raised.
    """
    try:
        conn.execute("SET TimeZone='UTC'")
    except Exception as exc:  # pragma: no cover - build without ICU
        logger.debug("Could not pin DuckDB session timezone to UTC: %s", exc)
    return conn


# The buffer-pool cap (the 2026-08-22 Air OOM): DuckDB's default is 80% OF PHYSICAL RAM PER DATABASE, and the
# app routinely holds 4+ open at once (per-library packages + global + app.duckdb) -- a structural overcommit on any
# machine. Spills go to disk instead. One app-wide budget, scaled to the Mac and shared by the open instances
# (manager ruling 2026-10-19): a flat 1.5 GB each was up to 6 GB on a 16 GB Mac.
#
# The 2026-10-30 Air OOM: 10% of 8 GB split four ways (two libraries, global.fichero, app.duckdb) is the 256 MiB floor,
# and a 69k-document library does not fit under it: a document view, the Trash listing and a recipe's root query each
# read `documents` rows of several KB (page text, line boxes) and failed 170 times in a morning with "failed to allocate
# data of size 16.0 MiB (257 MiB/256 MiB used)". A running query's string arenas (16 MiB per thread) are not evictable,
# so the spill directory cannot save it. Hence: the budget is never under what one library of 100k pages measurably
# needs (`BUDGET_FLOOR_BYTES`); the engine's own small files take a slice sized by the budget and their file instead of
# an equal quarter (`small_share_bytes`); and on a small Mac each instance runs few threads (`THREADS_ON_A_SMALL_MAC`).
#: With this set, it is the TOTAL budget (e.g. "4GB"), split the same way; it replaces the computed figure.
DUCKDB_MEMORY_LIMIT_ENV = "FICHERO_DUCKDB_MEMORY_LIMIT"
#: The share of physical memory all open DuckDB instances may use between them, when that is above the floor.
BUDGET_FRACTION = 0.10
#: The budget is never under this: an 8 GB Mac gets 1 GiB, not 819 MiB (one 100k-page library measured ~700 MiB peak).
BUDGET_FLOOR_BYTES = 1024**3
#: No library instance gets less than this, so many open instances may together pass the budget; the floor wins.
FLOOR_BYTES = 256 * 1024**2
#: The engine's own databases (app.duckdb; global.fichero while it is small) take this share of the budget each, or
#: twice their file, whichever is more (app.duckdb holds the action audits, JSON before/after: a 67 MiB file did not
#: list at 64 MiB), never under `SMALL_FLOOR_BYTES`, never over an equal share. Rounded up to `SMALL_STEP_BYTES` so a
#: file that grows by a page does not re-share every instance.
SMALL_SHARE_FRACTION = 0.05
SMALL_FLOOR_BYTES = 64 * 1024**2
SMALL_STEP_BYTES = 32 * 1024**2
#: On a Mac with less memory than this, each instance runs `THREADS_ON_A_SMALL_MAC` threads: a thread owns a 16 MiB
#: string arena while it scans, and DuckDB's default (every core) multiplies that past the share.
SMALL_MAC_BYTES = 12 * 1024**3
THREADS_ON_A_SMALL_MAC = 2

_UNITS = {"b": 1, "kb": 1000, "mb": 1000**2, "gb": 1000**3, "tb": 1000**4,
          "kib": 1024, "mib": 1024**2, "gib": 1024**3, "tib": 1024**4}


def parse_size(text: str) -> int:
    """Bytes in a DuckDB size string ("1.5GB", "256 MiB", "512"); ValueError for anything else."""
    import re

    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+)\s*([a-zA-Z]*)\s*", text or "")
    unit = (m.group(2) or "b").lower() if m else ""
    if not m or unit not in _UNITS:
        raise ValueError(f"not a memory size: {text!r}")
    return int(float(m.group(1)) * _UNITS[unit])


def physical_memory_bytes() -> int | None:
    """This Mac's physical memory (a seam: tests fake it)."""
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        return None


def total_budget_bytes() -> int:
    """All open instances' budget together: the env override if set (raises, as an explicit bound must), else
    BUDGET_FRACTION of physical memory (unknown memory: 16 GiB assumed)."""
    explicit = os.environ.get(DUCKDB_MEMORY_LIMIT_ENV)
    if explicit:
        try:
            return parse_size(explicit)
        except ValueError as exc:
            raise RuntimeError(
                f"{DUCKDB_MEMORY_LIMIT_ENV}={explicit!r} could not be applied -- "
                f"refusing to run this connection unbounded: {exc}"
            ) from exc
    from fichero_server.llm.local_model_facts import GIB  # the one GiB (#5833); lazy: no import cost at startup

    return max(BUDGET_FLOOR_BYTES, int((physical_memory_bytes() or 16 * GIB) * BUDGET_FRACTION))


def small_file_bytes() -> int:
    """A global.fichero larger than this on disk is a real library and shares as one: twice a small file's base share."""
    return 2 * max(SMALL_FLOOR_BYTES, int(total_budget_bytes() * SMALL_SHARE_FRACTION))


def _file_bytes(key: str) -> int:
    try:
        return Path(key).stat().st_size
    except OSError:
        return 0  # not on disk yet (new and empty), or an in-memory key


def is_small_instance(key: str) -> bool:
    """Whether `key` (a file's real path, or `memory:...`) is one of the engine's own small databases: app.duckdb, or
    global.fichero while its file is under `small_file_bytes()`. Asked at every re-share (`_shares_drifted`), so a
    global library that grows during a session starts sharing as a library at the next connect."""
    path = Path(key)
    if path.name == "app.duckdb":
        return True
    return path.parent.name == "global.fichero" and _file_bytes(key) < small_file_bytes()


def small_share_bytes(key: str, open_instances: int) -> int:
    """What one of the engine's small databases may hold: `SMALL_SHARE_FRACTION` of the budget or twice its file,
    whichever is more, in `SMALL_STEP_BYTES` steps; never under `SMALL_FLOOR_BYTES`, never over an equal share."""
    budget = total_budget_bytes()
    want = max(SMALL_FLOOR_BYTES, int(budget * SMALL_SHARE_FRACTION), 2 * _file_bytes(key))
    want = -(-want // SMALL_STEP_BYTES) * SMALL_STEP_BYTES
    return max(SMALL_FLOOR_BYTES, min(want, budget // max(1, open_instances)))


def instance_limit_bytes(open_instances: int, small_shares: Sequence[int] | int = ()) -> int:
    """What each LIBRARY instance may hold when `open_instances` are open and the engine's small files take
    `small_shares` off the top (an int: that many at their base share): its share of the rest, never under the floor."""
    if isinstance(small_shares, int):
        base = max(SMALL_FLOOR_BYTES, int(total_budget_bytes() * SMALL_SHARE_FRACTION))
        small_shares = [base] * small_shares
    libraries = max(1, open_instances - len(small_shares))
    return max(FLOOR_BYTES, (total_budget_bytes() - sum(small_shares)) // libraries)


def threads_per_instance() -> int | None:
    """How many threads each instance runs: capped on a small Mac, DuckDB's default (None) elsewhere."""
    memory = physical_memory_bytes()
    return THREADS_ON_A_SMALL_MAC if memory is not None and memory < SMALL_MAC_BYTES else None


def spill_directory() -> Path:
    """Where big queries spill: this app's temp dir (inside the container when sandboxed), never a bare /tmp."""
    tmp = Path(tempfile.gettempdir())
    if tmp.resolve() in (Path("/tmp").resolve(), Path("/private/tmp")):
        tmp = Path.home() / "Library" / "Caches" / "Fichero"
    return tmp / "fichero-duckdb-spill"


def instance_spill_directory(key: str) -> Path:
    """One instance's own folder under `spill_directory`: DuckDB names its spill files the same in every instance
    (`duckdb_temp_storage_DEFAULT-0.tmp`), so two instances in one folder overwrite and delete each other's mid-query
    (#6272: "Could not read enough bytes"). The process id keeps two engines apart; the key, two instances in one. The
    name ends in the parent's, so a setting read back still names the spill folder."""
    digest = hashlib.sha256(key.encode()).hexdigest()[:16]
    return spill_directory() / f"{os.getpid()}-{digest}-{spill_directory().name}"


#: The open instances by file (connections to one file share an instance, and so its limit): key -> live
#: connections, weakly held where a connection allows it. `_applied` is the limit last set on each, in bytes.
_instances: dict[str, list[Any]] = {}
_applied: dict[str, int] = {}
_instances_lock = threading.Lock()
#: How many connections of one file are remembered: enough to find one that is still open, not one per poll.
_REFS_PER_INSTANCE = 4


#: The last failed liveness probe (a closed instance is normal; an odd error text is worth seeing).
_last_probe_error: dict[str, str] = {}
#: Instances whose limit could not be re-applied, by key: retried at the next rebalance (`_applied` is not updated).
apply_failures: dict[str, str] = {}


def _live(refs: list[Any]) -> Any:
    """The first still-open connection among `refs`, or None. Probed on a cursor of its own: a connection is not for
    two threads, and another may be mid-query on this one."""
    for ref in refs:
        conn = ref() if isinstance(ref, weakref.ReferenceType) else ref
        if conn is None:
            continue
        try:
            conn.cursor().execute("SELECT 1").fetchall()  # read to the end: no snapshot left open (#6236)
            return conn
        except Exception as exc:  # noqa: BLE001 -- closed (or invalidated): no longer an open instance
            said = f"{type(exc).__name__}: {exc}"
            if _last_probe_error.get("error") != said:  # said once per kind of failure, not on every rebalance
                logger.warning("A DuckDB instance no longer answers (treated as closed): %s", said)
            _last_probe_error["error"] = said
            continue
    return None


def _set_limit(conn: Any, limit: int) -> None:
    """THE one place a limit is set (a seam for tests); on the instance, whichever connection asks."""
    conn.cursor().execute(f"SET memory_limit='{limit // 1024**2}MiB'")
    threads = threads_per_instance()
    if threads is not None:
        conn.cursor().execute(f"SET threads={threads}")


def _shares(keys: list[str]) -> tuple[dict[str, int], int]:
    """Each open instance's share by key, and a library's: the small files first (`small_share_bytes`), the rest split."""
    small = {key: small_share_bytes(key, len(keys)) for key in keys if is_small_instance(key)}
    limit = instance_limit_bytes(len(keys), list(small.values()))
    return {key: small.get(key, limit) for key in keys}, limit


def _shares_drifted() -> bool:
    """Whether a small file's share moved since it was set (it grew, or global.fichero outgrew the small size): a stat
    per small file, no query, so it is cheap enough for every connect."""
    with _instances_lock:
        keys = list(_instances)
        applied = dict(_applied)
    if not any(applied.get(key) is not None for key in keys):
        return False
    share, _ = _shares(keys)
    return any(key in applied and applied[key] != share[key] for key in keys)


def _rebalance() -> None:
    """Give every open instance its share of the budget. The shares are worked out under the lock; the SETs, one per
    instance whose share CHANGED, run outside it. A close is seen here (the instance no longer answers)."""
    with _instances_lock:
        keepers: dict[str, Any] = {}
        for key, refs in list(_instances.items()):
            conn = _live(refs)
            if conn is None:
                del _instances[key]
                _applied.pop(key, None)
            else:
                keepers[key] = conn
        share, limit = _shares(list(keepers))
        todo = [(key, conn) for key, conn in keepers.items() if _applied.get(key) != share[key]]
    if todo:  # the share in force, at warning so a run that keeps only warnings has it: on the M4 it was unknown (#6236)
        small = {key: share[key] // 1024**2 for key in keepers if share[key] != limit}
        logger.warning("DuckDB memory: %d open instance(s), %d MiB each library, small files %s MiB, %s thread(s) each "
                       "(budget %d MiB)", len(keepers), limit // 1024**2, sorted(small.values()),
                       threads_per_instance() or "default", total_budget_bytes() // 1024**2)
    for key, conn in todo:
        try:
            _set_limit(conn, share[key])
            with _instances_lock:
                _applied[key] = share[key]
                apply_failures.pop(key, None)
        except Exception as exc:  # noqa: BLE001
            apply_failures[key] = str(exc)  # recorded where a caller can read it; retried next time
            logger.warning("Could not re-apply the DuckDB memory limit: %s", exc)


def rebalance_memory_limits() -> None:
    """Re-apply the shares after an instance closed (callers that close a database may call this)."""
    _rebalance()


def apply_memory_limit(conn: duckdb.DuckDBPyConnection, key: str | None = None) -> duckdb.DuckDBPyConnection:
    """Register this connection's instance and cap it, and the others, at their share of the budget; point the spill
    at the app temp dir.

    A connect to a file already open (every poll) costs one read of its limit: it joins the instance, which already has
    its share, so nothing else is touched. Only a NEW instance (or one that was closed and opened again, back at
    DuckDB's default) re-shares the budget.

    The cap IS the Air-OOM guard (2026-08-24): an uncapped DuckDB claims 80% of RAM per open database. A cap that
    silently fails to apply is the #4395 shape -- a protection that reads as present and does nothing -- so an
    EXPLICIT limit (the env total) that cannot be applied raises (the user asked for a bound; running unbounded
    instead is a substitution). Only the computed cap degrades to a loud warning, because refusing every connect on
    an exotic DuckDB build would trade a memory risk for a broken app.
    """
    explicit = os.environ.get(DUCKDB_MEMORY_LIMIT_ENV)
    key = key or f"memory:{id(conn)}"
    try:
        spill = instance_spill_directory(key)
        spill.parent.mkdir(parents=True, exist_ok=True)  # the leaf is DuckDB's to make, and so to remove at close
        try:
            conn.execute("SET temp_directory=?", [str(spill)])
        except duckdb.Error as exc:
            # An instance that has already spilled keeps the directory it spilled to: DuckDB refuses a switch. That must
            # not stop the memory cap below from applying (it did: the cap never ran, and the warning repeated every poll).
            logger.debug("DuckDB kept its spill directory: %s", exc)
        try:
            ref: Any = weakref.ref(conn)
        except TypeError:  # ponytail: a connection that cannot be weakly held is held strongly until closed
            ref = conn
        with _instances_lock:
            known = key in _instances
            refs = _instances.setdefault(key, [])
            # The newest connections are kept: once the old ones are closed, only a recent one still answers, and an
            # instance with no answering ref is dropped and left at DuckDB's default 80% of RAM (#8291).
            refs.append(ref)
            del refs[:-_REFS_PER_INSTANCE]
            expected = _applied.get(key)
        # Joined an instance that already has its share: its limit is what we set (a reopened one is back at default).
        # (DuckDB prints a size rounded -- "1.6 GiB" -- so "the same" is within 6%, not to the byte.)
        shared = known and expected is not None and abs(parse_size(
            fetch_one(conn.execute("SELECT current_setting('memory_limit')"))[0].replace(" ", "")) - expected
        ) <= max(1024**2, expected * 0.06)
        if not shared:
            with _instances_lock:
                _applied.pop(key, None)  # whatever was set is gone with the instance: set it again
            _rebalance()
        elif _shares_drifted():  # a small file grew past its step: re-share at this connect, not the next start
            _rebalance()
        if explicit:
            total_budget_bytes()  # raises for an unparsable explicit value, before the connection is handed out
    except Exception as exc:  # pragma: no cover - setting unsupported
        if explicit:
            raise RuntimeError(
                f"{DUCKDB_MEMORY_LIMIT_ENV}={explicit!r} could not be applied -- "
                f"refusing to run this connection unbounded: {exc}"
            ) from exc
        logger.warning("Could not cap DuckDB memory: %s", exc)
    return conn


def connect_utc(database: Any = ":memory:", **kwargs: Any) -> duckdb.DuckDBPyConnection:
    """``duckdb.connect`` with the session timezone pinned to UTC.

    When the query-count ratchet is armed (``FICHERO_PERF_RATCHET=1``), the
    returned connection is wrapped to count `execute`/`executemany` calls —
    this is the one chokepoint every server connection is created through, so
    wrapping it here counts every query the app issues without touching any
    of the ~100 call sites that use `self.conn.execute(...)`.

    The first time this process opens a file the last session did not close cleanly, the
    indexes are rebuilt before the connection is handed out (#5644, the note at the end of this
    module) -- whichever caller opens it first: the library, the activity store, the scheduler.
    """
    key = _file_key(database, kwargs)
    if key is None:
        conn = apply_memory_limit(pin_utc_session(duckdb.connect(database, **kwargs)))
    else:
        # One lock per FILE: opens of different files never wait on each other (review, #5644).
        with _registry_lock:
            first_open_lock = _first_open_locks.setdefault(key, threading.Lock())
        with first_open_lock:
            replaying = key not in _opened_in_this_process and wal_left_behind(key)
            conn = apply_memory_limit(pin_utc_session(_connect_or_set_wal_aside(database, kwargs, key)), key)
            _opened_in_this_process.add(key)
            if replaying:
                rebuilt, failed = rebuild_secondary_indexes(conn)
                if not failed:
                    _rebuilt_after_replay.add(key)
                logger.warning(
                    "rebuilt %d secondary indexes on %s: the last session ended without a clean close (#5644)",
                    rebuilt, key,
                )
    if _counting_enabled() or _step_counting_enabled():
        return _QueryCountingConnection(conn, request=_counting_enabled(), wide=_step_counting_enabled())  # type: ignore[return-value]
    return conn


# ---------------------------------------------------------------------------
# DuckDB 1.4+ writes wrong secondary indexes after replaying a WAL (#5644)
# ---------------------------------------------------------------------------
#
# Measured 2026-10-09 (`scripts/repro_duckdb_wal_index.py`): a process that dies with a WAL
# leaves its rows safe, and the next open replays them correctly -- but the FIRST checkpoint
# after that replay writes every secondary (ART) index without the replayed rows. From then on
# a lookup through the index misses rows that are there (a page's segments, a run's activity),
# and an UPDATE or DELETE of such a row raises FATAL "Failed to delete all rows from index",
# invalidating the database. DuckDB 1.3.2 is clean; 1.4.4 through 1.5.6 all do it. Primary
# keys, column UNIQUE and table UNIQUE constraints are not affected (measured), so they are left alone;
# `CREATE UNIQUE INDEX` indexes are, and are rebuilt too (#8046).
#
# The engine dies with a WAL whenever the app quits or crashes mid-write, so this is the
# ordinary case, not an edge. Rebuilding the indexes from their tables right after the replay,
# before anything can checkpoint, writes correct ones.


#: Files this process has opened. Only a file's FIRST open here can replay a WAL left by a session
#: that died; later ones join the instance already open (or, after a FATAL, the library's own
#: reconnect handles it: `Database._reconnect_after_invalidated`).
_opened_in_this_process: set[str] = set()
#: Files whose every index was rebuilt at their first open here (the library's one-time repair
#: then has nothing left to do: `rebuilt_after_replay`).
_rebuilt_after_replay: set[str] = set()
_first_open_locks: dict[str, threading.Lock] = {}
_registry_lock = threading.Lock()


#: Files whose unreplayable WAL this process set aside (once per file), key -> health note (file name, no path).
_wal_set_aside: dict[str, str] = {}
_WAL_REPLAY_FAILURE = "Failure while replaying WAL file"


def wal_set_aside_notes() -> list[str]:
    """One sentence per file whose WAL was set aside in this process, for health (names only: it is unauthenticated)."""
    return list(_wal_set_aside.values())


CLOSE_GATE_WAIT_SECONDS = 5.0


@contextlib.contextmanager
def gate_then_lock(db: Any, wait: float, what: str):
    """A library's transaction gate, then its lock, together bounded by `wait` seconds (#8053). An audited action on another
    thread holds the gate from BEGIN to COMMIT, so a CHECKPOINT or a close under the lock alone ran inside its unit of work;
    past `wait` a `TimeoutError` names what was held, and the caller carries on (the WAL replays at the next open)."""
    deadline = time.monotonic() + wait
    if not db._transaction_gate.acquire(timeout=wait):
        raise TimeoutError(f"a transaction did not finish before the {what}")
    try:
        if not db._lock.acquire(timeout=max(0.0, deadline - time.monotonic())):
            raise TimeoutError(f"a statement held the connection's lock before the {what}")
        try:
            yield
        finally:
            db._lock.release()
    finally:
        db._transaction_gate.release()


def _newest_backup_note(path: Path) -> str:
    """For the health note: the newest `app.duckdb` backup, which the person can restore by hand (#8052)."""
    if path.name != "app.duckdb":
        return ""
    newest = max(path.parent.glob(f"{path.name}.last-good-*"), default=None)
    return f" The newest backup is {newest.name}." if newest else ""


def _connect_or_set_wal_aside(database: Any, kwargs: dict, key: str) -> duckdb.DuckDBPyConnection:
    """``duckdb.connect``; when DuckDB cannot replay the file's WAL, move the WAL aside and open again (#8041).

    DuckDB 1.x cannot replay an ``ALTER TABLE ... ADD/DROP COLUMN`` on a table with a non-constant default, so a process
    that died between such an ALTER and the next checkpoint leaves a file every start fails to open. The WAL is renamed
    to ``<file>.wal.unreplayable-<UTC stamp>`` (never deleted: a newer DuckDB can read it) once per file per process;
    every write in it that was not checkpointed is lost from the database, and the log and health say so.
    """
    try:
        return duckdb.connect(database, **kwargs)
    except duckdb.InternalException as exc:
        wal = Path(f"{key}.wal")
        if _WAL_REPLAY_FAILURE not in str(exc) or key in _wal_set_aside or not wal.exists():
            raise
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        aside = wal.with_name(f"{wal.name}.unreplayable-{stamp}")
        os.replace(wal, aside)
        name = Path(key).name
        _wal_set_aside[key] = (
            f"The last session's un-checkpointed changes to {name} could not be read and were set aside "
            f"as {aside.name}." + _newest_backup_note(Path(key))
        )
        logger.error(
            "DuckDB could not replay the WAL of %s (%s); set it aside at %s and opened the file without it. "
            "Every write in that WAL that was not checkpointed is dropped from the database (#8041)",
            key, str(exc).splitlines()[0], aside,
        )
        return duckdb.connect(database, **kwargs)


def rebuilt_after_replay(database: str | Path) -> bool:
    """Whether this process rebuilt every index of `database` when it first opened it."""
    return os.path.realpath(str(database)) in _rebuilt_after_replay


def _file_key(database: Any, kwargs: dict) -> str | None:
    """The file a connect opens, or None for an in-memory or read-only one (it never checkpoints)."""
    if kwargs.get("read_only") or not isinstance(database, (str, Path)):
        return None
    if str(database) in ("", ":memory:") or str(database).startswith(":memory:"):
        return None
    return os.path.realpath(str(database))


def wal_left_behind(database: str | Path) -> bool:
    """Whether the last session on this file ended without a clean close.

    A clean close checkpoints and removes the ``.wal``; one still there at open means DuckDB is
    about to replay it. Ask BEFORE connecting -- the connection itself starts the replay.
    """
    return Path(f"{database}.wal").exists()


def rebuild_secondary_indexes(conn: duckdb.DuckDBPyConnection) -> tuple[int, int]:
    """Drop and recreate every non-primary index, unique ones included, from the SQL DuckDB recorded (#5644, #8046).

    An index is a speed-up, never data, so this cannot lose a row. Each index is rebuilt on its
    own: one that fails to come back is logged as an ERROR and its queries fall back to a scan,
    never a wrong answer. A unique index is stale after a replay like the others (measured on 1.5.6: an UPDATE or
    DELETE through it is a FATAL, and a duplicate key is accepted); if recreating it fails because the table holds
    duplicates, it stays off and says so -- no row is merged or dropped. Returns (rebuilt, failed).
    """
    indexes = conn.execute(
        "SELECT index_name, sql FROM duckdb_indexes() "
        "WHERE database_name = current_database() AND NOT is_primary "
        "AND sql IS NOT NULL"
    ).fetchall()
    rebuilt = failed = 0
    for name, sql in indexes:
        try:
            conn.execute(f'DROP INDEX "{name}"')
            conn.execute(sql)
            rebuilt += 1
        except duckdb.Error as exc:
            failed += 1
            logger.error("index %s could not be rebuilt (#5644); its lookups fall back to a scan: %s", name, exc)
    return rebuilt, failed
