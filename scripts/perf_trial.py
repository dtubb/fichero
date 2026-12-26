#!/usr/bin/env python3
"""The segment editor's speed trial: is this recorded run a pass? (slice 12, #4940)

    python scripts/perf_trial.py <results.json> [--baseline scripts/perf_trial_baseline.json] [--update]

The trial is a HARD GATE on the editor (`segment-editor.md`, "Slice 12: the speed trial,
and how it is measured"). This script is the METHOD that section writes down, so two people
following it reach the same answer. It does not take measurements -- the app's trial harness
and the engine's latency test do -- it decides whether what they recorded counts, and what it
says.

Every rule below has a measurement mistake from this programme behind it: a cause named from
one run, a 13% "regression" that was noise, a figure quoted from a comment.

Results file (one measurement):

    {
      "measurement": "frame" | "edit-undo" | "engine-edit-undo",
      "fixture": "<the committed fixture's name>",
      "shape_count": 20000,
      "machine": {"model": "iPhone12,8", "os": "iOS 26.0", "build_configuration": "Release"},
      "thermal_state": "nominal" | "fair" | "serious" | "critical" | null,
      "idle": true,
      "date": "2026-09-27",
      "runs": [ {"values_ms": [...], "peak_memory_mb": 412.0}, ... ],   # the FIRST is cold
      "memory_by_shape_count": {"5000": 300.0, "20000": 330.0}          # optional
    }

For `frame`, `values_ms` is every frame's duration in the run; for `edit-undo`, one value per
edit-and-undo in the run.

Verdicts, never collapsed:

* PASS         -- measured, idle, conclusive, inside the gate, not worse than the baseline.
* FAIL         -- measured properly and outside the gate, a regression, or memory growing
                  with the shape count.
* INCONCLUSIVE -- the five runs disagree by more than a tenth of their median. The answer is
                  more runs or a quieter machine, NEVER the best of the five.
* VOID         -- throttled or busy. Neither pass nor fail: recording it as a failure sends
                  somebody to optimise code that was never slow.
* REFUSED      -- the result cannot be read: no thermal state, no machine, a Debug build, too
                  few runs. A gate that cannot read its input fails rather than passing quietly.

Exit status: 0 PASS; 1 FAIL, INCONCLUSIVE or REFUSED; 2 VOID.

The `perf` rung's measures (#6600, `dev-workflows.quality.perf-method`) use the SAME method through `judge_measure`:

    {"measure": "wall_ms" | "cpu_ms" | "peak_rss_mb" | "body_count" | "hang_count" | "leak_count" | "disk_kib",
     "scenario": "<test or action name>", "machine": {"model": "Mac16,10"}, "thermal_state": "nominal", "idle": true,
     "runs": [{"value": 41.0, "cold": true}, {"value": 12.0}, {"value": 12.1}, {"value": 11.9}]}      # the first is cold

checked against a baseline file `{"tolerances": {<measure>: <fraction>}, "figures": {"<measure>|<scenario>|<model>": {"median": N}}}`.
The tolerance of every measure is written in that file, never in code; a measure with none there is REFUSED naming it.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: The RULED numbers (segment-editor.md), not reopened here. Changing one is an edit to this
#: file in a reviewed commit -- the trial may conclude a target is WRONG, with its
#: measurements, but it may never pass by lowering one quietly.
GATES_MS = {
    # Sixty frames a second: 16.7 ms per frame, on the WORST frame -- a mean hides exactly
    # the dropped frame a person feels.
    "frame": 1000 / 60,
    # One edit through the engine and system undo in under a tenth of a second.
    "edit-undo": 100.0,
    # The ENGINE'S share of that: the edit and its undo through the HTTP stack, measured on
    # the Mac. A necessary condition, not the gate -- the app's UndoManager and redraw come on
    # top -- so it is its own measurement, against the same budget.
    "engine-edit-undo": 100.0,
}
#: Which build a measurement must be taken on. The app's numbers are a Release build; the
#: engine has no Release/Debug, and saying "Release" for it would be a false label.
BUILD_REQUIRED = {"frame": "Release", "edit-undo": "Release", "engine-edit-undo": "engine"}
#: Runs after the cold one.
RUNS = 5
#: The five runs may disagree by this fraction of their median and still be one answer.
NOISE = 0.10
THROTTLED = {"serious", "critical"}
READABLE_THERMAL = {"nominal", "fair", *THROTTLED}
#: Memory "grows in proportion to the count" when the peak at 20,000 shapes is at least this
#: fraction of the way from flat (x1) to proportional (x4): x2.5 or more FAILS. Ruled by the
#: maintainer 2026-09-27, as is the edit gate deciding on the WORST run.
PROPORTIONAL_FRACTION = 0.5
DEFAULT_BASELINE = Path(__file__).with_name("perf_trial_baseline.json")
#: The rung's measures (`perf-method`): which ones exist. What each may drift by is NOT here: it is `tolerances` in the baseline file.
MEASURES = ("wall_ms", "cpu_ms", "peak_rss_mb", "body_count", "hang_count", "leak_count", "disk_kib")
#: Warm runs a batch takes after the cold one (five a night).
BATCH_WARM_RUNS = 3
#: A run under `fair` or worse is VOID for these (the trial above voids only `serious`: its gate is a frame budget, not a ratchet).
MEASURE_VOID_THERMAL = {"fair", *THROTTLED}


@dataclass
class Verdict:
    status: str
    reasons: list[str] = field(default_factory=list)
    median_ms: float | None = None
    worst_ms: float | None = None
    median: float | None = None  # a `judge_measure` figure, in the measure's own unit

    @property
    def exit_code(self) -> int:
        return {"PASS": 0, "VOID": 2}.get(self.status, 1)


def baseline_key(result: dict[str, Any]) -> str:
    machine = result.get("machine") or {}
    return f"{result.get('measurement')}|{machine.get('model')}|{result.get('fixture')}"


def judge(result: dict[str, Any], baseline: dict[str, Any] | None = None) -> Verdict:
    """The verdict on one recorded measurement."""
    refused = _unreadable(result)
    if refused:
        return Verdict("REFUSED", refused)

    thermal = result["thermal_state"]
    if thermal in THROTTLED or result.get("idle") is not True:
        why = f"thermal state {thermal!r}" if thermal in THROTTLED else "the machine was not idle"
        return Verdict("VOID", [f"{why}: neither a pass nor a fail -- rerun on a quiet, cool machine"])

    measured = result["runs"][1:]  # the first run is cold, and discarded
    per_run = [max(run["values_ms"]) for run in measured]
    median = statistics.median(per_run)
    worst = max(per_run)
    verdict = Verdict("PASS", median_ms=median, worst_ms=worst)

    spread = (max(per_run) - min(per_run)) / median if median else 0.0
    if spread > NOISE:
        verdict.status = "INCONCLUSIVE"
        verdict.reasons.append(
            f"the {RUNS} runs disagree by {spread:.0%} of their median (limit {NOISE:.0%}): "
            "more runs or a quieter machine, never the best of the five"
        )
        return verdict

    gate = GATES_MS[result["measurement"]]
    if worst > gate:
        verdict.status = "FAIL"
        verdict.reasons.append(
            f"worst {worst:.2f} ms is over the {gate:.2f} ms gate (median {median:.2f} ms)"
        )

    growth = _memory_growth(result)
    if growth:
        verdict.status = "FAIL"
        verdict.reasons.append(growth)

    entry = (baseline or {}).get(baseline_key(result))
    if entry is None:
        verdict.reasons.append("no baseline for this measurement, machine and fixture: recorded, not compared")
    elif median > entry["median_ms"] * (1 + NOISE):
        verdict.status = "FAIL"
        verdict.reasons.append(
            f"median {median:.2f} ms regressed past the baseline {entry['median_ms']:.2f} ms "
            f"(measured {entry.get('date')} on {entry.get('os')}) by more than the {NOISE:.0%} noise band"
        )
    elif median < entry["median_ms"] * (1 - NOISE):
        verdict.reasons.append(
            f"median {median:.2f} ms improves on the baseline {entry['median_ms']:.2f} ms: update the "
            "baseline IN THE SAME COMMIT as the change that earned it (--update)"
        )
    return verdict


def measure_key(result: dict[str, Any]) -> str:
    """A figure is keyed by measure, scenario AND machine model: the M4's, the Air's and the iMac's never compare."""
    return f"{result.get('measure')}|{result.get('scenario')}|{(result.get('machine') or {}).get('model')}"


