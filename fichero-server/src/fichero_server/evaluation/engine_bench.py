"""Engine benchmark: the five workloads over the benchmark corpus, judged against a baseline (#8263, folded into #8272).

  python -m fichero_server.evaluation.engine_bench --corpus DIR --baseline FILE.json --history FILE.jsonl

Prints one PERF-RESULT line last ({ok, reds, void, rows, ...}) and appends one record to the history file. Counted figures and quality
are judged on any machine; timed figures (pages_per_min, p95_s, peak_rss_mb) only on an idle, nominal Mac, else the run is VOID."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable

from fichero_server.workflows.transcription_accuracy import character_error_rate

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "scripts"))  # soak_run and perf_engine_run are scripts of this repository
HISTORY_KEEP = 1000  # the history file keeps its newest records

# workload -> the recipe steps it starts, the place, extra env, and the quality figure its readings can be scored by
WORKLOADS: dict[str, dict[str, Any]] = {
    "kraken": {"steps": ["find-lines", "read-a-line"], "place": "local", "env": {}, "quality": "cer"},
    "mlx": {"steps": ["read-a-line"], "place": "mlx", "env": {}, "quality": "cer"},
    "cloud-replay": {"steps": ["read-a-page"], "place": "cloud", "env": {"FICHERO_BENCH_REPLAY_BOOK": ""}, "quality": "cer"},
    "entities": {"steps": ["find-names-tag-words"], "place": "local", "env": {}, "quality": "f1"},
    "embed": {"steps": ["make-a-vector"], "place": "local", "env": {"HF_HUB_OFFLINE": "1"}, "quality": "recall_at_5"},
}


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
    kind = WORKLOADS[workload]["quality"]
    row[kind] = quality(kind, truths, run["readings"])
    return row


class SoakEngine:
    """scripts/soak_run.Engine behind the driver's `run`; the CLI has no source for the readings yet."""

    def __init__(self, root: Path):
        import soak_run

        self.engine = soak_run.Engine(root)

    def run(self, workload: str, pages: list[int]) -> dict:
        return {"seconds": 0, "status": {}, "readings": self.readings(workload, pages)}

    def readings(self, workload: str, pages: list[int]) -> dict:
        raise NotImplementedError("the engine CLI has no command that returns the text, entities and ranked pages per page yet")


def _sh(*cmd: str) -> str:
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO)
    except FileNotFoundError:  # a runner without the tool (pmset, sysctl off a Mac) records "" in the history
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _thermal() -> str | None:
    from perf_engine_run import thermal

    try:
        return thermal()
    except FileNotFoundError:  # no pmset off a Mac: the history records null
        return None


# metric -> (worse direction, band); a band is a fraction of the baseline's median, an absolute step for the quality figures
COUNTED = {"sql_per_page": ("up", 0.0), "tokens_per_page": ("up", 0.0), "usd_per_page": ("up", 0.0), "model_loads": ("up", 0.0),
           "cer": ("up", 0.005, "abs"), "f1": ("down", 0.005, "abs"), "recall_at_5": ("down", 0.02, "abs")}
TIMED = {"pages_per_min": ("down", 0.08), "p95_s": ("up", 0.12), "peak_rss_mb": ("up", 0.05)}


def judge(rows: list[dict], baseline: dict, model: str, thermal: str | None, idle: bool) -> dict:
    """{ok, reds, void, recorded}: a figure with no baseline entry is recorded, never red; no machine model or an unreadable thermal state is
    REFUSED; timed figures are judged only when idle and nominal, and a run whose timed figures were skipped with no counted red is VOID."""
    out: dict = {"ok": True, "reds": [], "void": "", "recorded": {}}
    if not model or thermal is None:
        return {**out, "ok": False, "reds": ["REFUSED: " + ("no machine model" if not model else "the thermal state could not be read") + ": a gate that cannot read its input fails"]}
    timed_ok = idle and thermal == "nominal"
    for row in rows:
        for metric, rule in {**COUNTED, **(TIMED if timed_ok else {})}.items():
            value = row.get(metric)
            if value is None:
                continue
            key = f"{row['workload']}|{metric}|{model}"
            want = (baseline.get("figures") or {}).get(key)
            if want is None:
                out["recorded"][key] = float(value)
                continue
            slack = rule[1] if len(rule) == 3 else rule[1] * abs(want)
            if (value > want + slack) if rule[0] == "up" else (value < want - slack):
                out["ok"] = False
                out["reds"].append(f"{key}: {value:g} against {want:g} ({rule[0]} is worse, band {rule[1]:g}) on {model}")
    if out["ok"] and not timed_ok:
        out["void"] = f"VOID: {'the machine was not idle' if not idle else 'thermal state ' + repr(thermal)}: timed figures not judged"
    return out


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
    ap.add_argument("--scratch", type=Path, default=Path("bench-scratch"))
    args = ap.parse_args(argv)
    manifest = json.loads((args.corpus / "manifest.json").read_text())
    numbers = list(range(1, manifest["pages"] + 1))
    truths = {n: json.loads((args.corpus / "pages" / f"{n:03d}.json").read_text()) for n in numbers}
    engine = engine or SoakEngine(args.scratch)
    rows = []
    for name in args.workloads.split(","):
        if name not in WORKLOADS:
            raise SystemExit(f"unknown workload {name}")
        try:
            rows.append(row_for(name, len(numbers), engine.run(name, numbers), truths))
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
