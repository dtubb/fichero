"""Performance ratchet: it may not get slower or heavier, and it tightens.

The absolute budgets in these tests (4 seconds for an entity list) only catch a
single-step disaster. A run that drifts 0.4s -> 3.9s passes every one of them —
a tenfold slowdown, invisible, because nothing compares a run to any other run
(#4439).

A tripwire at some multiple of "recent" cannot fix that either: if the recent
window keeps absorbing each new slower number, the bar drifts up with the
regression it was meant to catch. Fifty acceptable 5% slowdowns are a 12x
slowdown, and every one of them passes.

So this is a RATCHET, in the direction the project wants to move:

  * `perf_baseline.json` records the best time each measurement has achieved.
  * A run slower than that baseline (plus a jitter allowance) FAILS.
  * A run meaningfully faster REWRITES the baseline only when
    `FICHERO_PERF_TIGHTEN=1` — the bar tightens itself, permanently, with no
    one having to remember to lower it. Without the env var, a faster run
    reports the improvement but leaves the committed baseline untouched.
  * Loosening the bar requires editing the committed baseline by hand, with a
    reason. That is deliberately annoying: a slower Fichero should cost someone
    a sentence explaining why it is worth it.

Getting faster is free and automatic. Getting slower is a decision someone has
to make on purpose and write down.

Elapsed time was the first dimension (#4439). Peak memory is the second
(#4440), and it is a VALUE ALONGSIDE the timing in the same baseline file — not
a second system, which would drift from this one. See the "Peak memory" section
below for why that measurement is session-level and says so.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import time
import subprocess
from pathlib import Path

_PERF_DIR = Path(__file__).resolve().parent

# The committed ratchet: measurement name -> best milliseconds ever recorded.
BASELINE_PATH = _PERF_DIR / "perf_baseline.json"

# Every run, appended. The baseline says what we hold ourselves to; the log says
# what actually happened, so a regression can be traced to a commit.
HISTORY_PATH = _PERF_DIR / "history.jsonl"

# How much worse than the baseline a run may be before it fails.
#
# This is a JITTER allowance, not a slowdown allowance: a laptop running a build
# in another window genuinely produces slower numbers, and a check that fails on
# that gets switched off, which is worse than no check. It does NOT accumulate —
# the baseline itself never moves up, so this tolerance is measured against the
# best time forever, not against last week's slightly-worse time.
TOLERANCE = 1.35

# A run must beat the baseline by this much to tighten it. Without a margin the
# baseline would chase the luckiest sample on the fastest machine and every
# other machine would fail forever.
TIGHTEN_MARGIN = 0.90

# Below this, scheduling noise dwarfs any change worth acting on.
NOISE_FLOOR_MS = 25.0


def _commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=5, cwd=_PERF_DIR,
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _tightening_allowed() -> bool:
    """Only write a baseline file when FICHERO_PERF_TIGHTEN=1."""
    return os.environ.get("FICHERO_PERF_TIGHTEN") == "1"


def _load_baseline(unit: str = "ms") -> dict[str, float]:
    """Every entry recorded in `unit`. One file, several dimensions.

    An entry carries exactly one unit key, so asking for "mb" cannot
    accidentally read a millisecond entry as megabytes — a mix-up that would
    set a bar in the wrong scale and then hold everyone to it forever.
    """
    if not BASELINE_PATH.exists():
        return {}
    try:
        data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        # Fail loudly: a corrupt ratchet silently becomes no ratchet.
        raise AssertionError(
            f"{BASELINE_PATH} is not valid JSON. The performance ratchet cannot "
            f"run without it — restore it from git rather than deleting it, or "
            f"every measurement starts over at whatever today's machine manages."
        ) from None
    return {
        k: float(v[unit])
        for k, v in data.items()
        if isinstance(v, dict) and unit in v
    }


def _write_baseline(name: str, value: float, note: str, unit: str = "ms") -> None:
    """Read-modify-write the ratchet, atomically.

    Two pytest processes can run this suite at once — the gate's perf leg and
    someone running the file directly, which happened while this was being
    built. A plain write_text there interleaves and can leave the ratchet
    truncated or missing another measurement's entry, and a lost ratchet is a
    silently absent guardrail.

    os.replace is atomic on POSIX, so a reader sees the old file or the new one
    and never a half-written one. This still cannot merge two simultaneous
    writers perfectly — last writer wins for the whole file — but it can no
    longer corrupt it, and both writers are recording the same measurements.
    """
    if not _tightening_allowed():
        return
    data: dict = {}
    if BASELINE_PATH.exists():
        try:
            data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    data[name] = {unit: round(value, 1), "commit": _commit(), "note": note}
    tmp = BASELINE_PATH.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, BASELINE_PATH)


def _append_history(name: str, value: float, verdict: str, unit: str = "ms") -> None:
    row = {"name": name, unit: round(value, 2), "commit": _commit(), "verdict": verdict}
    with HISTORY_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")


def _another_perf_run_is_active() -> bool:
    """Is a second perf suite running right now?

    `gate` serialises its legs under a global lock, so the gate's own perf run
    has the machine. A run started OUTSIDE that lock does not — and one was,
    while this was being built: two pytest processes on tests/perf at ~140% CPU
    each, both writing the same baseline.

    Numbers measured under that contention are wrong in the sticky direction. A
    ratchet keeps the best time forever, so one bad baseline is a bar nobody can
    meet and one lucky baseline is a bar that hides real regressions.
    """
    try:
        out = subprocess.run(
            ["pgrep", "-f", "pytest.*tests/perf"],
            capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return False  # cannot tell -> do not block the suite
    pids = {p for p in out.stdout.split() if p.strip() and p.strip() != str(os.getpid())}
    return len(pids) > 1


def record(name: str, ms: float) -> None:
    """Hold `name` to its best-ever time, and tighten when it beats it.

    `name` is the stable identity of a measurement. Rename it and its ratchet
    resets to whatever the next run happens to manage — so don't.
    """
    if _another_perf_run_is_active():
        # Measure, report, record NOTHING. A contended number must not become
        # the bar in either direction.
        print(
            f"\n[perf] {name}: {ms:.1f} ms — NOT recorded: another perf run is "
            f"active, so this machine was shared and the number is unreliable. "
            f"Run `gate perf` (which takes the gate lock) to record."
        )
        return

    if os.environ.get("FICHERO_PERF_NO_HISTORY") == "1":
        # For a machine already known to be thrashing. Records nothing: a bad
        # number must never become the baseline, and a lucky one must not
        # either.
        print(f"\n[perf] {name}: {ms:.1f} ms (ratchet disabled)")
        return

    baseline = _load_baseline().get(name)

    if baseline is None:
        _write_baseline(name, ms, "first recorded run")
        _append_history(name, ms, "baseline")
        print(f"\n[perf] {name}: {ms:.1f} ms — baseline set")
        return

    ceiling = baseline * TOLERANCE

    if ms > ceiling and ms > NOISE_FLOOR_MS:
        _append_history(name, ms, "REGRESSION")
        raise AssertionError(
            f"{name} took {ms:.1f} ms; the best recorded is {baseline:.1f} ms "
            f"(ceiling {ceiling:.1f} ms with jitter allowance).\n"
            f"\n"
            f"This is a RATCHET, not a budget — it does not care that the number "
            f"is under some absolute limit. Fichero is meant to get faster over "
            f"time, so a slower run has to be a decision someone makes on purpose.\n"
            f"\n"
            f"If the machine was busy, re-run on a quiet one.\n"
            f"If this is a REAL and accepted slowdown, raise the entry for "
            f"'{name}' in {BASELINE_PATH.name} and say in the note what bought "
            f"the time."
        )

    if ms < baseline * TIGHTEN_MARGIN:
        _write_baseline(name, ms, f"tightened from {baseline:.1f} ms")
        _append_history(name, ms, "tightened")
        print(
            f"\n[perf] {name}: {ms:.1f} ms — FASTER than {baseline:.1f} ms. "
            f"Ratchet tightened; this is the bar now."
        )
        return

    _append_history(name, ms, "ok")
    print(f"\n[perf] {name}: {ms:.1f} ms (best {baseline:.1f} ms)")


class _Measurement:
    """One timed block. `ms` is readable afterwards for an extra assertion."""

    __slots__ = ("name", "ms", "_start")

    def __init__(self, name: str) -> None:
        self.name = name
        self.ms = 0.0
        self._start = 0.0

    def __enter__(self) -> "_Measurement":
        self._start = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.ms = (time.perf_counter() - self._start) * 1000
        # A failing test's timing is meaningless — it may not have done the
        # work. Record nothing and let the real failure through.
        if exc_type is None:
            record(self.name, self.ms)
        return False


def measure(name: str) -> _Measurement:
    """Time a block and hold it to its best-ever result.

    Perf is a property of a piece of behaviour, not a separate suite. Any test
    anywhere can put its own slow part under the ratchet:

        def test_listing_entities(perf, client):
            with perf("entities.list.full"):
                r = client.get("/api/entities?limit=500")
            assert r.status_code == 200

    The name is the measurement's identity across runs and must be stable —
    rename it and its ratchet silently starts over at whatever today's machine
    manages. Prefer `area.thing` so related measurements sort together.
    """
    return _Measurement(name)


# ---------------------------------------------------------------------------
# Every test, automatically
# ---------------------------------------------------------------------------
#
# `measure()` above is for a named slice inside a test. This is the blunt
# version Daniel asked for: EVERY test is timed and held to its best, so a
# slowdown shows up in whatever suite you happen to be running rather than
# waiting for the perf leg.
#
# Two things make that affordable:
#
#   * Only tests above the noise floor are kept. Most of ~7,500 tests run in
#     single-digit milliseconds where scheduling noise dwarfs any real change,
#     and recording them would be thousands of meaningless bars.
#   * Everything is collected in memory and written ONCE at session end. The
#     per-measurement path shells out to git and rewrites a JSON file; doing
#     that per test would cost more than the tests.

_session: dict[str, float] = {}


def note_test_duration(nodeid: str, seconds: float) -> None:
    """Remember one test's duration. Cheap: a dict write."""
    ms = seconds * 1000
    if ms < NOISE_FLOOR_MS:
        return
    # Keep the FASTEST observation within a session: a parametrised test or a
    # retry should be judged on its best, same as across sessions.
    key = f"test::{nodeid}"
    if ms < _session.get(key, float("inf")):
        _session[key] = ms


