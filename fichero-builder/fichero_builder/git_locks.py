"""Stale git locks in a worker worktree (#8308): a killed git process leaves `index.lock`, `packed-refs.lock` or an in-progress
cherry-pick behind, and every later rebase, fetch or landing in that repository refuses until someone removes it by hand.
`clear` runs before the loop rebases or fetches into a worker worktree: it removes the `*.lock` files older than `MIN_AGE_S` under the
worktree's git dir and the clone's git dir when no git process holds either repository, and quits a cherry-pick or revert that has
nothing left to commit (`--quit` keeps HEAD). Every removal is a `git-lock` journal row naming the file and its age.
`git` is the jail's real git; `run(script) -> CompletedProcess` is work.as_worker; `procs() -> str` is the process list, one command per line."""
from __future__ import annotations

import shlex
import subprocess
import time

from fichero_builder import journal

MIN_AGE_S = 600
# `fsmonitor--daemon` lives as long as the repository does: it holds no lock a rebase needs
_DAEMON = "fsmonitor--daemon"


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
    for d in dirs:  # objects/ holds no lock a ref or index update waits on, and is the big directory
        out = run(f"find {q(d)} -name objects -prune -o -name '*.lock' -type f -exec stat -f '%m %N' {{}} +").stdout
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