def compare(median: float, entry: dict[str, Any] | None, tolerance: float, key: str = "") -> tuple[str, str]:
    """(status, reason) of one median against its baseline entry at a stated tolerance. A baseline may only fall: a better
    median is printed as the figure to lower the file to. PASS with no entry means recorded, not compared."""
    if entry is None:
        return "PASS", f"no baseline for {key}: recorded, not compared"
    base = float(entry["median"])
    if median > base * (1 + tolerance):
        over = (median / base - 1) if base else float("inf")
        return "FAIL", f"{key}: median {median:g} is over the baseline {base:g} by {over:.1%} (tolerance {tolerance:.0%})"
    if median < base:
        return "PASS", f"{key}: median {median:g} is under the baseline {base:g}: lower the file to it in this batch"
    return "PASS", ""


def judge_figures(rows: list[tuple[str, str, float]], baseline: dict[str, Any], model: str, out: dict[str, Any]) -> None:
    """Judge (measure, scenario, value) rows against the baseline's `tolerances` and `{"median": x}` figures keyed `measure|scenario|model`,
    adding to `out` ({ok, reds, falls, recorded}): a measure with no tolerance is REFUSED, a first figure is recorded (never red), a worse one is
    red, a better one says to lower the file. `disk_kib` has no recorded figure: nothing may be left behind unless the baseline says so."""
    tol = baseline.get("tolerances") or {}
    for measure, scenario, value in rows:
        if measure not in tol:
            out["ok"] = False
            out["reds"].append(f"REFUSED: no tolerance for {measure} in the baseline file")
            continue
        key = f"{measure}|{scenario}|{model}"
        entry = (baseline.get("figures") or {}).get(key)
        if entry is None and measure != "disk_kib":
            out["recorded"][key] = {"median": float(value)}
        if measure == "disk_kib" and entry is None:
            entry = {"median": 0}
        status, reason = compare(float(value), entry, float(tol[measure]), key)
        if status == "FAIL":
            out["ok"] = False
            out["reds"].append(f"{reason} on {model}" if measure != "disk_kib" else
                               f"{scenario}: {value:g} KiB left behind with no declared output (baseline "
                               f"{(baseline.get('figures') or {}).get(key, {}).get('median', 0):g}) on {model}")
        elif "lower the file" in reason:
            out["falls"].append(reason)