def flush_session() -> list[str]:
    """Compare everything collected, tighten what improved, write once.

    Returns human-readable regression lines — empty when all is well. The
    caller decides whether that fails the run, because "is a slow test a
    failure?" is a policy question and this module only measures.
    """
    entries = dict(_session)
    _session.clear()
    if not entries or os.environ.get("FICHERO_PERF_NO_HISTORY") == "1":
        return []
    if _another_perf_run_is_active():
        return []

    baseline = _load_baseline()
    commit = _commit()
    regressions: list[str] = []
    data: dict = {}
    if BASELINE_PATH.exists():
        try:
            data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}

    changed = False
    for name, ms in sorted(entries.items()):
        best = baseline.get(name)
        if best is None:
            data[name] = {"ms": round(ms, 1), "commit": commit, "note": "first recorded run"}
            changed = True
        elif ms > best * TOLERANCE:
            regressions.append(
                f"{name}: {ms:.0f} ms vs best {best:.0f} ms ({ms / best:.1f}x)"
            )
        elif ms < best * TIGHTEN_MARGIN:
            data[name] = {
                "ms": round(ms, 1), "commit": commit,
                "note": f"tightened from {best:.1f} ms",
            }
            changed = True

    if changed and _tightening_allowed():
        tmp = BASELINE_PATH.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, BASELINE_PATH)

    return regressions


