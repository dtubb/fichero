"""#8091 (manager 2026-12-18): the daily builds wait for the build lock in line, and a loop re-exec never waits on that wait.

12-18 13:16-14:25: `builder daily-builds` sat 67 min in a blocking flock() on the build lock while checks kept taking it, and its
thread held every re-exec (the 13:55 batch never went live). Now the daily builds poll the lock with a want file
(`<lock>.daily-<pid>`, holding the wait's start) and a state file (`daily-builds.waiting`, the pid) beside the journal:
- a check's build (not a train's) yields to a daily want file older than FIRST_S, as it does to a waiting train; trains still go first;
- the loop's re-exec does not wait on a daily-builds that is only waiting: it stops it and clears the day's mark, so the next
  process starts it again (green keys are reused, so a finished step costs nothing)."""
from __future__ import annotations

import fcntl
import os
import signal
import time
from pathlib import Path

FIRST_S = 600.0  # a daily build waiting this long gets the build lock before new check builds (after trains)
POLL_S = 0.5  # under check_tool.BUILD_YIELD_S: a yielding check's gap is long enough for the daily builds to take the lock
_SINCE: dict[str, float] = {}  # lock path -> when this process's daily wait began (kept over a yield to a train)


def _state() -> Path:
    from fichero_builder import journal
    return journal.STATE / "daily-builds.waiting"


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def take(f, lp: Path, train_waiting) -> None:
    """The build lock on `f` for the daily builds: polled (never a blocking flock), the want and state files up while it waits.
    The wait's clock survives a yield to a train (`train_waiting(lp)` true when it gets the lock); it ends with a lock kept."""
    since = _SINCE.setdefault(str(lp), time.time())
    want, state = lp.with_name(f"{lp.name}.daily-{os.getpid()}"), _state()
    want.write_text(f"{since}\n")
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(f"{os.getpid()}\n")
    try:
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(POLL_S)
    except BaseException:
        _leave(lp, want, state)
        raise
    if not train_waiting(lp):  # a train waits: the caller lets go, and the place in line (want file, clock) stays meanwhile
        _leave(lp, want, state)


def _leave(lp: Path, want: Path, state: Path) -> None:
    want.unlink(missing_ok=True)
    state.unlink(missing_ok=True)
    _SINCE.pop(str(lp), None)


def due(lp: Path, now: float | None = None) -> bool:
    """A live daily-builds process has waited for `lp` at least FIRST_S: a check's build lets it go first."""
    now = time.time() if now is None else now
    for w in lp.parent.glob(lp.name + ".daily-*"):
        try:
            if not _alive(int(w.name.rsplit(".daily-", 1)[1])):
                w.unlink(missing_ok=True)
            elif now - float(w.read_text().strip()) >= FIRST_S:
                return True
        except (ValueError, OSError):
            continue
    return False


def waiting_pid() -> int:
    """The pid of a live daily-builds process that is waiting for the build lock now (building or none: 0)."""
    try:
        pid = int(_state().read_text().strip())
    except (OSError, ValueError):
        return 0
    return pid if _alive(pid) else 0


def holds(t) -> bool:
    """A BUILDS thread holds a re-exec while alive, except a daily-builds thread whose verb is only waiting for the lock."""
    return t.is_alive() and not (getattr(t, "name", "") == "daily-builds" and waiting_pid())


def exec_self(argv: list[str], daily_mark: Path) -> None:
    """The loop's re-exec: a daily-builds verb still waiting for the lock is stopped and the day's mark cleared (it starts again
    in the new process), then the process execs itself."""
    if pid := waiting_pid():
        from fichero_builder import journal
        journal.append("daily-builds", state="cut", pid=pid, detail="the loop re-execs: the daily builds were only waiting for the build lock; they start again")
        _state().unlink(missing_ok=True)
        daily_mark.unlink(missing_ok=True)
        os.kill(pid, signal.SIGTERM)  # last before the exec: the old thread has no time to call the cut verb a failure
    os.execv(argv[0], argv)


SPENT = ("Build/Intermediates.noindex", "Index.noindex")  # what a daily build leaves that only a next incremental build would read


def drop_derived(cfg, names) -> int:
    """After the daily builds (manager 12-18: ~7 GB a day of iOS DerivedData on a disk near its floor): each one's own derived dir on
    the build remote keeps its Products (the builds the owner uses) and SourcePackages, and loses its intermediates and index.
    The MB freed (0 when the remote could not be reached); the next daily build compiles those again."""
    from fichero_builder import check_tool
    host, _, base = cfg.build_remote.partition(":")
    dirs = [f"derived-{n}/{s}" for n in names if n not in check_tool.SHARED_DERIVED for s in SPENT]
    if not host or host == "local" or not dirs:
        return 0
    q = " ".join(f"'{d}'" for d in dirs)
    r = check_tool._ssh(host, f"cd {check_tool._remote_arg(base or '.')} && du -sk {q} 2>/dev/null | awk '{{s+=$1}} END {{print s+0}}'; rm -rf {q}", 600)
    try:
        return int(r.stdout.decode().split()[0]) // 1024 if r.returncode == 0 else 0
    except (IndexError, ValueError):
        return 0
