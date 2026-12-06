"""
Shared pytest fixtures for all tests.

Provides fixtures for package documents testing with proper isolation.
"""

import asyncio
import faulthandler
import inspect
import os
import sys
from pathlib import Path

import pytest
from unittest.mock import MagicMock

# Eager, deliberate, TEST-ONLY (moved here from llm/__init__ 2026-09-04):
# bind the openai SDK's class hierarchy to the REAL httpx classes before any
# suite can monkeypatch `httpx.AsyncClient`. openai._base_client defines
# `DefaultAsyncHttpxClient(httpx.AsyncClient)` at FIRST import — import it
# while a fake is patched in and the fake becomes a permanent base class:
# every later default-client ChatOpenAI construction dies with "Invalid
# `http_client` argument …" for the rest of the process (reproduced
# 2026-09-03: gate-only Stage 1 chunk failures in extract_all). Production
# boot must NOT pay this import — httpx off the boot path is #3985, guarded
# by test_lazy_engine_imports — but under pytest the patchers exist, so the
# defense lives where the threat does.
import openai  # noqa: F401  (side effect: freeze real httpx base classes)

# #5187: no test spawns the engine with the maintainer's real HOME -- every subprocess.Popen of
# uvicorn/fichero_server is checked for a HOME inside a temp dir (tests/_engine_home_guard.py).
from tests import _exit_after_torch  # noqa: E402
from tests._engine_home_guard import install as _install_engine_home_guard  # noqa: E402

_install_engine_home_guard()

# #4227 split fichero-cli/ and fichero-mcp/ out of the server package. Their
# tests still live in this tree, and every gate sets only
# PYTHONPATH=fichero-server/src — add the sibling products' src dirs here so
# one seam (this conftest) covers all pytest invocations.
_REPO_ROOT = Path(__file__).resolve().parents[2]
for _sibling in ("fichero-cli/src", "fichero-mcp/src"):
    _sibling_path = str(_REPO_ROOT / _sibling)
    if _sibling_path not in sys.path:
        sys.path.insert(0, _sibling_path)

# #4487 gave every guardrail script `from _check_floor import ...`, which
# resolves only with scripts/ on sys.path. Contract tests spec-load those
# scripts in place, and whether that import worked depended on COLLECTION
# ORDER (a unit test module happening to add the path first) — contracts
# alone failed at collection while unit+contracts passed. One seam here,
# APPENDED so nothing in scripts/ can shadow a real package.
_scripts_path = str(_REPO_ROOT / "scripts")
if _scripts_path not in sys.path:
    sys.path.append(_scripts_path)

from fastapi.testclient import TestClient  # noqa: E402 -- after the test environment is set