# ---------------------------------------------------------------------------
# Query-count ratchet: the same idea, held EXACTLY (#4443)
# ---------------------------------------------------------------------------
#
# A timing needs TOLERANCE and a NOISE_FLOOR because a busy machine genuinely
# produces a slower number for identical work. A SQL query count does not: the
# same request against the same code issues the same number of queries
# whether the machine is quiet or thrashing under an Xcode build. So this
# ratchet has none of that — a count that rises by even one query is a
# regression, full stop, because nothing about the environment can explain it
# away. That is also why it needs no `measure()`-style timer: `count` is
# supplied already-computed (see `fichero_server.core.duckdb_session`, which
# counts `execute`/`executemany` calls on the one chokepoint every server
# connection is created through).
#
# Same baseline file as the timing ratchet — the measurement name is the
# identity either way, and a "count" entry can't collide with an "ms" entry
# because each measurement name is used for only one kind of value.

_query_session: dict[str, int] = {}


def _load_count_baseline() -> dict[str, int]:
    if not BASELINE_PATH.exists():
        return {}
    try:
        data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise AssertionError(
            f"{BASELINE_PATH} is not valid JSON. The query-count ratchet cannot "
            f"run without it — restore it from git rather than deleting it."
        ) from None
    return {k: int(v["count"]) for k, v in data.items() if isinstance(v, dict) and "count" in v}


