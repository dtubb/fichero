"""Engine benchmark: the five workloads over the benchmark corpus, judged against a baseline (#8263, folded into #8272).

  python -m fichero_server.evaluation.engine_bench --corpus DIR --baseline FILE.json --history FILE.jsonl

Prints one PERF-RESULT line last ({ok, reds, void, rows, ...}) and appends one record to the history file. Counted figures and quality
are judged on any machine; timed figures (seconds_per_page, p95_s, peak_rss_mb) only on an idle Mac that is not fair or worse thermally, else the run is VOID."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable

from fichero_server.workflows.transcription_accuracy import character_error_rate

# needs REPO/scripts/perf_trial.py at run time: it runs from a checkout, never from the app bundle
REPO = Path(__file__).resolve().parents[4]
HISTORY_KEEP = 1000  # the history file keeps its newest records

# workload -> the quality figure its readings are scored by
WORKLOADS = {"kraken": "cer", "mlx": "cer", "cloud-replay": "cer", "entities": "f1", "embed": "recall_at_5"}


def entity_f1(truth: list[dict], found: list[dict]) -> float:
    """Multiset F1 over (label, text) pairs; two empty sides score 1."""
    want, got = Counter((e["label"], e["text"]) for e in truth), Counter((e["label"], e["text"]) for e in found)
    hit = sum((want & got).values())
    if not want and not got:
        return 1.0
    return 0.0 if not hit else 2 * hit / (sum(want.values()) + sum(got.values()))


def quality(kind: str, truths: dict[int, dict], readings: dict[int, dict]) -> float:
    if kind == "cer":
        scores = [character_error_rate(t["text"], readings.get(n, {}).get("text", "")).cer for n, t in truths.items()]
        return sum(scores) / len(scores)
    if kind == "f1":
        scores = [entity_f1(t["entities"], readings.get(n, {}).get("entities", [])) for n, t in truths.items()]
        return sum(scores) / len(scores)
    asked = [(q, readings.get(n, {}).get("ranked", {}).get(q["query"], [])) for n, t in truths.items() for q in t["queries"]]
    return sum(q["expects"] in ranked[:5] for q, ranked in asked) / len(asked)


def row_for(workload: str, pages: int, run: dict, truths: dict[int, dict]) -> dict:
    steps = run["status"].get("steps", [])
    bench = [s.get("bench") or {} for s in steps]
    memory = [s.get("memory") or {} for s in steps]
    usage = run["status"].get("usage") or {}
    row = {
        "workload": workload, "pages": pages, "pages_per_min": pages / (run["seconds"] / 60),
        "p50_s": max((b.get("p50_s", 0) for b in bench), default=0), "p95_s": max((b.get("p95_s", 0) for b in bench), default=0),
        "sql_per_page": sum(b.get("sql_per_page", 0) for b in bench),
        "model_loads": sum(m.get("model_loads", 0) for m in memory),
        "peak_rss_mb": max((m.get("tree_rss_bytes", 0) for m in memory), default=0) / 2**20,
    }
    if usage:
        row["tokens_per_page"] = usage.get("total_tokens", 0) / pages
        row["usd_per_page"] = None if usage.get("cost_usd") is None else usage["cost_usd"] / pages
    kind = WORKLOADS[workload]
    row[kind] = quality(kind, truths, run["readings"])
    return row


class SoakEngine:
    """The real engine: the CLI has no source for the text, entities and ranked pages per page yet, so a run is refused."""

    def run(self, workload: str, pages: list[int]) -> dict:
        raise NotImplementedError("the engine CLI has no command that returns the text, entities and ranked pages per page yet")


def _script(name: str):
    """A script of this repository (`scripts/<name>.py`) loaded by path; nothing is put on sys.path here."""
    path = REPO / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    if not path.exists() or not spec or not spec.loader:
        raise RuntimeError(f"{path} is not here: the bench judges with the repository's scripts")
    mod = sys.modules.get(name) or importlib.util.module_from_spec(spec)
    if name not in sys.modules:
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return mod


def _sh(*cmd: str) -> str:
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO)
    except FileNotFoundError:  # a runner without the tool (pmset, sysctl off a Mac) records "" in the history
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _thermal() -> str | None:
    """The engine's own reading (`throttle.thermal_state_level`, 0 nominal .. 3 critical) as perf_trial's names; None when unreadable."""
    from fichero_server.execution.throttle import thermal_state_level

    level = thermal_state_level()
    return None if level is None else ("nominal", "fair", "serious", "critical")[level]


TIMED = ("seconds_per_page", "p95_s", "peak_rss_mb")  # judged only on an idle Mac that is not fair or worse thermally


def figures(row: dict) -> dict[str, float]:
    """The row's figures, every one lower-is-better (perf_trial.compare's direction): pages a minute as seconds a page, F1 and recall as their miss."""
    out = {k: row[k] for k in ("p95_s", "peak_rss_mb", "sql_per_page", "tokens_per_page", "usd_per_page", "model_loads", "cer") if row.get(k) is not None}
    out["seconds_per_page"] = 60 / row["pages_per_min"]
    for k in ("f1", "recall_at_5"):
        if k in row:
            out[f"{k}_miss"] = 1 - row[k]
    return out


def judge(rows: list[dict], baseline: dict, model: str, thermal: str | None, idle: bool) -> dict:
    """{ok, reds, void, recorded} by `perf_trial`'s thermal sets and `judge_figures` (the tolerances and `{"median": x}` figures of the baseline
    file, keyed `metric|workload|model`). No machine model or an unreadable thermal state is REFUSED; timed figures are judged only when idle
    and not throttled, and a run that skipped them with no red is VOID."""
    t = _script("perf_trial")
    out: dict = {"ok": True, "reds": [], "falls": [], "void": "", "recorded": {}}
    if not model or thermal not in t.READABLE_THERMAL:
        return {**out, "ok": False, "reds": ["REFUSED: " + ("no machine model" if not model else "the thermal state could not be read") + ": a gate that cannot read its input fails"]}
    timed_ok = idle and thermal not in t.MEASURE_VOID_THERMAL
    t.judge_figures([(metric, row["workload"], v) for row in rows for metric, v in figures(row).items() if timed_ok or metric not in TIMED], baseline, model, out)
    if out["ok"] and not timed_ok:
        out["void"] = f"VOID: {'the machine was not idle' if not idle else 'thermal state ' + repr(thermal)}: timed figures not judged"
    return out


def median_row(runs: list[dict]) -> dict:
    """One row whose every number is the median of the warm runs' (a figure that is None in any run stays None)."""
    row = {}
    for k, v in runs[0].items():
        values = [r[k] for r in runs]
        numeric = isinstance(v, (int, float)) and k != "workload"
        row[k] = (None if None in values else statistics.median(values)) if numeric or v is None else v
    return row


