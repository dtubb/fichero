"""Stale test temp-dir sweeps, run at conftest import (#4228, #4434).

Kept out of conftest.py so tests can exercise the sweep helpers without re-executing conftest.py
(that re-run re-registers the app middleware and fails once the app has started)."""
from __future__ import annotations

import os

import shutil as _shutil
import tempfile as _tempfile
import pathlib as _pathlib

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