def note_query_count(name: str, count: int) -> None:
    """Remember one request's SQL query count. Cheap: a dict write.

    `name` is `queries.<method>.<route>` — the endpoint's stable identity.
    Multiple hits to the same endpoint in one session (different tests,
    different fixture sizes) are judged on the FEWEST queries it was capable
    of, same "best-ever" semantics as the timing ratchet: correct, query-count
    stable code issues the same count regardless of row count, so this only
    ever picks up real variation when the count is not actually stable — e.g.
    an N+1 whose count depends on how many rows a particular test seeded.
    """
    key = name
    if count < _query_session.get(key, float("inf")):
        _query_session[key] = count


def flush_query_session() -> list[str]:
    """Compare every recorded endpoint once, tighten what improved, write once.

    Returns human-readable regression lines — empty when all is well. No
    TOLERANCE, no NOISE_FLOOR: `count > best` is always a regression here.
    """
    entries = dict(_query_session)
    _query_session.clear()
    if not entries or os.environ.get("FICHERO_PERF_NO_HISTORY") == "1":
        return []

    baseline = _load_count_baseline()
    commit = _commit()
    regressions: list[str] = []
    data: dict = {}
    if BASELINE_PATH.exists():
        try:
            data = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}

    changed = False
    for name, count in sorted(entries.items()):
        best = baseline.get(name)
        if best is None:
            data[name] = {"count": count, "commit": commit, "note": "first recorded run"}
            changed = True
        elif count > best:
            regressions.append(f"{name}: {count} queries vs best {best}")
        elif count < best:
            data[name] = {
                "count": count, "commit": commit,
                "note": f"tightened from {best} queries",
            }
            changed = True

    if changed and _tightening_allowed():
        tmp = BASELINE_PATH.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, BASELINE_PATH)

    return regressions

# Peak memory (#4440)
# ---------------------------------------------------------------------------
#
# Memory is the failure that actually stops work here: the disk filled mid-gate
# on 2026-07-30, XCUITests have hit 56 GB, and builds shed under swap pressure
# and return exit 65 with green tests. So it gets the same treatment as elapsed
# time — held to its best ever, tightening on its own — as a VALUE ALONGSIDE the
# timing in the same baseline file, not a second system that can drift from it.
#
# WHY THIS IS SESSION-LEVEL, AND NOT PER TEST
#
# `ru_maxrss` is the high-water mark of the whole PROCESS, and a high-water mark
# only ever goes up. Read it after each test and every later test inherits the
# peak of every earlier one: test #4000 gets charged for the fixture that test
# #12 allocated, and the resulting number is not that test's memory — it is the
# suite's, wearing that test's name. It would look per-test, sort per-test, and
# be wrong per-test, which is worse than not having it, because a wrong number
# gets acted on.
#
# The honest measurement available without a per-test subprocess is therefore
# the peak of the RUN. That is what this records, and the measurement is NAMED
# `mem::session::<scope>` so the granularity is visible at every place the
# number is read — baseline file, history log, failure message.
#
# `<scope>` is the set of paths pytest was invoked on. A run of one test file
# and a run of the whole suite have genuinely different peaks, and sharing one
# bar between them would mean the narrow run tightens to a number the full suite
# can never meet. Different scope, different bar.
#
# What IS attributed per test is the point at which the high-water mark last
# ADVANCED (`peak_test_hint`). That is a pointer to where to look, not a
# measurement of that test, and it is reported as such.

