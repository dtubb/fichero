"""What a step did to this Mac's memory, kept on the step in the run's record and written to the engine log, which Save Logs
for Support carries (`recipes-run.memory.recorded-per-step`, #6673)."""
from __future__ import annotations

import contextlib
import logging
import os
import subprocess
import time
from typing import Any, Callable

from fichero_server.core import duckdb_session, perf
from fichero_server.execution import throttle

logger = logging.getLogger(__name__)

#: Set to 1 by the benchmark: each step then also records its process tree's memory, its SQL statements and the seconds
#: between its pages' ends.
BENCH_ENV = "FICHERO_BENCH_SQL"
#: `kern.memorystatus_vm_pressure_level` as words.
PRESSURE_WORDS = {1: "normal", 2: "high", 4: "critical"}
_GIB = 1024**3


def tree_rss_bytes(root: int | None = None) -> int | None:
    """Resident memory of `root` (this engine) and every process it started, from `ps`, or None when `ps` cannot be read."""
    root = os.getpid() if root is None else root
    try:
        text = subprocess.run(["ps", "-axo", "pid=,ppid=,rss="], capture_output=True, text=True, timeout=5, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    rows = [tuple(int(x) for x in line.split()) for line in text.splitlines() if len(line.split()) == 3]
    members, grew = {root}, True
    while grew:
        grew = False
        for pid, ppid, _ in rows:
            if ppid in members and pid not in members:
                members.add(pid)
                grew = True
    return sum(rss for pid, _, rss in rows if pid in members) * 1024


class StepMemory:
    """One step's reading: `start()` before it runs, `finish()` after. The readers are injectable so a test never reads the Mac."""

    def __init__(self, *, ram: Callable[[], int | None] | None = None, pressure: Callable[[], int | None] | None = None,
                 peak: throttle.PeakMemory | None = None, loads: Callable[[], tuple[int, int]] | None = None,
                 tree: Callable[[], int | None] | None = None) -> None:
        from fichero_server.llm.kraken_runtime import _physical_memory_bytes

        self._ram = ram or _physical_memory_bytes
        self._pressure = pressure or throttle.memory_pressure_level
        self._peak = peak or throttle.PeakMemory()
        self._loads = loads or perf.model_load_totals
        self._tree = tree or (tree_rss_bytes if os.environ.get(BENCH_ENV) == "1" else (lambda: None))
        self._tree_peak: int | None = None
        self.bench = Bench()
        self._levels: list[int] = []
        self._counts = (0, 0)

    def _read_pressure(self) -> None:
        level = self._pressure()
        if level is not None:
            self._levels.append(level)

    def _read_tree(self) -> None:
        # ponytail: read at the step's start and end, not sampled; a peak between them is missed (`PeakMemory` samples the engine).
        value = self._tree()
        if value is not None and value > (self._tree_peak or 0):
            self._tree_peak = value

    def start(self, db: Any = None) -> "StepMemory":
        self.bench.start(db)
        self._counts = self._loads()
        self._read_pressure()
        self._read_tree()
        self._peak.start()
        return self

    def finish(self) -> dict[str, Any]:
        """The step's reading: only what was read."""
        self._peak.stop()
        bench = self.bench.stop()
        self._read_pressure()
        self._read_tree()
        loads, unloads = self._loads()
        out: dict[str, Any] = {"bench": bench} if bench else {}
        out |= {"model_loads": loads - self._counts[0], "model_unloads": unloads - self._counts[1]}
        if self._tree_peak is not None:
            out["tree_rss_bytes"] = self._tree_peak
        ram = self._ram()
        if ram is not None:
            out["ram_bytes"] = ram
        out.update(self._peak.pressure())
        if self._peak.swap_end is not None:
            out["swap_used_bytes"] = self._peak.swap_end
        if self._levels:
            out["memory_pressure"] = PRESSURE_WORDS.get(max(self._levels), str(max(self._levels)))
        return out


def merged(held: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, Any]:
    """A step runs once per batch: loads and unloads and swap growth add up, peaks and the pressure keep the worst."""
    if not held:
        return dict(new)
    out = dict(held)
    for key, value in new.items():
        if key in ("model_loads", "model_unloads", "swap_growth_bytes"):
            out[key] = out.get(key, 0) + value
        elif key == "memory_pressure":
            order = list(PRESSURE_WORDS.values())
            out[key] = max(value, out.get(key, value), key=lambda w: order.index(w) if w in order else -1)
        elif isinstance(value, int):
            out[key] = max(value, out.get(key, value))
        else:
            out[key] = value
    return out


def words(step_name: str, memory: dict[str, Any]) -> str:
    """The log line for one step's reading, as a person reads it afterwards."""
    parts = [f"{memory['model_loads']} model loads, {memory['model_unloads']} unloads"]
    for key, label in (("ram_bytes", "Mac RAM"), ("engine_peak_rss_since_start_bytes", "engine peak"),
                       ("swap_used_bytes", "swap")):
        if key in memory:
            parts.append(f"{label} {memory[key] / _GIB:.1f} GB")
    if "memory_pressure" in memory:
        parts.append(f"memory pressure {memory['memory_pressure']}")
    return f"run step {step_name}: " + "; ".join(parts)


def record(step: dict[str, Any], step_name: str, memory: dict[str, Any]) -> None:
    """Add a batch's reading to the step in the run's record and write its line to the engine log."""
    memory = dict(memory)
    if bench := memory.pop("bench", None):
        _record_bench(step, bench)
    step["memory"] = merged(step.get("memory"), memory)
    logger.info(words(step_name, memory))


class Bench:
    """The benchmark's per-step reading, on only under `BENCH_ENV`: the SQL statements the step ran on `db` and the seconds
    between its pages' ends (the step's start for the first), for the jobs that note each finished page."""

    def __init__(self, now: Callable[[], float] = time.monotonic) -> None:
        self._now = now
        self._on = os.environ.get(BENCH_ENV) == "1"
        self._count: Any = None
        self._stack = contextlib.ExitStack()
        self._last = 0.0
        self.seconds: list[float] = []

    def start(self, db: Any) -> None:
        if self._on:
            self._last = self._now()
            if db is not None:
                self._count = self._stack.enter_context(duckdb_session.count_statements(db))

    def page_finished(self) -> None:
        if self._on:
            at = self._now()
            self.seconds.append(at - self._last)
            self._last = at

    def stop(self) -> dict[str, Any] | None:
        self._stack.close()
        return {"statements": self._count.count if self._count else 0, "seconds": self.seconds} if self._on else None


def _percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(p * (len(ordered) - 1))))]


def _record_bench(step: dict[str, Any], reading: dict[str, Any]) -> None:
    """Add a batch's reading to the step's `bench`: statements and pages over every batch so far, the statements a page and
    the p50 and p95 page seconds (`recipes-run.speed.perf-record`)."""
    bench = step.setdefault("bench", {"sql_statements": 0, "page_seconds": []})
    bench["sql_statements"] += reading["statements"]
    bench["page_seconds"] += reading["seconds"]
    pages = bench["pages"] = len(bench["page_seconds"])
    if pages:
        bench["sql_per_page"] = bench["sql_statements"] / pages
        bench["p50_s"] = _percentile(bench["page_seconds"], 0.5)
        bench["p95_s"] = _percentile(bench["page_seconds"], 0.95)
