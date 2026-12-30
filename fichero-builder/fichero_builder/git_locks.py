"""Stale git locks in a worker worktree (#8308): a killed git process leaves `index.lock`, `packed-refs.lock` or an in-progress
cherry-pick behind, and every later rebase, fetch or landing in that repository refuses until someone removes it by hand.
`clear` runs before the loop rebases or fetches into a worker worktree: it removes the `*.lock` files older than `MIN_AGE_S` under the
worktree's git dir and the clone's git dir when no git process holds either repository, and quits a cherry-pick or revert that has
nothing left to commit (`--quit` keeps HEAD). Every removal is a `git-lock` journal row naming the file and its age.
`git` is the jail's real git; `run(script) -> CompletedProcess` is work.as_worker; `procs() -> str` is the process list, one command per line."""
from __future__ import annotations

import os
import shlex
import signal
import subprocess
import time

from fichero_builder import journal

MIN_AGE_S = 600
# `fsmonitor--daemon` lives as long as the repository does: it holds no lock a rebase needs
_DAEMON = "fsmonitor--daemon"
# #8672: a stopped train's build-tree lock. The stable build trees this process made (check_tool._stable_build_tree adds them); the start of
# the running train (train.run_train sets it: a lock older than it was left by an earlier train); the poll and the wait a live git gets.
BUILD_TREES: set = set()
TRAIN_SINCE: list = [None]
WAIT_TICK_S = 5.0
WAIT_S = 600.0
STOP_WAIT_S = 30.0


def process_list() -> str:
    return subprocess.run(["ps", "-axo", "command="], capture_output=True, text=True).stdout


def held(procs: str, paths: list[str]) -> bool:
    """A live git process that names one of `paths`, or one that names no repository at all (its directory is unknown: assume it
    holds this one)."""
    for line in procs.splitlines():
        words = line.split()  # ps prints arguments without their quoting: shlex.split would raise on an apostrophe
        if not words or words[0].rsplit("/", 1)[-1] != "git" or _DAEMON in line:
            continue
        if any(p in line for p in paths) or not any(w in ("-C", "--git-dir") or w.startswith("--git-dir=") for w in words):
            return True
    return False


def clear(run, worktree: str, lane: str, now: float | None = None, procs=process_list, min_age_s: float = MIN_AGE_S, git: str = "git") -> list[str]:
    """The files removed and the sequencer states quit, each named; [] when nothing was stale or a git process holds the repository."""
    q = shlex.quote
    now = time.time() if now is None else now
    r = run(f"{q(git)} -C {q(worktree)} rev-parse --path-format=absolute --git-dir --git-common-dir")
    dirs = list(dict.fromkeys(r.stdout.split())) if r.returncode == 0 else []
    if not dirs:
        return []
    stale = {}  # path -> age: the clone's git dir holds the worktree's, so the walks overlap
    for d in dirs:  # objects/ holds no lock a ref or index update waits on, and is the big directory; worktrees/ holds the SIBLING worktrees' git dirs (#8745: another worktree's live lock is not this one's to remove; this worktree's own dir is dirs[0], walked itself)
        out = run(f"find {q(d)} \\( -name objects -o -path {q(d.rstrip('/') + '/worktrees')} \\) -prune -o -name '*.lock' -type f -exec stat -f '%m %N' {{}} +").stdout
        for line in out.splitlines():
            mtime, _, path = line.partition(" ")
            if path and now - float(mtime) > min_age_s:
                stale[path] = now - float(mtime)
    quit_ = [name for name in ("CHERRY_PICK_HEAD", "REVERT_HEAD") if run(f"test -f {q(dirs[0] + '/' + name)}").returncode == 0]
    if not stale and not quit_:
        return []
    clone = dirs[-1].removesuffix("/.git")  # `git -C <clone>` names the clone, not its .git
    if held(procs(), [worktree, *dirs, clone]):
        return []
    done = []
    for path, age in stale.items():
        if run(f"rm -f {q(path)}").returncode == 0:
            journal.append("git-lock", lane=lane, state="removed", file=path, age_s=round(age), detail=f"{path} was {age / 60:.0f} min old and no git process held the repository")
            done.append(path)
    if quit_ and not run(f"{q(git)} -C {q(worktree)} status --porcelain").stdout.strip():  # a clean tree: nothing is left to commit
        verb = "cherry-pick" if quit_[0] == "CHERRY_PICK_HEAD" else "revert"
        if run(f"{q(git)} -C {q(worktree)} {verb} --quit").returncode == 0:
            journal.append("git-lock", lane=lane, state="quit", file=quit_[0], age_s=0, detail=f"an in-progress {verb} with nothing left to commit was quit; HEAD kept")
            done.append(quit_[0])
    return done