# Keep existing route-heavy tests running against the broader dev API surface.
os.environ.setdefault("FICHERO_FEATURE_TIER", "dev")
os.environ.setdefault("FICHERO_DEV_WORKERS", "1")  # worker_process.start refuses without it
# Tests assume a clean library by default — disable automatic preset seeding
# so assertions like "GET /workflows returns []" keep working.
os.environ.setdefault("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
# Likewise the Sources folder a library OPEN makes (#5413): fixtures that assert on an empty
# root keep working. Only the open is skipped -- an import naming no folder still makes and
# lands in Sources. The rule's own tests (test_sources_folder.py, test_library_bootstrap.py)
# switch the open back on.
os.environ.setdefault("FICHERO_SKIP_SOURCES_FOLDER", "1")


# No background embed threads out of db_manager.get_database — a re-opened
# test package with pending rows would otherwise embed during the test.
os.environ.setdefault("FICHERO_SKIP_DERIVATIVE_RESUME", "1")
# Nor a real-memory read before a local model process starts (#5221): fake sidecars load nothing.
os.environ.setdefault("FICHERO_SKIP_MLX_MEMORY_GUARD", "1")
# Nor a whole-project conversion thread (#5222): a test that wants one starts it itself.
os.environ.setdefault("FICHERO_SKIP_PROJECT_CONVERSION", "1")
# Tests that fake `TextEmbedding` patch it in this process; the embedder-process tests clear this (#5847).
os.environ.setdefault("FICHERO_EMBED_IN_PROCESS", "1")
# Tests that fake Apple Vision patch it in this process; the worker tests clear this (#5392).
os.environ.setdefault("FICHERO_APPLE_VISION_IN_PROCESS", "1")
# Nor heavy jobs held by the Mac's own state (#5358): the machine running the tests is often in
# use or on battery, and every queued model job would wait. tests/unit/jobs turns it on and fakes
# the signals.
os.environ.setdefault("FICHERO_JOB_THROTTLE", "0")
# The engine's loop watcher must not re-arm faulthandler's one process-wide dump timer, which the suite arms for a hung part.
os.environ.setdefault("FICHERO_LOOP_DUMP", "0")
# Nor jobs run at background QoS: on a busy machine (a build beside the suite) a background thread is
# starved to many times its time, and a test waiting on a job's file times out. The QoS a kind
# declares is pinned by tests/unit/core/test_background_compute.py, which turns this back on.
os.environ.setdefault("FICHERO_JOB_QOS", "0")
# A test that DOES start a conversion wants it now, not after the launch settle (#5228).
os.environ.setdefault("FICHERO_CONVERSION_START_DELAY_SECONDS", "0")
# #742 added shared-secret auth + a loopback check. FastAPI's TestClient
# uses host "testclient" (not 127.0.0.1) and doesn't carry the Authorization
# header tests aren't aware of. Disable auth entirely for the test app —
# every prior route test predates the auth feature and asserts on
# response shape, not auth.
os.environ.setdefault("FICHERO_DISABLE_AUTH", "1")
# Local CI may run with a fastembed build whose Python TextEmbedding catalog
# does not include the production default BAAI/bge-m3 yet. Real-model tests use
# the prior supported model unless a verifier explicitly overrides it.
os.environ.setdefault("FICHERO_EMBED_MODEL", "intfloat/multilingual-e5-large")
# #5188: tests never fetch a model. FastEmbed reads HF_HUB_OFFLINE as local-files-only (Hugging
# Face AND its fallback download), so an uncached model fails to load and embedding is skipped
# with a logged reason; a cached one still loads. Engines spawned by fixtures inherit it.
os.environ.setdefault("HF_HUB_OFFLINE", "1")
# #2235: fail loudly if any unregistered type crosses the LangGraph msgpack
# boundary (today just warns; future versions will hard-block).
os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")

# Tests that create bare TestClient(app) (e.g. test_api_providers.py:16,
# test_providers.py's per-class fixtures) bypass the conftest `client` /
# `app_db` fixtures and hit `settings.app_db_path` directly — which is
# ~/Library/Application Support/com.fichero.fichero/app.duckdb in prod
# and fights the running uvicorn for the exclusive duckdb lock. Override
# `FICHERO_BASE_PATH` (consumed by pydantic-settings env_prefix="FICHERO_")
# so app_db_path resolves under a per-process tmp dir.
import atexit as _atexit  # noqa: E402 -- after the test environment is set
import shutil as _shutil  # noqa: E402 -- after the test environment is set
import tempfile as _tempfile  # noqa: E402 -- after the test environment is set
import pathlib as _pathlib  # noqa: E402 -- after the test environment is set
from urllib.parse import quote  # noqa: E402 -- after the test environment is set

_TEST_BASE_PREFIX = "fichero-tests-"


def _pid_is_alive(pid: int) -> bool:
    """True when a process with this pid exists.

    PID reuse can make a dead run's directory look live, so this errs toward
    "alive" — under-cleaning is safe, deleting a running suite's database is
    not.
    """
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # exists, owned by someone else
    except OSError:
        return True
    return True


def _sweep_abandoned_test_base_paths() -> int:
    """Remove base dirs left by runs whose process is gone (#4228).

    Each run creates ``fichero-tests-<pid>-*`` and, until this, never removed
    it. Four days of runs had accumulated 705 directories and 3.5 GB, which
    exhausted the disk and produced ~45 SETUP errors in a full suite — fixtures
    failing before any test body ran. Re-running to diagnose the instability
    consumed more disk and made the next run likelier to die.

    The finalizer below handles a normal exit, but EVERY failed run that day
    ended in a kill, where no finalizer fires. So the durable half is this
    sweep: on startup, remove directories whose owning pid no longer exists.
    A live run's directory is never touched — its pid is alive by definition.
    """
    removed = 0
    tmp_root = _pathlib.Path(_tempfile.gettempdir())
    for entry in tmp_root.glob(f"{_TEST_BASE_PREFIX}*"):
        if not entry.is_dir():
            continue
        suffix = entry.name[len(_TEST_BASE_PREFIX) :]
        pid_text = suffix.split("-", 1)[0]
        if not pid_text.isdigit():
            continue
        pid = int(pid_text)
        if pid == os.getpid() or _pid_is_alive(pid):
            continue
        _shutil.rmtree(entry, ignore_errors=True)
        removed += 1
    return removed


def _pytest_basetemp_roots() -> list[_pathlib.Path]:
    """EVERY place pytest may keep its numbered basetemps (``pytest-of-<user>``).

    There are TWO, and which one a run uses depends on how it was launched
    (#4434, observed 2026-08-02): pytest derives its basetemp from
    ``tempfile.gettempdir()``, which honours ``$TMPDIR`` when exported (macOS
    login shells: ``/var/folders/.../T/``) and falls back to ``/tmp`` when not
    (some spawned/managed contexts). A sweeper that checks only the location
    the CURRENT process resolves to cleans one tree while the other
    accumulates untouched — 6.4 GB sat in ``/private/tmp`` while
    ``$TMPDIR``'s tree was empty, and during the gate it was the inverse.
    Two locations, one sweeper, nothing forcing them to agree.

    Sweeping both is chosen over forcing a single ``TMPDIR``: forcing means
    editing every launch path (gate, bare pytest, Xcode-spawned, subagents)
    and any missed one silently recreates the blindness; this is one function.
    """
    import getpass

    try:
        user = getpass.getuser()
    except Exception:  # no passwd entry (some CI sandboxes)
        user = os.environ.get("USER", "unknown")
    roots: list[_pathlib.Path] = []
    seen: set[_pathlib.Path] = set()
    for candidate in (_pathlib.Path(_tempfile.gettempdir()), _pathlib.Path("/tmp")):
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if resolved in seen:
            continue  # TMPDIR unset → gettempdir() IS /tmp; sweep it once
        seen.add(resolved)
        roots.append(resolved / f"pytest-of-{user}")
    return roots


def _safe_mtime(path: _pathlib.Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _sweep_abandoned_pytest_basetemps(
    root: _pathlib.Path | None = None,
    *,
    keep_lockless: int = 1,
    min_lockless_age_s: float = 60.0,
) -> int:
    """Remove leaked pytest basetemps (``pytest-of-<user>/pytest-N``) (#4434).

    This is the OTHER temp tree — the #4228 sweep above covers only
    ``fichero-tests-<pid>-*``. The 77 GB that filled the disk on 2026-07-30
    was nineteen ~4 GB ``pytest-N`` run directories (seeded libraries, DuckDB
    files, vectors) created by ``tmp_path``/``tmp_path_factory``, which this
    conftest never swept and pytest's own retention could not save:

    * A KILLED run (the gate watchdog escalates to SIGKILL after 1s) never
      reaches session cleanup, so its dir survives WITH its ``.lock``, and
      pytest's collector ignores locked dirs for a further hour — an intensive
      session accumulates them faster than they age out.
    * A FINISHED run removes its lock but the dir is retained by count.

    Policy (Daniel, #4434): a passing run leaves nothing, a failing run may
    keep ONE (most recent), a killed run cannot leak. Enforced here as:

    * ``.lock`` naming a LIVE pid → never touched (a concurrent lane's run).
    * ``.lock`` naming a dead pid → removed NOW (killed run cannot leak).
    * lockless (finished) → newest ``keep_lockless`` kept, older removed
      (``tmp_path_retention_count=1`` bounds what pytest itself retains; the
      retention POLICY stays "all" — see pyproject.toml for why "failed"
      breaks path-keyed caches via tmp-dir name reuse).
    * lockless dirs younger than ``min_lockless_age_s`` are skipped: pytest
      creates the dir a moment before writing its lock, and a starting
      concurrent run must not lose that race.
    """
    if root is None:
        # Sweep BOTH possible locations — see _pytest_basetemp_roots.
        return sum(
            _sweep_abandoned_pytest_basetemps(
                r,
                keep_lockless=keep_lockless,
                min_lockless_age_s=min_lockless_age_s,
            )
            for r in _pytest_basetemp_roots()
        )
    removed = 0
    base = root
    if not base.is_dir():
        return 0
    import time as _time

    now = _time.time()
    lockless: list[_pathlib.Path] = []
    for entry in base.glob("pytest-*"):
        if entry.is_symlink() or not entry.is_dir():
            continue  # the 'current' convenience symlink, stray files
        lock = entry / ".lock"
        if lock.exists():
            try:
                pid = int(lock.read_text().strip() or "0")
            except (OSError, ValueError):
                pid = 0
            if pid and (pid == os.getpid() or _pid_is_alive(pid)):
                continue  # live run — deleting it is the one outcome worse than leaking
            _shutil.rmtree(entry, ignore_errors=True)
            removed += 1
        elif now - _safe_mtime(entry) >= min_lockless_age_s:
            lockless.append(entry)
    lockless.sort(key=_safe_mtime, reverse=True)
    for entry in lockless[keep_lockless:]:
        _shutil.rmtree(entry, ignore_errors=True)
        removed += 1
    return removed


def reclaim_tmp_path_contents(path: _pathlib.Path) -> None:
    """Empty every child of ``path`` without removing ``path`` itself (#4434).

    The two sweeps above stop DEAD runs from accumulating. They do nothing
    for a single LIVE session: a suite whose tests each seed a full library
    (images, DuckDB, LanceDB vectors) under their own ``tmp_path`` holds
    EVERY passed test's copy simultaneously until session end, because
    nothing in pytest's own retention machinery frees a passing test's
    directory mid-run — ``tmp_path_retention_count``/``_policy`` only prune
    OLD SESSIONS' basetemps. Observed 2026-08-01: 26 minutes into the perf
    suite, 14 GB held by tests that had already passed.

    ``tmp_path_retention_policy="failed"`` looks like the fix and ISN'T:
    pytest's own ``tmp_path`` fixture teardown (``_pytest/tmpdir.py``) does
    exactly a directory ``rmtree`` under that policy, and
    ``make_numbered_dir`` (``_pytest/pathlib.py``) computes the next numbered
    suffix by scanning the basetemp with ``os.scandir`` — so removing a
    numbered directory ENTIRELY frees its number for reuse. A later test
    whose node id truncates to the same 30-character prefix (`_mk_tmp`'s
    ``name[:30]``) is then handed the SAME absolute path, and every
    path-keyed process cache (``db_manager``, ``get_activity_tracker``)
    serves a stale handle to a database that no longer exists — the exact
    "Table workflow_runs does not exist" incident in ``e767147e5``.

    This reclaims the disk WITHOUT that trap: it empties the directory's
    CONTENTS and leaves the (now-empty) directory itself in place.
    ``find_prefixed`` (the function ``make_numbered_dir`` uses to find
    "existing" numbers) lists whatever still EXISTS via ``os.scandir`` —
    an empty stub with the same name keeps its numbered slot, so it can
    never be handed to a later test. Verified synthetically against
    pytest's own ``TempPathFactory`` in
    ``tests/unit/test_perf_disk_reclaim.py`` (a full ``rmtree`` of the
    directory DOES reuse the number; emptying contents does NOT).

    Caller is responsible for calling this only after every fixture holding
    an open connection into ``path`` has already closed it — this function
    does not know what created the files it is deleting.

    Best-effort, like the two sweeps above and like pytest's own ``rmtree``
    in ``_pytest/tmpdir.py``: a leaked file handle or a permissions quirk on
    one child must not abort reclaiming the rest of a multi-GB seeded
    library, and must never be allowed to fail a passing test at teardown.
    """
    for child in path.iterdir():
        if child.is_dir():
            _shutil.rmtree(child, ignore_errors=True)
        else:
            try:
                child.unlink(missing_ok=True)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Per-test tmp_path reclaim, ALL suites (#4434)
# ---------------------------------------------------------------------------
# The measurement (2026-08-02, issue #4434): one unit+contracts run held
# 15.8 GB across 3,847 tmp_path dirs, largest 22 MB — 96% of the mass in
# ~3,000 dirs of 1-10 MB each. Not whales; every seeded-library test, held
# simultaneously until session end. The reclaim mechanism existed and worked,
# but was wired only into perf/conftest.py — a bound that runs on one branch
# of the suite while reading as if it covers the whole (the #4485 shape).
#
# Policy: reclaim a PASSED test's tmp_path at teardown; RETAIN a failed
# test's (that is the data you want) — but bounded: retention is capped in
# BYTES, first-retained kept, and once the cap is hit further failures are
# reclaimed LOUDLY (listed in the terminal summary). An unbounded "keep
# failures" is the same leak wearing a better justification: 500 failures
# x 10 MB is 5 GB, and a bad day produces exactly that.

# 1 GiB ≈ 45+ retained failures at the observed 22 MB max. Env-overridable so
# the bound-holds test can exercise the cap path with kilobytes, not gigabytes.
_RETAIN_FAILED_TMP_BYTES_CAP = int(
    os.environ.get("FICHERO_TMP_RETAIN_CAP_BYTES", str(1 * 1024**3))
)
_retained_failed_tmp: list[tuple[str, str, int]] = []  # (nodeid, path, bytes)
_overcap_reclaimed_tmp: list[str] = []


def _dir_bytes(path: _pathlib.Path) -> int:
    total = 0
    try:
        for p in path.rglob("*"):
            try:
                if p.is_file() and not p.is_symlink():
                    total += p.stat().st_size
            except OSError:
                continue
    except OSError:
        pass
    return total


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):  # noqa: ARG001
    outcome = yield
    report = outcome.get_result()
    if report.failed:
        item._fichero_tmp_retain = True  # any phase failing marks the test


#: How long a job thread a test started may take to end after its teardown (#5503).
_JOB_THREAD_GRACE_SECONDS = 2.0
#: How long one still inside a job may take to finish it.
_JOB_FINISH_SECONDS = 180.0


def _job_threads() -> set:
    import threading

    return {t for t in threading.enumerate() if t.name.startswith("fichero-jobs")}


def _lane_libraries() -> set[str]:
    """Every library some job lane is still looking at (its key)."""
    from fichero_server.execution import jobs

    keys: set[str] = set()
    for scheduler in list(jobs._SCHEDULERS):
        with scheduler._lock:  # the lock `wake` and `stop` change a lane's libraries under
            for lane in scheduler.lanes.values():
                keys |= lane.libraries
    return keys


def _running_a_job(thread) -> bool:
    from fichero_server.execution import jobs

    return any(lane.running and thread in lane.threads
               for scheduler in list(jobs._SCHEDULERS) for lane in scheduler.lanes.values())


#: Which test made what is still around at the session's end (#6238): every Database opened and not closed, and every
#: thread born during a test, by the test's node id.
_test_now: str | None = None
_databases_open: "dict" = {}
_threads_born: "dict" = {}


def _track_databases() -> None:
    """Every `Database` opened from here on is remembered, by the test that opened it, until it is closed."""
    import weakref

    from fichero_server.db import Database

    global _databases_open
    _databases_open = weakref.WeakKeyDictionary()
    init, close = Database.__init__, Database.close

    def tracked_init(self, *args, **kwargs):
        init(self, *args, **kwargs)
        _databases_open[self] = _test_now or "(outside a test)"

    def tracked_close(self):
        _databases_open.pop(self, None)
        close(self)

    Database.__init__, Database.close = tracked_init, tracked_close


def _left_running() -> tuple[list[str], list[str]]:
    """(the Databases still open, the job threads and non-daemon threads still alive), each naming the test that made
    it. A Database nothing refers to any more is closed by the collector, so it is not a leak."""
    import gc
    import threading

    gc.collect()
    databases = sorted(f"{test}: {db.path}" for db, test in list(_databases_open.items()))
    threads = sorted(f"{_threads_born.get(t, '(outside a test)')}: {t.name}" for t in threading.enumerate()
                     if t is not threading.main_thread() and (not t.daemon or t.name.startswith("fichero-jobs")))
    return databases, threads


def _report_left_running(terminalreporter) -> None:
    """What the tests left open or running, named (#6238): a wide run deadlocked on the Databases and lane threads
    tests made and never closed or stopped."""
    databases, threads = _left_running()
    if not databases and not threads:
        return
    terminalreporter.write_sep("=", "LEFT OPEN BY TESTS (#6238)", yellow=True)
    for what, lines in (("Database(s) still open", databases), ("thread(s) still running", threads)):
        if lines:
            terminalreporter.write_line(f"{len(lines)} {what}:")
            for line in lines:
                terminalreporter.write_line(f"  {line}")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item):
    import threading

    global _test_now
    _test_now = item.nodeid
    item._fichero_threads_before = set(threading.enumerate())
    item._fichero_job_threads_before = _job_threads()
    item._fichero_lane_libraries_before = _lane_libraries()
    return (yield)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item, nextitem):  # noqa: ARG001
    """No job thread outlives the test that started it (#5503).

    WHY: a full suite on an 8 GB Mac hung at 600% CPU with 210 `fichero-jobs-database` threads
    still polling -- each started by a test whose library had closed. Here, after every fixture of
    the test is torn down, a job thread born during it gets a short grace to end; one still alive
    fails the test's teardown, named, so the leak is fixed where it starts (close the library, or
    stop the scheduler the test made) instead of piling up. Costs one thread listing per test."""
    result = yield
    import threading
    import time

    global _test_now
    _test_now = None
    for thread in set(threading.enumerate()) - getattr(item, "_fichero_threads_before", set()):
        _threads_born.setdefault(thread, item.nodeid)
    before = getattr(item, "_fichero_job_threads_before", set())
    born = _job_threads() - before
    deadline = time.monotonic() + _JOB_THREAD_GRACE_SECONDS
    for thread in born:
        thread.join(max(0.0, deadline - time.monotonic()))
    # A thread still inside a job (an embedding the test's import queued) ends when that job does:
    # closing waits for it only briefly, by design. Wait it out here, so it does not run on beside
    # the next test, and fail only if it does not end.
    mid_job = [t for t in born if t.is_alive() and _running_a_job(t)]
    deadline = time.monotonic() + _JOB_FINISH_SECONDS
    for thread in mid_job:
        thread.join(max(0.0, deadline - time.monotonic()))
    alive = [t for t in born if t.is_alive()]
    if alive:
        import traceback

        frames = sys._current_frames()
        where = "\n".join(f"{t.name}:\n{''.join(traceback.format_stack(frames[t.ident])[-4:])}"
                          for t in alive if t.ident in frames)
        # The leak fails THIS test, and only this one (#5607): forget the libraries it left the
        # lanes looking at, so its threads end here instead of polling on beside the next tests
        # (a thread reading the app database while the next test's fixture seeds it is the
        # "Catalog write-write conflict" a later, innocent test errored with).
        from fichero_server.execution import jobs

        left_open = sorted(_lane_libraries() - getattr(item, "_fichero_lane_libraries_before", set()))
        for key in left_open:
            jobs.stop(key)
        pytest.fail(f"{item.nodeid} left {len(alive)} job thread(s) running after teardown: "
                    f"{', '.join(sorted(t.name for t in alive))} -- close its library "
                    f"(db_manager.close_database/close_all) or stop the scheduler it made; "
                    f"libraries left open: {left_open}\n{where}",
                    pytrace=False)
    return result