# RSS jitter is smaller than wall-clock jitter — no scheduler, no other
# process's cache — but the allocator does not return pages predictably, so
# some allowance is still needed. As with time, this does NOT accumulate: it is
# measured against the best ever, not against last run.
MEM_TOLERANCE = 1.20

# A run must beat the bar by this much to tighten it.
MEM_TIGHTEN_MARGIN = 0.95

# A bare interpreter with pytest loaded is already tens of megabytes. Below
# this, a "2x regression" is interpreter startup noise.
MEM_NOISE_FLOOR_MB = 64.0

# Set by note_test_memory; read for the report. Not a ratchet.
_mem_peak_mb = 0.0
_mem_peak_test = ""


def cpu_seconds() -> float:
    """This process's CPU time (user + system) in seconds: what a step cost the processor, not the clock."""
    import resource

    usage = resource.getrusage(resource.RUSAGE_SELF)
    return usage.ru_utime + usage.ru_stime


# Providers that run on this machine: a call to anything else is a cloud call.
LOCAL_PROVIDERS = ("local", "mlx", "kraken", "ollama")


class StepMetrics:
    """What one block cost: SQL statements, cloud calls, tokens, CPU, peak RSS and wall time (`step_metrics`).

    SQL, cloud calls and tokens are deterministic for the same work; CPU, RSS and wall time are noisy, so a ratchet
    holds the first three exactly and the others to a margin."""

    def __init__(self) -> None:
        self.sql = 0
        self.cloud_calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.cpu_s = 0.0
        self.wall_s = 0.0
        self.peak_rss_mb: float | None = None

    def as_row(self) -> dict:
        return dict(vars(self))


@contextlib.contextmanager
def step_metrics():
    """Measure the block's work on every connection and thread (`FICHERO_STEP_COUNTING=1`, set by tests/perf/conftest.py); the numbers are read from the yielded `StepMetrics` after it exits."""
    from fichero_server.core.duckdb_session import count_statements_everywhere
    from fichero_server.llm import collect_usage

    out = StepMetrics()
    started, cpu = time.perf_counter(), cpu_seconds()
    with count_statements_everywhere() as sql, collect_usage() as usage:
        try:
            yield out
        finally:
            out.sql = sql.count
            out.cloud_calls = sum(1 for u in usage if not str(u.get("provider") or "").startswith(LOCAL_PROVIDERS))
            out.input_tokens = sum(int(u.get("input_tokens") or 0) for u in usage)
            out.output_tokens = sum(int(u.get("output_tokens") or 0) for u in usage)
            out.cpu_s = cpu_seconds() - cpu
            out.wall_s = time.perf_counter() - started
            out.peak_rss_mb = peak_rss_mb()