def local(script: str) -> subprocess.CompletedProcess:
    """A command line (quoted with shlex, no shell) run on this machine: the build trees are the builder's own, not a worker's jail."""
    return subprocess.run(shlex.split(script), capture_output=True, text=True)


def process_table() -> str:
    return subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True).stdout


def end_children(tree: str, table=None, kill=os.kill, me: int | None = None) -> list[int]:
    """SIGTERM each git process this process started (its parent is us) that names `tree`. Other processes' git is not ours to end."""
    me = os.getpid() if me is None else me
    ended = []
    for line in (process_table() if table is None else table()).splitlines():
        pid, _, rest = line.strip().partition(" ")
        ppid, _, cmd = rest.strip().partition(" ")
        words = cmd.split()
        if not pid.isdigit() or ppid != str(me) or not words or words[0].rsplit("/", 1)[-1] != "git" or tree not in cmd:
            continue
        kill(int(pid), signal.SIGTERM)
        ended.append(int(pid))
    return ended


def clear_build_tree(run, tree: str, lane: str, since: float, procs=None, sleep=time.sleep, clock=time.time, wait_s: float = WAIT_S,
                     git: str = "git") -> list[str]:
    """Remove the build tree's `index.lock` once no git process holds it and it predates `since` (the train's start): a train stopped at its
    time limit left it, and the next train's checkout died on it as infra (#8672). A lock a live git holds, or one newer than `since`, is
    waited for, `wait_s` at most; past that, RuntimeError. Returns [the lock] when it removed one, [] when none was there."""
    q = shlex.quote
    r = run(f"{q(git)} -C {q(tree)} rev-parse --path-format=absolute --git-dir --git-common-dir")
    dirs = list(dict.fromkeys(r.stdout.split())) if r.returncode == 0 else []
    if not dirs:
        return []
    lock = f"{dirs[0]}/index.lock"
    deadline = clock() + wait_s
    while True:
        st = run(f"date -r {q(lock)} +%s")  # the same on macOS and Linux
        if st.returncode:  # gone: its holder finished
            return []
        mtime = float(st.stdout.strip())
        if not held(process_list() if procs is None else procs(), [tree, *dirs]) and mtime < since:
            if run(f"rm -f {q(lock)}").returncode:
                raise RuntimeError(f"could not remove {lock}")
            journal.append("git-lock", lane=lane, state="removed", file=lock, age_s=round(clock() - mtime),
                           detail=f"{lock} predates the train's start and no git process held the build tree: a stopped train left it")
            return [lock]
        if clock() >= deadline:
            raise RuntimeError(f"{lock} is held by a live git or newer than the train's start after {wait_s:.0f} s")
        sleep(WAIT_TICK_S)


def ready_build_tree(tree: str) -> str:
    """#8672: a stable build tree is registered for a stop to end its git children, and a stale lock it holds is cleared before its checkout."""
    BUILD_TREES.add(tree)
    clear_build_tree(local, tree, "train", since=TRAIN_SINCE[0] or time.time())
    return tree


def end_stopped(since: float, lane: str = "train", sleep=time.sleep, clock=time.time) -> None:
    """A train stopped at its time limit: end the git children it left on each stable build tree, then clear a leftover lock (#8672).
    A lock still held after `STOP_WAIT_S` is left for the next train, which waits for it; the stop itself never raises."""
    for tree in sorted(BUILD_TREES):
        end_children(tree)
        try:
            clear_build_tree(local, tree, lane, since, sleep=sleep, clock=clock, wait_s=STOP_WAIT_S)
        except RuntimeError as e:
            journal.append("git-lock", lane=lane, state="kept", file=tree, age_s=0, detail=str(e))
