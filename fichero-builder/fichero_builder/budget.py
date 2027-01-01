"""Machine budget (dev-workflows.run.watch-tick; ported from pipeline/budget.py 2026-11-01): free memory before a job, one test run at a time (the Lock in
journal.py), a spawn cap, backoff with jitter. ponytail: swap, load, RPM caps and the owner's engine come in Stage 1."""
from __future__ import annotations

import os
import random
import re
import subprocess

PAGE = 16384 if os.uname().machine == "arm64" else 4096


def _out(args: list[str]) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def machine() -> dict:
    """free_mb from memory_pressure's system-wide free percentage (vm_stat's "free" pages are tiny on macOS, which
    keeps RAM as file cache: 87 MB "free" on a healthy 16 GB machine); vm_stat is the fallback."""
    mp = _out(["memory_pressure"]).lower()
    pct = re.search(r"free percentage:\s*(\d+)%", mp)
    total = int((_out(["sysctl", "-n", "hw.memsize"]) or "0").strip() or 0) // 2**20
    if pct and total:
        free = total * int(pct.group(1)) // 100
    else:
        vm = _out(["vm_stat"])
        free = sum(int(m) for m in re.findall(r"Pages (?:free|speculative|purgeable):\s+(\d+)", vm)) * PAGE // 2**20
    # kern.memorystatus_vm_pressure_level: 1 normal, 2 warn, 4 critical (memory_pressure's text never says "warn")
    level = (_out(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"]) or "").strip()
    return {"free_mb": free, "pressure": PRESSURE.get(level, "?"), "load1": round(os.getloadavg()[0], 2)}


SWAP_MB_MAX = 4096  # over this the swap is LOOKED at (swap_tight); alone it refuses nothing (#7762). ponytail: one bound for the Pro and every runner
SWAP_MB_HARD = 32768  # over this the machine takes no new work whatever its pressure says: true thrashing (2026-12-13/14: the 16 GB Pro
# tester sat at 16 to 19 GB of swap in use, steady, for most of its fit hours, so 16 GB would have kept it out half the time)
SWAP_GROWTH_MB = 256  # swap over SWAP_MB_MAX that grew by more than this since the reading before: it is swapping now
PRESSURE = {"1": "normal", "2": "warn", "4": "critical"}  # kern.memorystatus_vm_pressure_level (memory_pressure's text never says "warn")


def swap_mb() -> float | None:
    """This Mac's swap in use, in MB, from `sysctl -n vm.swapusage` ("total = 2048.00M  used = 1023.25M  free = ..."); None when
    unread."""
    m = re.search(r"used = ([\d.]+)([MG])", _out(["sysctl", "-n", "vm.swapusage"]))
    return None if not m else float(m.group(1)) * (1024 if m.group(2) == "G" else 1)


def swap_pct() -> float | None:
    """This Mac's swap in use as a percentage of its swap total (`vm.swapusage`); None when unread or the total is 0."""
    m = re.search(r"total = ([\d.]+)([MG]).*?used = ([\d.]+)([MG])", _out(["sysctl", "-n", "vm.swapusage"]))
    if not m:
        return None
    total, used = (float(m.group(i)) * (1024 if m.group(i + 1) == "G" else 1) for i in (1, 3))
    return round(100 * used / total, 1) if total else None


RSS_DEFAULT_MB = 200  # one writer's memory when no `claude` process runs to measure


def session_rss_mb() -> float:
    """Mean resident MB of the running `claude` processes (`ps -axo rss,command`); RSS_DEFAULT_MB when none runs."""
    rows = []
    for line in _out(["ps", "-axo", "rss,command"]).splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[0].isdigit() and os.path.basename(parts[1].split()[0]) == "claude":
            rows.append(int(parts[0]) / 1024)
    return sum(rows) / len(rows) if rows else float(RSS_DEFAULT_MB)


def free_mb() -> float:
    """Free memory in MB for the loop tick: one `sysctl -n kern.memorystatus_level` (the system-wide free percentage, what `memory_pressure`
    prints) times the installed memory, read once. Raises OSError when either is unread: the tick's `_safe` rows it and the writers hold."""
    global _MEMSIZE_MB
    if not _MEMSIZE_MB:
        _MEMSIZE_MB = int((_out(["sysctl", "-n", "hw.memsize"]) or "0").strip() or 0) // 2**20
    pct = (_out(["sysctl", "-n", "kern.memorystatus_level"]) or "").strip()
    if not _MEMSIZE_MB or not pct.isdigit():
        raise OSError("hw.memsize or kern.memorystatus_level unread")
    return _MEMSIZE_MB * int(pct) / 100


_MEMSIZE_MB = 0


def pressure() -> str:
    """This Mac's memory pressure level: normal, warn, critical, or "?" when unread. One sysctl, no `memory_pressure` run."""
    return PRESSURE.get((_out(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"]) or "").strip(), "?")


def swap_tight(swap_mb: float, pressure: str = "?", grew_mb: float | None = None) -> str:
    """Why a machine's swap refuses new work, or "" (#7762: macOS keeps old pages in swap for days, so the total in use says little; the
    iMac sat at 4403 MB of swap with 71% of its memory free and gave no check slot for 18% of a day). Swap in use at most SWAP_MB_MAX
    never refuses. Over it, the machine is tight only when its memory pressure is warn or critical, or the swap grew by more than
    SWAP_GROWTH_MB since the reading before, or neither the pressure nor the growth is known (the old rule, for a row that carries
    neither). Over SWAP_MB_HARD it is tight whatever else."""
    if swap_mb > SWAP_MB_HARD:
        return f"{swap_mb:g} MB swap in use, over the hard bound {SWAP_MB_HARD}"
    if swap_mb <= SWAP_MB_MAX:
        return ""
    if pressure in ("warn", "critical"):
        return f"{swap_mb:g} MB swap in use, over {SWAP_MB_MAX}, with memory pressure {pressure}"
    if grew_mb is not None and grew_mb > SWAP_GROWTH_MB:
        return f"{swap_mb:g} MB swap in use, over {SWAP_MB_MAX}, and it grew {grew_mb:g} MB since the last reading"
    if pressure not in PRESSURE.values() and grew_mb is None:
        return f"{swap_mb:g} MB swap in use, over {SWAP_MB_MAX}, with no memory pressure or growth reading"
    return ""


def room_for(kind: str, needs_mb: dict, m: dict | None = None) -> tuple[bool, str]:
    """(ok, reason): the job kind's declared need must fit in free RAM and pressure must not be critical."""
    m = m or machine()
    need = needs_mb.get(kind, 0)
    if m["pressure"] == "critical":
        return False, f"memory pressure critical ({m['free_mb']} MB free)"
    if m["free_mb"] < need:
        return False, f"{kind} needs {need} MB, {m['free_mb']} MB free"
    return True, f"{kind}: {m['free_mb']} MB free"


def backoff(attempt: int, base: float = 2.0, cap: float = 120.0, rng=random.random) -> float:
    """Seconds before retry `attempt` (0-based): exponential with full jitter, never a hot loop."""
    return min(cap, base * 2**attempt) * (0.5 + 0.5 * rng())


class Spawns:
    """What the runner has spawned per kind, de-duplicated by key and capped (the lesson of Bernstein's stray tasks)."""

    def __init__(self, caps: dict):
        self.caps, self.live = caps, {}

    def can(self, kind: str, key: str) -> tuple[bool, str]:
        live = self.live.setdefault(kind, set())
        if key in live:
            return False, f"{kind} {key} already running"
        if len(live) >= self.caps.get(kind, 1):
            return False, f"{kind} cap {self.caps.get(kind, 1)} reached"
        return True, "ok"

    def add(self, kind: str, key: str) -> None:
        ok, why = self.can(kind, key)
        if not ok:
            raise RuntimeError(why)
        self.live[kind].add(key)

    def remove(self, kind: str, key: str) -> None:
        self.live.get(kind, set()).discard(key)