def _trim(path: Path) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) > HISTORY_KEEP:
        path.write_text("\n".join(lines[-HISTORY_KEEP:]) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None, engine: Any = None, out: Callable[[str], None] = print) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--baseline", type=Path, required=True)
    ap.add_argument("--workloads", default=",".join(WORKLOADS))
    ap.add_argument("--history", type=Path, default=Path("bench-history.jsonl"))
    ap.add_argument("--warm", type=int, default=3, help="warm runs after the cold one, which is discarded; each figure is their median")
    args = ap.parse_args(argv)
    manifest = json.loads((args.corpus / "manifest.json").read_text())
    numbers = list(range(1, manifest["pages"] + 1))
    truths = {n: json.loads((args.corpus / "pages" / f"{n:03d}.json").read_text()) for n in numbers}
    engine = engine or SoakEngine()
    rows = []
    for name in args.workloads.split(","):
        if name not in WORKLOADS:
            raise SystemExit(f"unknown workload {name}")
        try:
            engine.run(name, numbers)  # the cold run: discarded, never judged and never recorded (perf_trial's method)
            rows.append(median_row([row_for(name, len(numbers), engine.run(name, numbers), truths) for _ in range(args.warm)]))
        except NotImplementedError as e:  # nothing measured: a refused result, never a pass and never a regression
            out("PERF-RESULT " + json.dumps({"ok": False, "reds": [f"REFUSED: {e}"], "void": "", "rows": rows}, sort_keys=True))
            return 0
    model = _sh("sysctl", "-n", "hw.model")
    thermal = _thermal()
    baseline = json.loads(args.baseline.read_text()) if args.baseline.exists() else {}
    verdict = judge(rows, baseline, model, thermal, idle=os.getloadavg()[0] < 2.0)
    if verdict["recorded"]:  # first measurements: written to the baseline, report-only
        baseline["figures"] = {**(baseline.get("figures") or {}), **verdict["recorded"]}
        args.baseline.write_text(json.dumps(baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    record = {"sha": _sh("git", "rev-parse", "--short", "HEAD"), "hw_model": model, "thermal": thermal,
              "corpus_sha256": manifest["corpus_sha256"], "rows": rows}
    with args.history.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, sort_keys=True) + "\n")
    _trim(args.history)
    out("PERF-RESULT " + json.dumps({**record, "ok": verdict["ok"], "reds": verdict["reds"], "void": verdict["void"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
