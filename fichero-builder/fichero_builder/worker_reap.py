"""#8091 (manager 2026-12-18 16:50): the iMac's load hit 105 on 10 cores, mostly disk wait: 32 worker pytest runs, 1 to 22 h old,
leaked by sessions that ended (a retry, a re-exec, a cap). `queue.reap_window` kills the tree under a window's panes, but a test run the
session put in the background was re-parented to launchd before that, so no tree reaches it. The wall-clock cap for a worker's test run:
every EVERY_S the loop kills, as the jail user, each pytest process of the jail user older than MAX_S, with everything under it, and says
so in one `worker-reap` row."""
from __future__ import annotations

import re
import subprocess
import time

from fichero_builder import journal

MAX_S, EVERY_S = 3600.0, 300.0
PYTEST = re.compile(r"^\S*?(?:^|/)(?:(?:pytest|py\.test)(?:\s|$)|python[\d.]*\s+(?:\S+\s+)*?-m\s+pytest\b)")  # the program itself, never a
# shell whose line merely names pytest (a worker session's `sh -c ... PYTEST_ADDOPTS=--basetemp=.../tmp/pytest && claude`)


def seconds(etime: str) -> int:
    """`ps` etime ([[dd-]hh:]mm:ss) in seconds; -1 when it cannot be read."""
    try:
        days, _, rest = etime.rpartition("-")
        parts = [int(x) for x in rest.split(":")]
        while len(parts) < 3:
            parts.insert(0, 0)
        return int(days or 0) * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]
    except ValueError:
        return -1


def table() -> str:
    """`pid ppid user etime command` per process. The seam the tests replace."""
    return subprocess.run(["ps", "-axww", "-o", "pid=,ppid=,user=,etime=,command="], capture_output=True, text=True, timeout=15).stdout


def old_runs(text: str, user: str, max_s: float = MAX_S) -> tuple[list[dict], list[int]]:
    """The jail user's pytest processes older than `max_s` (the outermost of each tree) and every pid to kill (them and all under them)."""
    rows, kids = {}, {}
    for ln in text.splitlines():
        a = ln.split(None, 4)
        if len(a) == 5 and a[0].isdigit() and a[1].isdigit():
            rows[int(a[0])] = {"pid": int(a[0]), "ppid": int(a[1]), "user": a[2], "age_s": seconds(a[3]), "command": a[4]}
            kids.setdefault(int(a[1]), []).append(int(a[0]))
    hit = {p for p, r in rows.items() if r["user"] == user and r["age_s"] > max_s and PYTEST.search(r["command"])}
    tops = [rows[p] for p in sorted(hit) if rows[p]["ppid"] not in hit]
    kill, todo = [], [r["pid"] for r in tops]
    while todo:
        n = todo.pop()
        if n not in kill:
            kill.append(n)
            todo.extend(kids.get(n, []))
    return tops, kill


def when_due(root, now: float | None = None) -> str:
    """The loop's hook: at most every EVERY_S; '' when not due, no jail, or nothing to reap."""
    from fichero_builder import jail, queue
    now, mark = now or time.time(), journal.STATE / "worker-reap.last"
    if mark.is_file() and now - mark.stat().st_mtime < EVERY_S:
        return ""
    j = jail.load(root)
    if j is None or not j.enabled or not j.user or j.is_self():
        return ""
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(time.strftime("%Y-%m-%dT%H:%M:%S"))
    tops, kill = old_runs(table(), j.user)
    if not kill:
        return ""
    queue.kill_pids(j, kill)
    journal.append("worker-reap", runs=len(tops), killed=len(kill), oldest_h=round(max(r["age_s"] for r in tops) / 3600, 1),
                   commands=[r["command"][:160] for r in tops[:10]],
                   detail=f"{len(tops)} worker test run(s) over {MAX_S / 60:.0f} min killed ({len(kill)} processes): a test run's wall-clock cap")
    return f"{len(tops)} reaped"


STRAY_GRACE_S, STRAY_CLI_S = 300, 3600
STRAY_CLI = re.compile(r"-m fichero_builder (status|waves plan)\b")


def strays(text: str, user: str, lanes: list[dict]) -> list[dict]:
    """#9250: the jail user's outermost processes the loop started and nothing holds now: a `sudo`/`sh` wrapper (or run) naming a `--feed` no lane
    holds, older than STRAY_GRACE_S (a start in progress is young), and a `status` / `waves plan` older than STRAY_CLI_S. {pid, age_s, why, command, tree}."""
    from fichero_builder import queue
    held = {x["feed"] for x in lanes if x.get("feed")}
    rows = {}
    for ln in text.splitlines():
        a = ln.split(None, 4)
        if len(a) == 5 and a[0].isdigit() and a[1].isdigit():
            rows[int(a[0])] = {"pid": int(a[0]), "ppid": int(a[1]), "user": a[2], "age_s": seconds(a[3]), "command": a[4]}
    hit = {}
    for p, r in rows.items():
        if r["user"] != user:
            continue
        if (m := queue.RUN_FEED.search(r["command"])) and m.group(1) not in held and r["age_s"] > STRAY_GRACE_S:
            hit[p] = f"feed {m.group(1)} is held by no lane"
        elif (m := STRAY_CLI.search(r["command"])) and r["age_s"] > STRAY_CLI_S:
            hit[p] = f"{m.group(1)} older than {STRAY_CLI_S // 60} min"
    pairs = "\n".join(f"{r['pid']} {r['ppid']}" for r in rows.values())
    return [{"pid": p, "age_s": rows[p]["age_s"], "why": why, "command": rows[p]["command"], "tree": queue.descendants(pairs, [p])}
            for p, why in sorted(hit.items()) if rows[p]["ppid"] not in hit]


def reap_strays(j, lanes: list[dict]) -> int:
    """The loop's hook, each tick: stop each stray (TERM, KILL after build_reap.TERM_WAIT_S) with its tree, one `stray-reaped` row each. 0 without a jail user."""
    from fichero_builder import build_reap
    if j is None or not getattr(j, "user", ""):
        return 0
    found = strays(table(), j.user, lanes)
    for f in found:
        build_reap.stop(j, f["tree"])
        journal.append("queue", lane="-", step="-", state="stray-reaped", rule="no-orphan-workers", pid=f["pid"], age_s=f["age_s"], command=f["command"][:160],
                       detail=f"process {f['pid']} ({f['age_s'] // 3600} h old) is a stray, {f['why']}: stopped with {len(f['tree'])} process(es)")
    return len(found)
