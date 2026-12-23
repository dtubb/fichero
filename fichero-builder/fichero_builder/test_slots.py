"""#8262 (test-semaphore): a machine-wide semaphore on test runs. N slots are flock files in the `.test-slots` dir of the jail workroot; a worker's
`pytest` (a wrapper this module writes to the workroot's `.bin`, first on the jail's PATH), the try's local fallback and the check's test rung hold
one slot while they run. A run that finds every slot taken waits and says so (stderr, every WAIT_SAY_S, naming the holders; `hold` also writes a
journal row). Stdlib only: the wrapper runs this file as a script in the jail, where the package is not importable.
`python test_slots.py run <dir> <n> -- cmd...`"""
from __future__ import annotations

import contextlib
import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

WAIT_SAY_S = 30.0
POLL_S = 1.0


def _holders(d: Path, n: int) -> str:
    out = []
    for i in range(1, n + 1):
        with contextlib.suppress(OSError):
            if t := (d / f"slot-{i}").read_text().strip():
                out.append(t)
    return "; ".join(out) or "?"


@contextlib.contextmanager
def slot(d, n: int, what: str, say=lambda s: print(s, file=sys.stderr, flush=True), clock=time.time, sleep=time.sleep):
    """One of `n` slots under `d`, held for the block; waits (and says so) while all are taken."""
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        d.chmod(0o777)
    t0 = last = clock()
    first = True
    while True:
        for i in range(1, n + 1):
            fd = os.open(d / f"slot-{i}", os.O_RDWR | os.O_CREAT, 0o666)
            with contextlib.suppress(OSError):
                os.fchmod(fd, 0o666)  # the owner's and the jail user's runs share the file
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                os.close(fd)
                continue
            os.ftruncate(fd, 0)
            os.pwrite(fd, f"{os.getpid()} {what}".encode(), 0)
            if not first:
                say(f"test slot {i} taken after {int(clock() - t0)} s")
            try:
                yield i
            finally:
                os.ftruncate(fd, 0)
                os.close(fd)  # closing releases the flock
            return
        if first or clock() - last >= WAIT_SAY_S:
            say(f"waiting for a test slot ({n} in all, held by {_holders(d, n)}); {int(clock() - t0)} s so far")
            first, last = False, clock()
        sleep(POLL_S)


def hold(root, what: str):
    """A slot as the harness at `root` configures it ([jail].workroot, [jail].test_slots); no workroot = no semaphore. A wait is a journal row too."""
    from fichero_builder import jail, journal
    j = jail.load(root)
    if j is None or not j.workroot:
        return contextlib.nullcontext()

    def say(s):
        print(s, file=sys.stderr, flush=True)
        with contextlib.suppress(OSError):
            journal.append("lock", state="waiting", name="test-slot", what=what, detail=s)
    return slot(Path(j.workroot) / ".test-slots", j.test_slots, what, say)


def install_wrapper(workroot: str, n: int) -> str:
    """Write the workroot's `.bin/pytest` (and the copy of this file it runs); returns the dir to put first on a jailed PATH. Rewritten only when it differs."""
    b = Path(workroot) / ".bin"
    b.mkdir(parents=True, exist_ok=True)
    script = ("#!/bin/sh\n"
              'd=$(cd "$(dirname "$0")" && pwd)\n'
              'rest=$(printf %s "$PATH" | tr ":" "\\n" | grep -vxF "$d" | paste -sd: -)\n'
              'real=$(PATH="$rest" command -v pytest) || { echo "pytest: not found on PATH" >&2; exit 127; }\n'
              f'exec {sys.executable} "$d/test_slots.py" run "$d/../.test-slots" {n} -- "$real" "$@"\n')
    for name, text, mode in (("test_slots.py", Path(__file__).read_text(), 0o644), ("pytest", script, 0o755)):
        f = b / name
        if not f.is_file() or f.read_text() != text:
            f.write_text(text)
            f.chmod(mode)
    return str(b)


def main(argv: list[str]) -> int:
    if len(argv) < 5 or argv[0] != "run" or "--" not in argv:
        print("usage: test_slots.py run <dir> <n> -- command...", file=sys.stderr)
        return 2
    cmd = argv[argv.index("--") + 1:]
    with slot(argv[1], int(argv[2]), " ".join(cmd)[:120]):
        return subprocess.run(cmd).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