@pytest.fixture(autouse=True)
def _no_real_state_touched():
    """Fail the test that reached the maintainer's real Fichero state (#5530).

    The guard already refused the open or write at the call; this catches the test whose code
    swallowed that refusal (an `except Exception` that logs and carries on) so it still fails,
    named. Autouse and first-instantiated, so it is torn down after the test's other fixtures and
    sees their teardown writes too. Each message names the test that was running at the call."""
    from tests._real_state_guard import drain

    yield
    touched = drain()
    if touched:
        pytest.fail("touched the real Fichero state:\n" + "\n".join(touched), pytrace=False)


@pytest.fixture(autouse=True)
def _reclaim_tmp_path_after_test(request, tmp_path):
    """Reclaim tmp_path on pass, retain (bounded) on failure — every suite.

    Requesting only ``tmp_path`` keeps this autouse fixture's setup EARLY
    relative to the test's own fixtures, so per pytest's LIFO teardown order
    it runs LAST — after ``test_package``'s ``db_manager.close_all()`` and
    ``app_db``'s ``db.close()`` have released every connection into this
    directory (same technique, same reason as perf/conftest.py's fixture,
    which keeps its own unconditional reclaim: multi-GB perf dirs are never
    worth retaining).

    Contents are EMPTIED, never the directory removed — see
    ``reclaim_tmp_path_contents`` for the numbered-dir path-reuse trap.
    """
    yield
    if getattr(request.node, "_fichero_tmp_retain", False):
        size = _dir_bytes(tmp_path)
        held = sum(b for _, _, b in _retained_failed_tmp)
        if held + size <= _RETAIN_FAILED_TMP_BYTES_CAP:
            _retained_failed_tmp.append((request.node.nodeid, str(tmp_path), size))
            return
        # Cap hit: reclaim anyway, but never silently — the summary names it.
        _overcap_reclaimed_tmp.append(
            f"{request.node.nodeid} ({size / 1e6:.1f} MB)"
        )
    reclaim_tmp_path_contents(tmp_path)