def judge_measure(result: dict[str, Any], baseline: dict[str, Any] | None) -> Verdict:
    """The verdict on one rung measure by the trial's method: the cold run discarded, the median of the warm runs, a throttled or
    busy machine VOID, runs that disagree by a tenth of their median INCONCLUSIVE (never best-of), an unreadable input REFUSED,
    every figure keyed by machine model, the tolerance read from the baseline file."""
    problems = []
    if result.get("measure") not in MEASURES:
        problems.append(f"measure must be one of {list(MEASURES)}")
    if not result.get("scenario"):
        problems.append("no scenario named")
    if not (result.get("machine") or {}).get("model"):
        problems.append("a number with no machine model beside it cannot be compared")
    if result.get("thermal_state") not in READABLE_THERMAL:
        problems.append("the thermal state could not be read, and a gate that cannot read its input fails")
    runs = result.get("runs") or []
    if len(runs) < BATCH_WARM_RUNS + 1:
        problems.append(f"{len(runs)} run(s): one cold run and {BATCH_WARM_RUNS} warm runs are required")
    elif not runs[0].get("cold") or any(r.get("cold") for r in runs[1:]):
        problems.append("the first run must be the cold one, flagged cold, and the only one: a median that includes it is refused by shape")
    tolerances = (baseline or {}).get("tolerances") or {}
    if result.get("measure") in MEASURES and result["measure"] not in tolerances:
        problems.append(f"no tolerance for {result['measure']} in the baseline file: a tolerance is stated per measure there, never in code")
    if problems:
        return Verdict("REFUSED", problems)
    if result["thermal_state"] in MEASURE_VOID_THERMAL or result.get("idle") is not True:
        why = f"thermal state {result['thermal_state']!r}" if result["thermal_state"] in MEASURE_VOID_THERMAL else "the machine was not idle"
        return Verdict("VOID", [f"{why}: neither a pass nor a fail -- rerun on a quiet, cool machine"])
    warm = [float(r["value"]) for r in runs[1:]]
    median = statistics.median(warm)
    verdict = Verdict("PASS", median=median)
    spread = (max(warm) - min(warm)) / median if median else (float("inf") if max(warm) != min(warm) else 0.0)
    if spread > NOISE:
        verdict.status = "INCONCLUSIVE"
        verdict.reasons.append(f"the warm runs disagree by {spread:.0%} of their median (limit {NOISE:.0%}): re-run once, never the best of them")
        return verdict
    key = measure_key(result)
    status, reason = compare(median, ((baseline or {}).get("figures") or {}).get(key), float(tolerances[result["measure"]]), key)
    verdict.status = status
    if reason:
        verdict.reasons.append(reason)
    return verdict