def peak_rss_mb() -> float | None:
    """This process's peak RSS in MB, or None when it cannot be known.

    None is the whole point of this function's shape. A guardrail that cannot
    measure must not return a number that reads like a good one — "I could not
    look" and "I looked and it was fine" have to be different answers, or the
    day the instrument breaks is the day the ratchet silently stops existing.

    Two ways it goes blind, both real:

      * `resource` is POSIX-only, and `getrusage` can be refused inside a
        sandbox. Then there is no number at all.
      * `ru_maxrss` is BYTES on macOS and KILOBYTES on Linux. Getting that
        backwards is a 1024x error in either direction — a bar nobody can meet,
        or one nothing can fail. So the result is sanity-checked against a floor
        no live Python process can be under, and a value below it is treated as
        "the unit is wrong", not as a very lean run.
    """
    try:
        import resource

        raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except (ImportError, OSError, ValueError, AttributeError):
        return None
    if raw <= 0:
        return None
    mb = raw / (1024 * 1024) if sys.platform == "darwin" else raw / 1024
    # No process running pytest is under a megabyte. If this says so, the unit
    # is wrong, and a wrong unit must read as blindness rather than as a record.
    return mb if mb >= 1.0 else None


def note_test_memory(nodeid: str) -> None:
    """Remember which test the process high-water mark last advanced during.

    NOT that test's memory footprint — the mark is process-wide and monotonic,
    so this only ever names the FIRST test to reach a given level. It is a
    pointer for a human deciding where to look, and it is reported with that
    caveat attached. The ratcheted number is the session peak.

    Cheap: one syscall.
    """
    global _mem_peak_mb, _mem_peak_test
    mb = peak_rss_mb()
    if mb is not None and mb > _mem_peak_mb:
        _mem_peak_mb = mb
        _mem_peak_test = nodeid


def peak_test_hint() -> tuple[float, str]:
    """(peak MB seen, the test it last advanced during). Empty if never noted."""
    return _mem_peak_mb, _mem_peak_test


def flush_session_memory(scope: str) -> tuple[list[str], str]:
    """Hold this run's peak RSS to its best ever, and tighten when it beats it.

    Returns `(regression lines, status)`. Status is one of:

      * `"measured"`        — a real number was taken and judged.
      * `"skipped: ..."`    — deliberately not recorded (a shared machine, or
                              the ratchet switched off). Nothing was learned,
                              and nothing was written in either direction.
      * `"blind: ..."`      — the measurement could not be taken AT ALL.

    The caller must give `blind` a different exit code from a regression.
    "I could not measure" reported as success is how a guardrail stops existing
    without anyone noticing: it keeps printing green from the day it breaks.
    """
    # The deliberate opt-outs come FIRST. Someone who switched the ratchet off,
    # or who is sharing the machine, has already decided not to learn anything
    # this run — reporting a broken instrument at them would be a false alarm on
    # a run that was never going to record.
    if os.environ.get("FICHERO_PERF_NO_HISTORY") == "1":
        return [], "skipped: ratchet disabled (FICHERO_PERF_NO_HISTORY=1)"
    if _another_perf_run_is_active():
        return [], (
            "skipped: another perf run is active, so this machine was shared "
            "and the peak includes someone else's work"
        )

    mb = peak_rss_mb()
    if mb is None:
        return [], (
            "blind: peak RSS could not be read on this platform "
            f"({sys.platform}), or the value was outside any plausible range. "
            "The memory ratchet measured NOTHING this run — this is not a pass."
        )

    name = f"mem::session::{scope}"
    best = _load_baseline("mb").get(name)

    if best is None:
        _write_baseline(name, mb, "first recorded run", unit="mb")
        _append_history(name, mb, "baseline", unit="mb")
        return [], "measured"

    if mb > best * MEM_TOLERANCE and mb > MEM_NOISE_FLOOR_MB:
        _append_history(name, mb, "REGRESSION", unit="mb")
        _, hint = peak_test_hint()
        line = (
            f"{name}: {mb:.0f} MB peak vs best {best:.0f} MB ({mb / best:.1f}x)"
        )
        if hint:
            line += f"\n      high-water mark last advanced during {hint}"
            line += "\n      (process-wide and monotonic — a place to start, not that test's cost)"
        return [line], "measured"

    if mb < best * MEM_TIGHTEN_MARGIN:
        _write_baseline(name, mb, f"tightened from {best:.0f} MB", unit="mb")
        _append_history(name, mb, "tightened", unit="mb")
        return [], "measured"

    _append_history(name, mb, "ok", unit="mb")
    return [], "measured"
