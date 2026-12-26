"""#8262 (test-semaphore): a machine-wide semaphore on test runs. N slots are flock files in the `.test-slots` dir of the jail workroot; a worker's
`pytest` (a wrapper this module writes to the workroot's `.bin`, first on the jail's PATH), the try's local fallback and the check's test rung hold
one slot while they run. A run that finds every slot taken waits and says so (stderr, every WAIT_SAY_S, naming the holders; `hold` also writes a
journal row). Stdlib only: the wrapper runs under the `python3` on the jail's PATH (the loop's own interpreter, often under the owner's home, is not runnable by the jail user), and runs this file as a script in the jail, where the package is not importable.
`python pytest_slots.py run <dir> <n> -- cmd...`"""
from __future__ import annotations

import contextlib
import fcntl
import os
import stat
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path

SWIFT_GATE = "swift-launch"  # flock file in the slots dir: held exclusively while a Swift test host launches here, no new test slot is given meanwhile
WAIT_SAY_S = 30.0
POLL_S = 1.0
OWNER_WAIT_S = 600.0  # the owner's own check rung waits this long for a slot, then runs without one (a jailed holder cannot hang the ladder)
_installed: set[tuple[str, int]] = set()  # wrappers already written by this process


def _holders(dfd: int, n: int) -> str:
    out = []
    for i in range(1, n + 1):
        with contextlib.suppress(OSError):
            fd = os.open(f"slot-{i}", os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=dfd)
            with os.fdopen(fd) as f:
                if t := f.read().strip():
                    out.append(t)
    return "; ".join(out) or "?"


def _open_file(dfd: int, name: str, d) -> int:
    try:
        fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o644, dir_fd=dfd)
    except PermissionError:  # the other user's file: flock needs no write access, only the holder note is lost
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=dfd)
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:  # a planted hard link would let the fchmod/ftruncate below hit another user's file
        os.close(fd)
        raise OSError(f"{name} in {d} is not a regular file with one link")
    with contextlib.suppress(OSError):
        os.fchmod(fd, 0o644)  # the jail user locks it read-only; flock needs no write access
    return fd


def _swift_launching(dfd: int, d) -> bool:
    """#8262 xdist-small: true while a Swift test host launches on this Mac (`swift_launch` holds the gate file exclusively)."""
    try:
        fd = _open_file(dfd, SWIFT_GATE, d)
    except FileNotFoundError:  # a gate this user cannot create: nobody has made it, so no Swift run holds it
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)  # closing drops a shared lock too


