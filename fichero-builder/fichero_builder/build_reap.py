"""local.runner.reap-orphan-worker-builds (#8426): 2026-12-22 10:30 a worker's own swift-build (parent launchd, 78 min old) held ten
swift-frontend compiles at 0% CPU, and only `kill -9` ended them. Each loop tick, and before a Swift build, the jail user's swift-build,
Xcode build and swift-frontend processes that are orphaned (parent launchd) or idle (older than IDLE_S with no CPU anywhere in their tree)
are sent TERM with everything under them, KILL after TERM_WAIT_S for what survives, one `build-reap` row each (pid, worktree, age)."""
from __future__ import annotations

import os
import subprocess
import time

from fichero_builder import journal

IDLE_S, TERM_WAIT_S = 600, 10
PROGRAMS = ("swift-build", "xcodebuild", "swift-frontend")


def table() -> str:
    """`pid ppid user etime %cpu command` per process. The seam the tests replace."""
    return subprocess.run(["ps", "-axww", "-o", "pid=,ppid=,user=,etime=,%cpu=,command="], capture_output=True, text=True, timeout=15).stdout


def find(text: str, user: str, idle_s: float = IDLE_S) -> list[dict]:
    """The outermost build processes of `user` that are orphaned or idle: {pid, age_s, why, command, tree (them and everything under them)}."""
    from fichero_builder import queue, worker_reap
    rows, kids = {}, {}
    for ln in text.splitlines():
        a = ln.split(None, 5)
        if len(a) == 6 and a[0].isdigit() and a[1].isdigit():
            rows[int(a[0])] = {"pid": int(a[0]), "ppid": int(a[1]), "user": a[2], "age_s": worker_reap.seconds(a[3]), "cpu": float(a[4]) if a[4].replace(".", "").isdigit() else 1.0, "command": a[5]}
            kids.setdefault(int(a[1]), []).append(int(a[0]))
    pairs = "\n".join(f"{r['pid']} {r['ppid']}" for r in rows.values())
    hit = {}
    for p, r in rows.items():
        if r["user"] != user or os.path.basename(r["command"].split()[0]) not in PROGRAMS:
            continue
        tree = queue.descendants(pairs, [p])
        if r["ppid"] == 1:
            hit[p] = "orphaned"
        elif r["age_s"] > idle_s and not any(rows[t]["cpu"] for t in tree if t in rows):
            hit[p] = "idle"
    return [{"pid": p, "age_s": rows[p]["age_s"], "why": why, "command": rows[p]["command"], "tree": queue.descendants(pairs, [p])}
            for p, why in sorted(hit.items()) if rows[p]["ppid"] not in hit]


def worktree_of(j, pid: int) -> str:
    """The process's working directory (lsof as the jail user; '' when it cannot be read). The seam the tests replace."""
    r = subprocess.run([j.sudo, "-n", "-u", j.user, "lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], capture_output=True, text=True, timeout=30)
    return next((x[1:] for x in r.stdout.splitlines() if x.startswith("n")), "")


def send(j, sig: str, pids: list[int]) -> None:
    """Signal these processes as the jail user. The seam the tests replace."""
    if pids:
        subprocess.run([j.sudo, "-n", "-u", j.user, "/bin/kill", f"-{sig}", *map(str, pids)], capture_output=True, timeout=30)


def alive(pids: list[int]) -> list[int]:
    """Which of `pids` still exist. The seam the tests replace."""
    return [p for p in pids if subprocess.run(["ps", "-p", str(p)], capture_output=True).returncode == 0]


sleep = time.sleep  # the seam the tests replace


def stop(j, pids: list[int]) -> None:
    """TERM, then KILL what is still there after TERM_WAIT_S."""
    send(j, "TERM", pids)
    for _ in range(TERM_WAIT_S):
        if not alive(pids):
            return
        sleep(1)
    send(j, "KILL", alive(pids))


def reap(root) -> int:
    """The builds reaped now (0 without a jail user); one `build-reap` row each."""
    from fichero_builder import jail
    j = jail.load(root)
    if j is None or not j.enabled or not j.user or j.is_self():
        return 0
    found = find(table(), j.user)
    for f in found:
        where = worktree_of(j, f["pid"])  # read before the kill
        stop(j, f["tree"])
        journal.append("build-reap", pid=f["pid"], worktree=where, age_s=f["age_s"], why=f["why"], killed=len(f["tree"]), command=f["command"][:160],
                       detail=f"a worker build, {f['why']} for {f['age_s'] // 60} min, ended with {len(f['tree'])} process(es)")
    return len(found)