def _unreadable(result: dict[str, Any]) -> list[str]:
    problems = []
    if result.get("measurement") not in GATES_MS:
        problems.append(f"measurement must be one of {sorted(GATES_MS)}")
    machine = result.get("machine") or {}
    missing = [k for k in ("model", "os", "build_configuration") if not machine.get(k)]
    if missing:
        problems.append(f"a number with no machine beside it cannot be compared: missing {missing}")
    elif machine["build_configuration"] != BUILD_REQUIRED.get(result.get("measurement"), "Release"):
        wanted = BUILD_REQUIRED.get(result.get("measurement"), "Release")
        problems.append(f"{machine['build_configuration']} is not the product: measure a {wanted} build")
    if not result.get("fixture"):
        problems.append("no fixture named: a result must say which committed page it measured")
    if result.get("thermal_state") not in READABLE_THERMAL:
        problems.append("the thermal state could not be read, and a gate that cannot read its input fails")
    runs = result.get("runs") or []
    if len(runs) < RUNS + 1:
        problems.append(f"{len(runs)} run(s): one cold run and {RUNS} measured runs are required")
    elif any(not run.get("values_ms") for run in runs):
        problems.append("a run with no values")
    return problems


def _memory_growth(result: dict[str, Any]) -> str | None:
    """Peak memory must not scale with the page's shape count (`source.perf.memory-growth`)."""
    by_count = {int(k): float(v) for k, v in (result.get("memory_by_shape_count") or {}).items()}
    if 5000 not in by_count or 20000 not in by_count or by_count[5000] <= 0:
        return None
    factor = by_count[20000] / by_count[5000]
    line = 1 + PROPORTIONAL_FRACTION * (20000 / 5000 - 1)
    if factor >= line:
        return (
            f"peak memory grows x{factor:.2f} from 5,000 to 20,000 shapes -- in proportion to the "
            f"count (line x{line:.2f}), whatever the absolute figure"
        )
    return None


def _record(result: dict[str, Any], verdict: Verdict) -> dict[str, Any]:
    machine = result["machine"]
    return {
        "median_ms": round(verdict.median_ms or 0.0, 3),
        "worst_ms": round(verdict.worst_ms or 0.0, 3),
        "machine": machine["model"],
        "os": machine["os"],
        "build_configuration": machine["build_configuration"],
        "fixture": result["fixture"],
        "shape_count": result.get("shape_count"),
        "date": result.get("date"),
        "peak_memory_mb": max((run.get("peak_memory_mb") or 0.0) for run in result["runs"][1:]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("results", type=Path)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--update", action="store_true", help="write this PASS into the baseline")
    args = parser.parse_args(argv)

    result = json.loads(args.results.read_text(encoding="utf-8"))
    if "measure" in result:  # the rung's shape (judge_measure); --baseline names a file of the rung's form
        verdict = judge_measure(result, json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline.exists() else None)
        print(f"{verdict.status}  {measure_key(result)}  median {verdict.median}")
        for reason in verdict.reasons:
            print(f"  {reason}")
        return verdict.exit_code
    baseline = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline.exists() else {}
    verdict = judge(result, baseline)

    print(f"{verdict.status}  {baseline_key(result)}")
    if verdict.median_ms is not None:
        gate = GATES_MS.get(result.get("measurement"), float("nan"))
        print(f"  median {verdict.median_ms:.2f} ms, worst {verdict.worst_ms:.2f} ms, gate {gate:.2f} ms")
    for reason in verdict.reasons:
        print(f"  {reason}")

    if args.update:
        if verdict.status != "PASS":
            print("  --update refused: only a PASS goes into the baseline", file=sys.stderr)
            return 1
        baseline[baseline_key(result)] = _record(result, verdict)
        args.baseline.write_text(json.dumps(baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"  baseline updated: {args.baseline}")
    return verdict.exit_code


if __name__ == "__main__":
    sys.exit(main())