def _open_dir(d: Path) -> int:
    """The slots dir as a handle. The workroot is writable by the jail user, so a symlink planted at `d` is refused (ELOOP), never chmodded or written through."""
    d.mkdir(parents=True, exist_ok=True, mode=0o755)  # the jail user opens the owner's slot files but cannot create, remove or rename any; made here, so no chmod (bandit B103)
    dfd = os.open(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    return dfd


@contextlib.contextmanager
def slot(d: str | Path, n: int, what: str, say: Callable[[str], object] = lambda s: print(s, file=sys.stderr, flush=True),
         clock: Callable[[], float] = time.time, sleep: Callable[[float], object] = time.sleep, wait_s: float | None = None) -> Iterator[int]:
    """One of `n` slots under `d`, held for the block; waits (and says so) while all are taken or the Swift gate is held. After `wait_s` (None = no
    limit, the jailed wrapper's) it says so and yields 0 unlocked: a jail user who holds a 644 slot or gate file must never hang the owner's rung."""
    dfd = _open_dir(Path(d))
    try:
        t0 = last = clock()
        first = True
        while True:
            if wait_s is not None and clock() - t0 >= wait_s:
                say(f"no test slot after {int(clock() - t0)} s (held by {_holders(dfd, n)}): running without a slot")
                yield 0
                return
            if _swift_launching(dfd, d):  # heavy Python admission pauses; a run already holding a slot goes on
                if first or clock() - last >= WAIT_SAY_S:
                    say(f"waiting: a Swift test host is launching on this Mac; {int(clock() - t0)} s so far")
                    first, last = False, clock()
                sleep(POLL_S)
                continue
            absent = 0
            for i in range(1, n + 1):
                try:
                    fd = _open_file(dfd, f"slot-{i}", d)
                except FileNotFoundError:  # the owner made fewer slots than asked and this user cannot create one
                    absent += 1
                    continue
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    os.close(fd)
                    continue
                with contextlib.suppress(OSError):  # a read-only handle (the jail user's) holds the lock without the note
                    os.ftruncate(fd, 0)
                    os.pwrite(fd, f"{os.getpid()} {what}".encode(), 0)
                if not first:
                    say(f"test slot {i} taken after {int(clock() - t0)} s")
                try:
                    yield i
                finally:
                    with contextlib.suppress(OSError):
                        os.ftruncate(fd, 0)
                    os.close(fd)  # closing releases the flock
                return
            if absent == n:  # no slot file exists and none can be made: run without the semaphore, saying so
                say(f"no test slot files in {d} and none can be created by this user: running without a slot")
                yield 0
                return
            if first or clock() - last >= WAIT_SAY_S:
                say(f"waiting for a test slot ({n} in all, held by {_holders(dfd, n)}); {int(clock() - t0)} s so far")
                first, last = False, clock()
            sleep(POLL_S)
    finally:
        os.close(dfd)


def _take_gate(j, wait_s: float) -> tuple[int, int] | None:
    """(dir fd, gate fd) with the gate locked, or None when it cannot be taken within `wait_s` or its file is not ours to open: the gate only
    pauses Python admission, so a jail user who holds or replaces it must never fail a Swift run."""
    from fichero_builder import journal
    d = Path(j.workroot) / ".test-slots"
    dfd = fd = -1
    try:
        dfd = _open_dir(d)
        fd = _open_file(dfd, SWIFT_GATE, d)
        end = time.monotonic() + wait_s
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return dfd, fd
            except BlockingIOError:
                if time.monotonic() >= end:
                    raise TimeoutError(f"held for over {wait_s:g} s") from None
                time.sleep(0.5)
    except (OSError, TimeoutError) as e:
        for x in (fd, dfd):
            if x >= 0:
                os.close(x)
        print(f"the Swift launch gate is skipped: {e}", file=sys.stderr, flush=True)
        with contextlib.suppress(OSError):
            journal.append("lock", state="gate-skipped", name="swift-launch", detail=str(e))
        return None


@contextlib.contextmanager
def swift_launch(j, wait_s: float = 5.0) -> Iterator[None]:
    """Held by a Swift test run on this Mac from its start (the test host launches) to its end (the canary or the suite has run): a test run that
    asks for a slot meanwhile waits and resumes after. No jail or no workroot = no gate; a gate that cannot be taken is logged and the run goes
    ahead without it."""
    got = _take_gate(j, wait_s) if j is not None and j.workroot else None
    try:
        yield
    finally:
        for x in got or ():
            os.close(x)


def hold_jail(j, what: str, wait_s: float | None = None) -> contextlib.AbstractContextManager:
    """A slot as the jail `j` configures it ([jail].workroot, [jail].test_slots); no jail or no workroot = no semaphore. A wait is a journal row too."""
    from fichero_builder import journal
    if j is None or not j.workroot:
        return contextlib.nullcontext()

    def say(s: str) -> None:
        print(s, file=sys.stderr, flush=True)
        with contextlib.suppress(OSError):
            journal.append("lock", state="waiting", name="test-slot", what=what, detail=s)
    return slot(Path(j.workroot) / ".test-slots", j.test_slots, what, say, wait_s=wait_s)


def hold(root: str | Path, what: str, wait_s: float | None = None) -> contextlib.AbstractContextManager:
    """`hold_jail` for the harness at `root`."""
    from fichero_builder import jail
    return hold_jail(jail.load(root), what, wait_s)


def held_local(j, name: str, fn: Callable[[], object]) -> object:
    """`fn()` under a slot when `name` is the check's pytest rung run on this Mac; a rung sent to a runner never comes here."""
    with hold_jail(j, "check tests", OWNER_WAIT_S) if name == "pytest" else contextlib.nullcontext():
        return fn()


def install_wrapper(workroot: str, n: int) -> str:
    """Write the workroot's `.bin/pytest` (and the copy of this file it runs); returns the dir to put first on a jailed PATH.
    Written once per process and workroot; "" (no wrapper) when `.bin` is not this user's own directory. The workroot is writable by the jail user, so `.bin` must be a real directory of this user's and each file
    is written through a temp name and `os.replace` (which replaces a planted symlink, never follows it)."""
    b = Path(workroot) / ".bin"
    if (workroot, n) in _installed:
        return str(b) if not b.is_symlink() and b.is_dir() and os.lstat(b).st_uid == os.getuid() else ""
    b.mkdir(parents=True, exist_ok=True)
    st = os.lstat(b)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid():
        print(f"test slots: {b} is not a directory of this user's: no pytest wrapper, the test run takes no slot", file=sys.stderr)
        _installed.add((workroot, n))  # said once
        return ""
    dfd = _open_dir(Path(workroot) / ".test-slots")  # made here, by the owner, so the jail user only ever opens existing files
    try:
        for name in (SWIFT_GATE, *(f"slot-{i}" for i in range(1, n + 1))):
            with contextlib.suppress(OSError):  # a planted file is refused when a slot is taken
                os.close(_open_file(dfd, name, workroot))
    finally:
        os.close(dfd)
    script = ("#!/bin/sh\n"
              'd=$(cd "$(dirname "$0")" && pwd)\n'
              'rest=$(printf %s "$PATH" | tr ":" "\\n" | grep -vxF "$d" | paste -sd: -)\n'
              'real=$(PATH="$rest" command -v pytest) || { echo "pytest: not found on PATH" >&2; exit 127; }\n'
              f'exec python3 "$d/pytest_slots.py" run "$d/../.test-slots" {n} -- "$real" "$@"\n')
    for name, text, mode in (("pytest_slots.py", Path(__file__).read_text(), 0o644), ("pytest", script, 0o755)):
        f = b / name
        if f.is_symlink() or not f.is_file() or f.read_text() != text:
            tmp = b / f".{name}.{os.getpid()}"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, mode)
            with os.fdopen(fd, "w") as w:
                w.write(text)
                os.fchmod(w.fileno(), mode)
            os.replace(tmp, f)
    _installed.add((workroot, n))
    return str(b)


def main(argv: list[str]) -> int:
    if len(argv) < 5 or argv[0] != "run" or "--" not in argv:
        print("usage: pytest_slots.py run <dir> <n> -- command...", file=sys.stderr)
        return 2
    cmd = argv[argv.index("--") + 1:]
    with slot(argv[1], int(argv[2]), " ".join(cmd)[:120]):
        return subprocess.run(cmd).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