def _make_test_base_path() -> _pathlib.Path:
    """Create a per-process base path for test-only app storage.

    Concurrent verifier runs must never point at the same DuckDB path,
    or they can deadlock on the exclusive database lock.
    """

    return _pathlib.Path(
        _tempfile.mkdtemp(prefix=f"{_TEST_BASE_PREFIX}{os.getpid()}-")
    )


_sweep_abandoned_test_base_paths()
_sweep_abandoned_pytest_basetemps()
_test_base = _make_test_base_path()
if os.environ.get("PYTEST_XDIST_WORKER"):
    # runner-cores (owner 2026-12-03): pytest-xdist workers inherit ONE base path from the run (the harness's, or the controller's);
    # each worker takes its own, so no two processes ever share app.duckdb and its exclusive lock
    os.environ["FICHERO_BASE_PATH"] = str(_test_base)
else:
    os.environ.setdefault("FICHERO_BASE_PATH", str(_test_base))
# Normal-exit cleanup. Cannot fire on SIGKILL, which is why the startup sweep
# above exists as the durable half rather than the belt-and-braces one.
_atexit.register(_shutil.rmtree, _test_base, True)
# #5530: every engine-owned path (global.fichero, app.duckdb, the model stores, job dirs) derives
# from FICHERO_BASE_PATH, so the model stores are temp too -- never inherit a harness's override.
os.environ.pop("FICHERO_MODEL_STORE_ROOT", None)
# The bootstrap token files too: `.api-key` and the sandboxed app's container copy are not under the
# base (the app reads them where it always has), and `_ensure_bootstrap_token_written` rewrote the
# RUNNING app's container `.api-key` from a security test (found by the guard below, #5530). Set,
# not setdefault: a dev shell's own token dir is exactly what a test must not write.
os.environ["FICHERO_TOKEN_DIR"] = str(_pathlib.Path(os.environ["FICHERO_BASE_PATH"]) / "tokens")
# The repo's sample files are imported in place by many tests. On the Macs the checkout is under ~/code, an import root;
# on a Linux runner (/home/runner/work, GitHub run 45685569900) or a Mac whose checkout is on another disk it is not, and
# every such import was refused. The corpus is named as one more configured root, beside any the shell already set.
_SAMPLE_ROOT = str(_pathlib.Path(__file__).resolve().parents[2] / "test-fixtures")
os.environ["FICHERO_LIBRARY_ALLOWED_ROOTS"] = os.pathsep.join(
    p for p in (os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", "").strip(), _SAMPLE_ROOT) if p
)
# ...and a test that still reaches the maintainer's real Fichero state fails, named, before
# it touches anything. The one read allowed is the pinned embedding model (see the helper).
from tests._real_state_guard import (  # noqa: E402
    install as _install_real_state_guard,
    share_real_embedding_cache as _share_real_embedding_cache,
)

_share_real_embedding_cache(_pathlib.Path(os.environ["FICHERO_BASE_PATH"]) / "models")
_install_real_state_guard()

from fichero_server.api.main import app  # noqa: E402

# Tests never read Zenodo. A full run's find-models job (queued by a test asking for the online search)
# fetched the live listing into the session's model store, and later tests saw readers that exist only
# online (M4, 2026-10-10). A test that wants a listing records one (`discovery._harvest`).
import fichero_server.llm.kraken_runtime as _kraken_runtime  # noqa: E402


def _no_zenodo_in_tests() -> dict:
    raise RuntimeError("tests never read Zenodo's model listing; record one with discovery._harvest")


_kraken_runtime.repository_listing = _no_zenodo_in_tests

# Nor HTR-United's catalogue (#5571): a test that wants one records it (`htr_united._harvest`).
import fichero_server.recipes.htr_united as _htr_united  # noqa: E402


def _no_htr_united_in_tests() -> dict:
    raise OSError("tests never read HTR-United's catalogue; record one with htr_united._harvest")


_htr_united._harvest = _no_htr_united_in_tests

# Nor the upstream price list (#6108): the engine refreshes its model registry from litellm on a background thread, so a
# test's prices and retired models depended on the network and on whether that thread had finished (it took Gemini out of
# test_bakeoff_cloud_models_5718 in one gate run, not the next). Every test reads the vendored snapshot; a test of the
# refresh sets `_REFRESH_STARTED` back itself (test_registry_refresh_nonblocking).
import fichero_server.llm.model_types as _model_types  # noqa: E402

_model_types._REFRESH_STARTED = True
_loading_price_table = _model_types._price_table


def _price_table_not_from_the_real_cache():
    """Loading the price table reads the cache under the state folder: when that is the person's real one the file is whatever
    the engine last refreshed from upstream, so the test fails there, naming the cause. Point FICHERO_BASE_PATH at a temp
    folder (the suite's default) to test the cache itself (#6108). Computing the path alone (state-root tests) is fine."""
    if _model_types._PRICE_TABLE is None:
        from fichero_server.db.paths import default_server_state_dir

        path, real = _model_types._cached_registry_path().resolve(), default_server_state_dir().resolve()
        if real == path.parent or real in path.parents:
            raise AssertionError(f"this test would read the live model-registry cache {path}; tests read the vendored "
                                 "snapshot (set FICHERO_BASE_PATH to a temp folder) (#6108)")
    return _loading_price_table()


_model_types._price_table = _price_table_not_from_the_real_cache
# The library dependencies the routes were built with, taken with `app` (#5407). A test that
# reloads `fichero_server.api.main` (the multi-user and auth tests do, to re-read their env) makes
# NEW function objects that no route uses; the `client` fixture importing them at its own time
# then keyed its overrides on those, so they did nothing: the real dependency ran, and a test that
# names a library of its own got 404 -- only when a reloading test had run first.
from fichero_server.api.main import get_library_database as _route_get_library_database  # noqa: E402
from fichero_server.api.main import (  # noqa: E402
    get_library_database_for_write as _route_get_library_database_for_write,
)
from fichero_server.db import db_manager  # noqa: E402
from fichero_server.db.app import AppDatabase  # noqa: E402
from fichero_server.api.main import seed_ai_defaults as _seed_ai_defaults  # noqa: E402

# A real install always has AI defaults: the first-launch bootstrap seeds them (#5520), and a step
# with no model on it, its workflow or Settings is refused rather than given the first provider
# (#5368). So the per-process app database that bare TestClient(app) / get_app_db() open gets the
# same seed, through the same function -- opened, seeded and closed here so no connection is held
# against an engine a fixture spawns on this base path. The `app_db` fixture seeds its own.
_default_app_db = AppDatabase()
try:
    _seed_ai_defaults(_default_app_db)
finally:
    _default_app_db.close()
del _default_app_db

_deadlock_dump_armed = False


def _deadlock_dump_timeout_seconds() -> float | None:
    """Opt-in session hang dump timeout for deadlock triage (#2651)."""
    raw = os.environ.get("FICHERO_TEST_DEADLOCK_TIMEOUT", "").strip()
    if not raw:
        return None
    try:
        timeout = float(raw)
    except ValueError:
        return None
    if timeout <= 0:
        return None
    return timeout


def pytest_sessionstart(session):  # noqa: ARG001
    """Optionally arm faulthandler to dump all Python stacks on a hung suite."""
    global _deadlock_dump_armed

    _track_databases()
    if _ratchet_enabled():
        _verify_query_counting_wired()

    timeout = _deadlock_dump_timeout_seconds()
    if timeout is None:
        _deadlock_dump_armed = False
        return
    if not faulthandler.is_enabled():
        faulthandler.enable(all_threads=True)
    faulthandler.dump_traceback_later(timeout, repeat=False)
    _deadlock_dump_armed = True


# NOTE: pytest_sessionfinish is defined ONCE, far below (the perf-ratchet
# section) — it also cancels the faulthandler hang-dump alarm. A second def
# here would silently SHADOW it (module attribute, last def wins), which is
# exactly what happened until 2026-08-02: the cancel hook was dead code and
# test_pytest_sessionfinish_cancels_only_when_armed failed against the
# ratchet's def. One hook name, one def.


# NOTE: pytest_collection_modifyitems is defined ONCE, below the Apple
# probes — an earlier duplicate def silently shadowed the anyio automark
# (module attribute, last def wins), which broke every async-FIXTURE test
# (pytest_pyfunc_call covers coroutine TESTS, not their fixtures): the 20
# test_background_tasks errors on 2026-08-02. Same defect and same fix as
# pytest_sessionfinish. One hook name, one def.


# ---------------------------------------------------------------------------
# Apple Vision / Apple Intelligence skip markers (#840 follow-up)
#
# Tests marked @pytest.mark.requires_apple_vision exercise the real macOS
# Vision framework. Auto-skipped when:
#   - Not on macOS (sys.platform != "darwin")
#   - PyObjC's Quartz/Vision modules can't import
#
# Tests marked @pytest.mark.requires_apple_intelligence exercise the
# bundled fm-bridge against on-device Foundation Models. Auto-skipped when:
#   - Not on macOS
#   - fm-bridge binary isn't present
#   - fm-bridge --probe returns non-available (older OS, unsupported chip,
#     Apple Intelligence not opted-in)
# ---------------------------------------------------------------------------


def _apple_vision_available() -> bool:
    import sys
    if sys.platform != "darwin":
        return False
    try:
        import Quartz  # noqa: F401
        import Vision  # noqa: F401
    except ImportError:
        return False
    return True


def _apple_intelligence_available() -> bool:
    import sys
    import json
    import subprocess
    from pathlib import Path
    if sys.platform != "darwin":
        return False
    # Mirror the binary lookup in fichero_server.llm._apple_intelligence_chat.
    repo_root = Path(__file__).resolve().parents[2]
    candidates = [
        repo_root / "fichero-server" / "src" / "fichero_server"
        / "resources" / "bin" / "fm-bridge",
        repo_root / "fichero-server" / "bin" / "fm-bridge" / "fm-bridge",
    ]
    binary = next(
        (p for p in candidates if p.is_file() and p.stat().st_mode & 0o111),
        None,
    )
    if binary is None:
        return False
    try:
        result = subprocess.run(
            [str(binary), "--probe"],
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    if result.returncode != 0:
        return False
    try:
        payload = json.loads(result.stdout.decode())
    except json.JSONDecodeError:
        return False
    return bool(payload.get("available"))


# Compute once at collection time — both probes are deterministic for
# the duration of a test session and cheap (Vision: import-only,
# Intelligence: ~50ms subprocess).
_APPLE_VISION_OK = _apple_vision_available()
_APPLE_INTELLIGENCE_OK = _apple_intelligence_available()


def pytest_collection_modifyitems(config, items):
    """The ONE collection hook: anyio automark, Apple skips, known-spec xfails.

    These lived as THREE separate defs of this hook name; only the last one
    executed (module attribute, last def wins), so the anyio automark and the
    Apple skips were silently dead — async-fixture tests errored and nobody
    connected it to a shadowed hook. Merged 2026-08-02; do not split again.
    """
    # A `real_model` test runs a real downloaded model: left out of a run unless its marker is asked for (`-m real_model`).
    if "real_model" not in (config.getoption("markexpr") or ""):
        left_out = [item for item in items if "real_model" in item.keywords]
        if left_out:
            config.hook.pytest_deselected(items=left_out)
            items[:] = [item for item in items if item not in left_out]
    skip_vision = pytest.mark.skip(
        reason="Apple Vision unavailable (non-mac or PyObjC Vision missing)"
    )
    skip_intelligence = pytest.mark.skip(
        reason="Apple Intelligence unavailable (probe failed; needs macOS 26+ "
               "on Apple Silicon with AI opted in)"
    )
    for item in items:
        test_obj = getattr(item, "obj", None)
        if test_obj is not None and inspect.iscoroutinefunction(test_obj):
            item.add_marker(pytest.mark.anyio)
        if (mac := item.get_closest_marker("macos_only")) is not None and sys.platform != "darwin":
            # ci.python-tiers: the Linux runners skip it, saying why; the macOS job runs exactly these (`-m macos_only`)
            item.add_marker(pytest.mark.skip(reason="macOS only: " + str(mac.kwargs.get("reason") or (mac.args[0] if mac.args else "needs macOS"))))
        if "requires_apple_vision" in item.keywords and not _APPLE_VISION_OK:
            item.add_marker(skip_vision)
        if (
            "requires_apple_intelligence" in item.keywords
            and not _APPLE_INTELLIGENCE_OK
        ):
            item.add_marker(skip_intelligence)

    # Known specification failures (#4382 #4395 #4420): xfail(strict=True)
    # on the listed tests, and only those. Marking a whole module also marks
    # the tests in it that pass, and strict mode then fails those FOR
    # PASSING — so the unit is one test id. Strict is the point: when the
    # defect is fixed the test passes, this turns that into a failure, and
    # the failure says to delete the line.
    known = _known_specification_failures()
    if not known:
        return
    prefix = "fichero-server/"
    for item in items:
        nodeid = item.nodeid
        if nodeid.startswith(prefix):
            nodeid = nodeid[len(prefix):]
        # a run from a symlinked or other-volume checkout (the M4 gate dir) roots pytest elsewhere and
        # the nodeid comes out as "../../x/fichero-server::name": rebuild it from the file's own path
        if nodeid not in known:
            try:
                nodeid = f"{item.path.relative_to(_Path(__file__).resolve().parent.parent).as_posix()}::{item.nodeid.split('::', 1)[1]}"
            except (ValueError, IndexError, AttributeError):
                pass
        if nodeid in known:
            item.add_marker(
                pytest.mark.xfail(
                    strict=True,
                    reason=f"specified, not yet implemented — see {_SPEC_FAILURES_PATH.name}",
                )
            )


def pytest_pyfunc_call(pyfuncitem):
    """
    Fallback async test runner for suites using `@pytest.mark.asyncio`
    without pytest-asyncio installed.
    """
    test_obj = getattr(pyfuncitem, "obj", None)
    if test_obj is not None and inspect.iscoroutinefunction(test_obj):
        kwargs = {
            name: pyfuncitem.funcargs[name]
            for name in pyfuncitem._fixtureinfo.argnames
            if name in pyfuncitem.funcargs
        }
        asyncio.run(test_obj(**kwargs))
        return True
    return None


def _clear_engine_id_cache() -> None:
    """`synced_host.this_engine_id` is cached for an engine's life; a test that swaps the app DB must not see another test's id."""
    from fichero_server.security import synced_host

    clear = getattr(synced_host.this_engine_id, "cache_clear", None)  # a test may have swapped in a plain function
    if clear is not None:
        clear()


@pytest.fixture
def app_db(tmp_path):
    """
    Create a test app-wide database for provider storage.

    This is separate from package databases and stores app-wide providers.

    Also swaps the module-level `_app_db` singleton used by routes that
    call `get_app_db()` directly (settings.py, parts of providers.py and
    chat.py) — without this swap those routes still open the prod
    ~/Library/Application Support/com.fichero.fichero/app.duckdb and
    fight the running uvicorn for the exclusive duckdb lock.
    """
    app_db_path = tmp_path / "test_app.duckdb"
    db = AppDatabase(path=app_db_path)
    _seed_ai_defaults(db)  # what a fresh install's first launch seeds (#5520, #5368)

    import fichero_server.db.app as _app_db_module
    saved_singleton = _app_db_module._app_db
    _app_db_module._app_db = db
    _clear_engine_id_cache()  # the engine id lives in the app DB: a cached one is the previous test's (## 548)

    yield db

    # Restore the prior singleton (likely None) so test isolation is
    # preserved across the session.
    _app_db_module._app_db = saved_singleton
    _clear_engine_id_cache()
    db.close()


@pytest.fixture(scope="session", autouse=True)
def _basetemp_is_an_allowed_library_root(tmp_path_factory):
    """`test_package` libraries live under pytest's basetemp. Under /tmp or /var/folders the engine allows them; a basetemp
    elsewhere (a TMPDIR or --basetemp on another disk) made every `client` request a 403 before the route ran
    (test_editor_rotate_route_reaches_the_rotate_step, #6194). The basetemp is one more configured root, as the sample
    corpus is."""
    os.environ["FICHERO_LIBRARY_ALLOWED_ROOTS"] = os.pathsep.join(
        p for p in (os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", "").strip(), str(tmp_path_factory.getbasetemp())) if p
    )


@pytest.fixture
def test_package(tmp_path):
    """
    Create a test .fichero package with proper directory structure.

    This fixture creates a temporary package that mimics the real .fichero structure:
    - fichero.duckdb (database)
    - lance/ (vector storage)
    - storage/ (thumbnails, display images)
    - files/ (imported files for COPY mode)
    """
    # Create package directory
    package_path = tmp_path / "test.fichero"
    package_path.mkdir()

    # Create required subdirectories
    (package_path / "lance").mkdir()
    (package_path / "storage").mkdir()
    (package_path / "files").mkdir()

    # Initialize database for this package
    db_manager.get_database(package_path)

    yield package_path

    # Cleanup
    db_manager.close_all()


@pytest.fixture
def client(test_package, app_db):
    """
    Create test client with proper X-Fichero-Library-Path header.

    This client automatically includes the library path header in all requests,
    so tests can make requests without needing to manually add headers.

    Also overrides the app database dependency to use the test app_db
    and the library database dependency to use the test package db.
    """
    get_library_database = _route_get_library_database
    get_library_database_for_write = _route_get_library_database_for_write
    from fichero_server.api.routes.entity.entities import _digest_library_database
    from fichero_server.api.routes.ai.providers import get_app_database

    # Override dependencies to use test dbs
    app.dependency_overrides[get_app_database] = lambda: app_db
    app.dependency_overrides[_digest_library_database] = (
        lambda: db_manager.get_database(test_package)
    )
    app.dependency_overrides[get_library_database] = lambda: db_manager.get_database(test_package)
    app.dependency_overrides[get_library_database_for_write] = lambda: db_manager.get_database(test_package)

    # Create client with default headers
    client = TestClient(
        app,
        headers={"X-Fichero-Library-Path": quote(str(test_package), safe="/")}
    )

    yield client

    # Cleanup: remove overrides
    app.dependency_overrides.clear()


@pytest.fixture
def db(test_package):
    """
    Get the Database instance for the test package.

    Use this fixture when tests need direct database access
    (e.g., to set up test data before making API requests).
    """
    return db_manager.get_database(test_package)


@pytest.fixture
def with_material(db, tmp_path):
    """One written page in the test project: the plan is assembled and started only for a project with material
    (#5813, ruled 2026-10-19); a test about an empty project leaves this out and asserts the refusal."""
    from PIL import Image, ImageDraw

    from fichero_server.models import DocType, Document, FileType

    path = tmp_path / "material.png"
    image = Image.new("RGB", (32, 32), (250, 250, 250))
    for row in (8, 14, 20, 26):
        ImageDraw.Draw(image).line([4, row, 27, row], fill=(30, 30, 30))
    image.save(str(path), format="PNG")
    page = Document(name="material.png", doc_type=DocType.file, file_type=FileType.image, path=str(path))
    db.save(page)
    return page


@pytest.fixture
def jobs_run_by_the_test(monkeypatch):
    """The test runs its jobs itself (`jobs.KINDS[kind].run`): no job thread is woken for its library.

    Request it BEFORE any fixture that writes to the library: an import queues work (a vector, a
    derivative), and that enqueue wakes every lane, so a lane thread is already looking at the library
    when the test later queues the job it runs by hand. That thread then runs the same job beside the
    test (two runs, two verdicts for one line), a race only a loaded machine loses."""
    from fichero_server.execution import jobs

    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)


@pytest.fixture
def mock_db(monkeypatch):
    """
    Mock package database used by API route tests.

    Patches db_manager.get_database() so route dependency injection
    resolves to a controllable MagicMock instance.
    """
    mock = MagicMock()
    # `**_kw`: the global-library and New Library callers pass `create=True`
    # (#5136); the mock must accept it like the real method.
    monkeypatch.setattr(db_manager, "get_database", lambda _path, **_kw: mock)
    return mock


# =============================================================================
# fichero_server.api.main pollution guard (#4243)
# =============================================================================
# Several suites `importlib.reload(fichero_server.api.main)` with auth env flipped to
# test postures. When a restore path is missing (posture_parity), or restores
# under the WRONG env (device_pairing_e2e reloads "back" while monkeypatch's
# FICHERO_MULTIUSER=1 is still set), the process keeps an app whose middleware
# differs from the suite default — and every later TestClient 401s. 26 tests
# failed order-dependently in the full run; all green standalone.
#
# This guard notices the drift after each module and rebuilds the module under
# the suite-default env, turning silent cross-suite pollution into a bounded,
# local repair. Middleware COUNT is the signal because it is what breaks auth;
# a same-count reload is harmless churn and left alone.

_API_MAIN_BASELINE_MW: list[int] = []
_API_MAIN_AUTH_ENV = (
    "FICHERO_MULTIUSER",
    "FICHERO_TLS_SPKI_HASH",
    "FICHERO_TAILNET_URL",
)


def _restore_api_main_defaults() -> None:
    """Reload fichero_server.api.main under the suite-default auth env."""
    import importlib
    import sys

    module = sys.modules.get("fichero_server.api.main")
    if module is None:
        return
    saved = {k: os.environ.get(k) for k in ("FICHERO_DISABLE_AUTH", *_API_MAIN_AUTH_ENV)}
    os.environ["FICHERO_DISABLE_AUTH"] = "1"
    for key in _API_MAIN_AUTH_ENV:
        os.environ.pop(key, None)
    try:
        importlib.reload(module)
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@pytest.fixture(autouse=True, scope="module")
def _api_main_pollution_guard():
    yield
    import sys

    module = sys.modules.get("fichero_server.api.main")
    app = getattr(module, "app", None) if module else None
    if app is None:
        return
    count = len(getattr(app, "user_middleware", []))
    if not _API_MAIN_BASELINE_MW:
        # Lazy baseline: the first module to touch api.main under the suite
        # default env defines "healthy". ponytail: if that first module were
        # itself a polluter the baseline would be wrong — today's first is
        # integration/test_action_library (clean, mw=3).
        _API_MAIN_BASELINE_MW.append(count)
        return
    if count != _API_MAIN_BASELINE_MW[0]:
        _restore_api_main_defaults()


# ---------------------------------------------------------------------------
# Performance ratchet: every test is timed (#4439) and the run is weighed (#4440)
# ---------------------------------------------------------------------------
#
# Not a separate suite you remember to run — a property of whatever you already
# ran. Slow down a query and the tests covering it say so on the next run,
# rather than waiting for the perf leg.
#
# Time is per test. Memory is per SESSION, because peak RSS is a property of the
# process and charging it to whichever test happened to be running is a number
# that means something else entirely — see perf_ratchet.py.
#
# Off by default: opt in with FICHERO_PERF_RATCHET=1 (the gate sets it). A
# developer running one test file on a laptop with a browser open should not be
# writing bars that everyone else then has to meet.

import os as _os  # noqa: E402
import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

_sys.path.insert(0, str(_Path(__file__).resolve().parent))


def _ratchet_enabled() -> bool:
    return _os.environ.get("FICHERO_PERF_RATCHET") == "1"


def _ratchet_scope(session) -> str:
    """The identity of WHAT was run, for the session-level memory bar (#4440).

    One test file and the whole suite have genuinely different peaks. Sharing a
    bar between them means the narrow run tightens it to a number the full suite
    can never meet, and the ratchet becomes a thing people switch off. So the
    invocation's paths ARE part of the measurement's name.
    """
    root = _Path(str(session.config.rootpath))
    parts = []
    for arg in session.config.args:
        raw = _Path(str(arg).split("::")[0])
        try:
            parts.append(str(raw.resolve().relative_to(root)))
        except (ValueError, OSError):
            parts.append(raw.name or str(raw))
    return ",".join(sorted(set(parts))) or "."


def pytest_runtest_logreport(report):
    """Record the call phase of each passing test."""
    if not _ratchet_enabled() or report.when != "call" or not report.passed:
        return
    import perf_ratchet

    perf_ratchet.note_test_duration(report.nodeid, report.duration)
    perf_ratchet.note_test_memory(report.nodeid)


# ---------------------------------------------------------------------------
# Query-count ratchet: every request is counted, held EXACTLY (#4443)
# ---------------------------------------------------------------------------
#
# The same idea as the timing ratchet above, and the same opt-in
# (FICHERO_PERF_RATCHET=1) — no test names itself, any test that exercises an
# endpoint through `client`/TestClient contributes its count automatically.
#
# A rise IS the diagnosis, not a hint: a timing says "this got slower" and
# leaves you to find out why; a count says "this endpoint went from 3 queries
# to 47" — the answer, not a symptom. It is also held EXACTLY, with no
# TOLERANCE and no NOISE_FLOOR (see perf_ratchet.flush_query_session): a query
# count does not care that the machine was busy.

_QUERY_RATCHET_BLIND_EXITCODE = 4

#: Pristine reference for detecting a mocked DB layer (#4487, the 173-zero
#: incident). Route-shape tests patch ``db_manager.get_database`` (the
#: ``mock_db`` fixture) — the route runs, the query counter sees NOTHING,
#: and recording that request's 0 as the endpoint's best-ever is an absence
#: recorded as a measurement: POST /api/library acquired "best 0" and every
#: real run regressed against it. "Exercised" means the INSTRUMENT was in
#: the request's path, not merely that the route returned.
#:
#: Two traps here, both caught by this fix's own paired test before it ever
#: shipped: (1) db_manager is an INSTANCE, so ``db_manager.get_database``
#: mints a fresh bound-method object per access — ``is`` against a captured
#: bound method is ALWAYS False, disabling the ratchet the polite way.
#: (2) monkeypatch's undo restores the ORIGINAL BOUND METHOD as an
#: instance-dict shadow, so "no instance attribute" is false forever after
#: the first mock_db test. The stable identity is the underlying function:
#: a real bound method's ``__func__`` is the pristine class function (even
#: when it lives in the instance dict as a restored shadow); a mock lambda
#: or MagicMock has no matching ``__func__``.
_REAL_GET_DATABASE_FUNC = type(db_manager).get_database


def _db_layer_is_real() -> bool:
    return (
        getattr(db_manager.get_database, "__func__", None)
        is _REAL_GET_DATABASE_FUNC
    )


@app.middleware("http")
async def _count_queries_per_request(request, call_next):
    """Hold each endpoint's SQL query count to its best-ever, exactly."""
    if not _ratchet_enabled():
        return await call_next(request)

    from fichero_server.core.duckdb_session import get_query_count, reset_query_count

    reset_query_count()
    response = await call_next(request)
    # Populated by Starlette's router once the request has been matched; None
    # for a 404 with no matching route, which has nothing to ratchet.
    route = request.scope.get("route")
    if route is not None and _db_layer_is_real():
        # A request served while the DB layer is monkeypatched measured
        # nothing — write NO bar (a genuine zero through the REAL layer,
        # e.g. /api/health, still records: refusing to write 0 would be the
        # wrong fix). ponytail: this catches the one observed vector
        # (mock_db); a test that mocks a db some other way and still routes
        # real requests would need its own guard.
        import perf_ratchet

        perf_ratchet.note_query_count(
            f"queries.{request.method}.{_route_template(request.scope, route)}", get_query_count()
        )
    return response


def _route_template(scope, route) -> str:
    """The matched route's FULL template ("/api/tasks/{task_id}"), the endpoint's stable name (#5674).

    FastAPI 0.141 includes a router without copying its routes (`_IncludedRouter`): `scope["route"]` is the
    router's own APIRoute, whose `path` lacks the include prefix ("" for GET /api/tasks), so every router's
    root collapsed onto one key, "queries.GET.", and the ratchet compared unrelated endpoints. The prefixed
    template is on the request's effective route context; older FastAPI copied the routes, so `route.path`
    is already whole there."""
    effective = (scope.get("fastapi") or {}).get("effective_route_context")
    return getattr(effective, "path", None) or route.path


def _verify_query_counting_wired() -> None:
    """The counter itself must work, or "0 regressions" this session is a lie.

    A guardrail must know when it has gone blind (AGENTS.md rule 0): the
    dangerous failure isn't a missing baseline, it's a counting mechanism that
    silently stopped counting. Every request would then report 0 queries,
    every endpoint would "tighten" to 0, and the ratchet would pass forever
    while catching nothing — indistinguishable from a genuinely clean run. So
    before trusting anything this session records, prove the wrap in
    `duckdb_session.connect_utc` still counts one known query, and abort with
    a DISTINCT exit code (not the regression one) if it does not.
    """
    from fichero_server.core.duckdb_session import self_test_counting

    if self_test_counting() < 1:
        pytest.exit(
            "Query-count ratchet is BLIND: a known SELECT was not counted. "
            "The wrap in fichero_server.core.duckdb_session.connect_utc is "
            "broken — fix it before trusting any '0 regressions' from this "
            "run. This is a distinct exit code because 'I could not count' "
            "is not the same claim as 'no regression'.",
            returncode=_QUERY_RATCHET_BLIND_EXITCODE,
        )


def pytest_sessionfinish(session, exitstatus):
    """Compare everything once, tighten what improved, report what regressed.

    Also cancels the #2651 hang-dump alarm — this is the ONLY sessionfinish
    def in the module (a second one earlier in the file silently shadowed
    whichever came first; see the note beside pytest_sessionstart).
    """
    global _deadlock_dump_armed

    if _deadlock_dump_armed:
        faulthandler.cancel_dump_traceback_later()
        _deadlock_dump_armed = False

    # #5223: stop the post-ingest derivative pool and DROP its queued stages. Its workers are not
    # daemons, so the interpreter's exit joins them after every run that imported anything, and
    # they embed pages of temp libraries pytest has already deleted -- a file of folder-import
    # tests passed in 14 s and then sat at exit until killed.
    try:
        from fichero_server.importers import derivatives

        derivatives.shutdown(wait=False, cancel_pending=True)
    except Exception as exc:  # noqa: BLE001 -- a teardown courtesy; the result is already in
        print(f"derivative pool shutdown failed: {exc}")

    if not _ratchet_enabled():
        return

    # DECISION (#4434 fallout, the 173-zero incident): an INTERRUPTED run
    # writes NO bars. Every bar a partial run writes is a claim made by a
    # session that did not finish — the killed-at-34% harvest is exactly
    # what this line prevents recurring. Failing-but-completed runs still
    # write: a completed measurement is a measurement, and bars are only
    # ever written for endpoints/tests actually exercised. (A SIGKILLed run
    # never reaches this hook at all, so this covers the Ctrl-C/UI-stop
    # path that does.)
    if exitstatus == 2:  # pytest ExitCode.INTERRUPTED
        return
    import perf_ratchet

    regressions = list(perf_ratchet.flush_session())
    query_regressions = list(perf_ratchet.flush_query_session())
    mem_regressions, mem_status = perf_ratchet.flush_session_memory(
        _ratchet_scope(session)
    )
    regressions = regressions + list(mem_regressions)
    blind = mem_status.startswith("blind:")
    if not regressions and not query_regressions and not blind:
        return
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None and regressions:
        reporter.write_sep("=", "PERFORMANCE REGRESSIONS", red=True)
        for line in regressions:
            reporter.write_line(f"  {line}")
        if regressions:
            reporter.write_line("")
            reporter.write_line(
                "  Each is slower or heavier than its own best-ever result. Fichero is"
            )
            reporter.write_line(
                "  meant to get faster and lighter, so a worse run is a decision: re-run"
            )
            reporter.write_line(
                "  on a quiet machine, or raise the entry in tests/perf_baseline.json and"
            )
            reporter.write_line("  say what bought the time or the memory.")
        for line in query_regressions:
            reporter.write_line(f"  {line}")
        if query_regressions:
            reporter.write_line("")
            reporter.write_line(
                "  Each endpoint issued more SQL queries than its own best-ever run —"
            )
            reporter.write_line(
                "  held EXACTLY, since a query count does not vary with machine load."
            )
            reporter.write_line(
                "  Usually an N+1: a loop issuing one query per row instead of one total."
            )
            reporter.write_line(
                "  If accepted, raise the entry in tests/perf_baseline.json and say why."
            )
    if reporter is not None and blind:
        reporter.write_sep("=", "MEMORY RATCHET WENT BLIND", red=True)
        reporter.write_line(f"  {mem_status}")
        reporter.write_line("")
        reporter.write_line(
            "  This is NOT a pass. Nothing was measured, so nothing was checked, and"
        )
        reporter.write_line(
            "  a guardrail that cannot measure keeps printing green from the day it"
        )
        reporter.write_line("  breaks. Fix the measurement before trusting the run.")

    # Exit code 3 = "tests passed, performance did not."
    # Exit code 4 = "tests passed, and the memory ratchet could not look at all."
    # Three answers, three codes: a regression needs a fix, blindness needs the
    # instrument repaired, and neither may be mistaken for the other or for a
    # test failure.
    if exitstatus == 0:
        session.exitstatus = 3 if (regressions or query_regressions) else 4


# ---------------------------------------------------------------------------
# Known specification failures (#4382 #4395 #4420)
# ---------------------------------------------------------------------------

_SPEC_FAILURES_PATH = _Path(__file__).resolve().parent / "known_specification_failures.txt"


def pytest_configure(config):
    """Register the exit-after-torch plugin (#5903): its hooks run last, so pytest's final status is the one it exits with."""
    _exit_after_torch.register(config)


def spec_failure_issues(text: str) -> list[str]:
    """The issue numbers named by the `# ---- #NNNN (n) ----` section headers.

    Public (no underscore) so a test can reach it: this read `tok.startswith("#4")` until
    2026-09-27 and so silently dropped every issue from #5000 on. #5121's four entries were
    listed and xfailed correctly while the banner still said "Open: #4395, #4420" — a quiet
    undercount in the one banner whose whole job is to stop known-red debt going unnoticed.
    Sorted NUMERICALLY, so #5121 does not sort before #999.
    """
    numbers = {
        int(tok[1:])
        for line in text.splitlines()
        if line.startswith("# ---- ")
        for tok in line.split()
        if len(tok) > 1 and tok[0] == "#" and tok[1:].isdigit()
    }
    return [f"#{n}" for n in sorted(numbers)]


def _known_specification_failures() -> set[str]:
    if not _SPEC_FAILURES_PATH.exists():
        return set()
    return {
        line.strip()
        for line in _SPEC_FAILURES_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


# The known-specification xfail marking lives in the single
# pytest_collection_modifyitems def above the Apple probes — a third def of
# the hook here was the one that shadowed the other two (see the note there).


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """Say it out loud, every run.

    An xfail is silent by design — a dot in the output. That makes a known
    defect indistinguishable from no defect, which is the failure mode this
    project keeps hitting. So the count and its issues are printed at the end
    of EVERY run, in red, whether or not anything failed.
    """
    _report_left_running(terminalreporter)
    # #4434: retained failing tests' tmp dirs, and any dropped past the cap.
    if _retained_failed_tmp:
        held = sum(b for _, _, b in _retained_failed_tmp)
        terminalreporter.write_line(
            f"retained {len(_retained_failed_tmp)} failing tests' tmp dirs "
            f"({held / 1e6:.1f} MB, cap {_RETAIN_FAILED_TMP_BYTES_CAP / 1e9:.1f} GB, #4434):"
        )
        for nodeid, path, size in _retained_failed_tmp[:20]:
            terminalreporter.write_line(f"  {size / 1e6:8.1f} MB  {nodeid}  {path}")
        if len(_retained_failed_tmp) > 20:
            terminalreporter.write_line(
                f"  ... and {len(_retained_failed_tmp) - 20} more"
            )
    if _overcap_reclaimed_tmp:
        terminalreporter.write_sep(
            "=", "FAILING-TEST TMP RETENTION CAP HIT (#4434)", red=True
        )
        terminalreporter.write_line(
            f"  The {_RETAIN_FAILED_TMP_BYTES_CAP / 1e9:.1f} GB retention cap filled; "
            f"{len(_overcap_reclaimed_tmp)} later failures' tmp dirs were "
            "reclaimed anyway. Their artifacts are GONE — re-run those tests "
            "alone if you need the dirs. This is said out loud because "
            "silently dropping evidence is how a bound becomes a lie."
        )
        for line in _overcap_reclaimed_tmp[:20]:
            terminalreporter.write_line(f"    {line}")
        if len(_overcap_reclaimed_tmp) > 20:
            terminalreporter.write_line(
                f"    ... and {len(_overcap_reclaimed_tmp) - 20} more"
            )

    # #4434: a failing run's basetemp survives until the next run's sweep —
    # say WHERE, so nobody has to hunt /var/folders under time pressure.
    if exitstatus:
        try:
            basetemp = config._tmp_path_factory.getbasetemp()  # noqa: SLF001
        except Exception:
            basetemp = None
        if basetemp is not None:
            terminalreporter.write_line(
                f"retained failing-run temp dir (newest kept, older swept next "
                f"run, #4434): {basetemp}"
            )

    known = _known_specification_failures()
    if not known:
        return
    issues = spec_failure_issues(_SPEC_FAILURES_PATH.read_text(encoding="utf-8"))
    terminalreporter.write_sep("=", "KNOWN BROKEN, SPECIFIED, NOT FIXED", red=True)
    terminalreporter.write_line(
        f"  {len(known)} tests describe behaviour the code does not have yet."
    )
    terminalreporter.write_line(f"  Open: {', '.join(issues)}")
    terminalreporter.write_line(
        f"  Listed in tests/{_SPEC_FAILURES_PATH.name} — this is debt, not a pass."
    )


@pytest.fixture(autouse=True)
def _no_workflow_node_leaks_between_tests():
    """A sync test runs in the session's context, so a node it stamps (`set_current_node`) would be the current node of
    every later test and hang job-lane pages under its step (the 5689 lane-page polluter)."""
    from fichero_server.workflows import node_context

    token = node_context._current_node.set(None)
    yield
    node_context._current_node.reset(token)


@pytest.fixture(autouse=True)
def _no_provider_hold_leaks_between_tests():
    """A 429 test holds its provider until its Retry-After is up (`circuit_breaker._hold_provider`); a test that fakes
    `asyncio.sleep` never lets that time pass, so the hold would make every later call to the provider loop. Only when the
    module is already imported."""
    import sys

    yield
    cb = sys.modules.get("fichero_server.workflows.circuit_breaker")
    if cb is not None:
        cb._HELD_UNTIL.clear()


@pytest.fixture(autouse=True)
def _no_gentle_minute_leaks_between_tests():
    """An open that finds interrupted rows starts the gentle minute after a restart (#6216): it would hold every later test's
    lanes to one page for 60 s. Only when the module is already imported."""
    import sys

    yield
    jobs = sys.modules.get("fichero_server.execution.jobs")
    if jobs is not None:
        jobs._gentle_until = None


@pytest.fixture(autouse=True)
def _no_chat_model_kept_between_tests():
    """A chat model one test built (often a test's fake, through a patched `_build_langchain_model`) stays in llm's model
    cache under its config, and a later test with the same config is handed it: its own build spy sees nothing. The
    5368 audited-click test failed after the egress test that built one first (#6238). Emptied after each test, only
    when llm is already imported."""
    import sys

    yield
    llm = sys.modules.get("fichero_server.llm")
    if llm is None:
        return
    with llm._LANGCHAIN_MODEL_CACHE_LOCK:
        llm._LANGCHAIN_MODEL_CACHE.clear()
        llm._LANGCHAIN_MODEL_CACHE_NO_LOOP.clear()


@pytest.fixture(autouse=True)
def _no_embedder_leaks_between_tests():
    """An embedder a test loads stays in the process cache and shows up as a held model in every later test (#6129); put the
    cache back as it was. Only when the module is already imported: importing it here would load it for every test."""
    import sys

    embeddings = sys.modules.get("fichero_server.db.embeddings")
    before = dict(embeddings._EMBEDDER_CACHE) if embeddings is not None else {}
    yield
    embeddings = sys.modules.get("fichero_server.db.embeddings")
    if embeddings is None:
        return
    cache = embeddings._EMBEDDER_CACHE
    if not isinstance(cache, dict):
        return  # a test replaced it and its monkeypatch has not been undone yet: not ours to touch
    for name in [n for n in cache if n not in before and not embeddings._EMBEDDER_IN_USE.get(n)]:  # one still embedding is left, as release_idle_embedders does
        gone = cache.pop(name)
        if hasattr(gone, "close"):
            gone.close()


class _HashedTextEmbedding:
    """A stand-in for fastembed's `TextEmbedding`: the words of a text hashed into a 1,024-slot count vector, so two texts
    that share words are near each other and two that share none are not. No model is read, nothing is fetched."""

    DIM = 1024

    def embed(self, texts):
        import re
        import zlib

        for text in texts:
            vector = [0.0] * self.DIM
            for word in re.findall(r"\w+", str(text).lower()):
                vector[zlib.crc32(word.encode("utf-8")) % self.DIM] += 1.0
            if not any(vector):
                vector[0] = 1.0
            yield vector


@pytest.fixture
def hashed_text_embedder(monkeypatch):
    """The search model is `_HashedTextEmbedding` for this test: the engine loads it in place of the pinned model, which a
    test never fetches (#5188), so a test that wants real-looking neighbours gets them from shared words."""
    from fichero_server.db import embed_process, embeddings

    monkeypatch.setattr(embed_process, "load_text_embedding", lambda *_a, **_k: _HashedTextEmbedding())
    monkeypatch.setattr(embeddings, "_EMBEDDER_CACHE", {})
    embeddings.forget_load_failures()
    yield
