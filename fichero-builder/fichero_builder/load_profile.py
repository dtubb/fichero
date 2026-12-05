"""What drives this Mac's load (#6887): while the 1-minute load is over FLOOR, one jsonl row a minute names the top processes by CPU
and by RSS (user, program, lane from the process's cwd). The file is capped at MAX_BYTES with one rotation (`.1`).
Stdlib only."""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

FLOOR = 40.0
MAX_BYTES = 5 * 2**20
N = 15
DAY_S = 86400


def _lane(cwd: str) -> str:
    """The lane of a worktree path: its `wt-<lane>` part; "" outside a worktree."""
    return next((p[3:] for p in Path(cwd).parts if p.startswith("wt-")), "")


def top(ps_text: str, cwds: dict[int, str], n: int = N) -> dict:
    """`ps -axo user=,pid=,%cpu=,rss=,comm=` text -> {by_cpu, by_rss}: the top `n` rows each; an unread cwd has no lane."""
    rows = []
    for line in ps_text.splitlines():
        f = line.split(None, 4)
        if len(f) < 5:
            continue
        pid = int(f[1])
        rows.append({"user": f[0], "pid": pid, "cpu": float(f[2]), "rss_mb": int(f[3]) // 1024, "prog": os.path.basename(f[4].strip()),
                     "lane": _lane(cwds.get(pid, ""))})
    return {"by_cpu": sorted(rows, key=lambda r: -r["cpu"])[:n], "by_rss": sorted(rows, key=lambda r: -r["rss_mb"])[:n]}


def _cwds(pids) -> dict[int, str]:
    """One `lsof` for every pid's cwd; a pid lsof cannot read (another user's, gone) is left out."""
    out = subprocess.run(["lsof", "-a", "-d", "cwd", "-Fpn", "-p", ",".join(map(str, pids))], capture_output=True, text=True, timeout=20).stdout
    got, pid = {}, None
    for line in out.splitlines():
        if line.startswith("p"):
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            got[pid] = line[1:]
    return got


def sample(load1: float, rows: dict, path: Path, now: float | None = None, max_bytes: int = MAX_BYTES) -> bool:
    """Append one row when `load1` is over FLOOR (True); nothing at or under it. Past `max_bytes` the file becomes `<path>.1` first."""
    if load1 <= FLOOR:
        return False
    path = Path(path)
    if path.exists() and path.stat().st_size >= max_bytes:
        path.replace(path.with_name(path.name + ".1"))
    with open(path, "a") as f:
        f.write(json.dumps({"ts": time.time() if now is None else now, "load1": load1, **rows}) + "\n")
    return True


def capture(path: Path) -> bool:
    """The loop's minute: read the load; over FLOOR, read the process table and its cwds and write the row."""
    load1 = os.getloadavg()[0]
    if load1 <= FLOOR:
        return False
    rows = top(subprocess.run(["ps", "-axo", "user=,pid=,%cpu=,rss=,comm="], capture_output=True, text=True, timeout=20).stdout, {})
    pids = {r["pid"] for k in ("by_cpu", "by_rss") for r in rows[k]}
    cwds = _cwds(pids)
    for k in ("by_cpu", "by_rss"):
        for r in rows[k]:
            r["lane"] = _lane(cwds.get(r["pid"], ""))
    return sample(load1, rows, path)


_PARSED: dict = {}  # path -> ((mtime_ns, size), rows): the console's status call parses the file again only when it changed


def peak(path: Path, now: float | None = None) -> dict | None:
    """The highest-load row of the last day in `path` (the current file only); None when there is none."""
    path, now = Path(path), time.time() if now is None else now
    try:
        st = path.stat()
    except FileNotFoundError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    if (hit := _PARSED.get(str(path))) is None or hit[0] != key:
        hit = _PARSED[str(path)] = (key, [json.loads(line) for line in path.read_text().splitlines() if line.strip()])
    return max((r for r in hit[1] if now - r["ts"] <= DAY_S), key=lambda r: r["load1"], default=None)
