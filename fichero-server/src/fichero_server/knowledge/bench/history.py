"""The error-rate history: one CSV row per (date, sha, dataset, language, step, metric, value), and the latest table.

The CSV lives under the builder's state, never in the repository: its path is given (`--history`) or read from
`FICHERO_BENCH_HISTORY`; with neither there is nothing to append to and that is an error.
"""
from __future__ import annotations

import csv
import datetime
import os
from pathlib import Path
from typing import Any

COLUMNS = ("date", "sha", "dataset", "language", "step", "metric", "value")
_KEPT = {
    "entities": ("precision", "recall", "f1", "type_error_rate", "missed_rate", "spurious_rate", "merge_f1", "wrong_merges", "wrong_splits"),
    "statements": ("precision", "recall", "f1", "wrong_subject_rate", "wrong_relation_rate", "wrong_object_rate", "missed_rate",
                   "spurious_rate", "missing_date_rate", "name_only_share"),
}


def history_path(given: str | None) -> Path:
    path = given or os.environ.get("FICHERO_BENCH_HISTORY")
    if not path:
        raise SystemExit("no history file: pass --history or set FICHERO_BENCH_HISTORY (a path under the builder state)")
    return Path(path)


def metrics_of(step: str, scores: dict[str, Any]) -> dict[str, float]:
    """The reported numbers of one language's scores, flat; a number that could not be computed is left out."""
    if step == "entities":
        flat = {**{k: scores["overall"][k] for k in ("precision", "recall", "f1")}, **scores["rates"]}
        for t, v in scores["by_type"].items():
            flat[f"f1.{t}"] = v["f1"]
        if scores["merge"]:
            flat.update(merge_f1=scores["merge"]["f1"], wrong_merges=scores["merge"]["wrong_merges"], wrong_splits=scores["merge"]["wrong_splits"])
    else:
        flat = {**{k: scores[k] for k in ("precision", "recall", "f1")}, **scores["rates"], "name_only_share": scores["paragraph"]["share"]}
    return {k: v for k, v in flat.items() if v is not None}


def rows_of(result: dict[str, Any], sha: str, date: str | None = None) -> list[dict[str, Any]]:
    date = date or datetime.date.today().isoformat()
    return [{"date": date, "sha": sha, "dataset": result["dataset"], "language": lang, "step": result["step"], "metric": m, "value": v}
            for lang, scores in result["languages"].items() for m, v in metrics_of(result["step"], scores).items()]


def append(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if fresh:
            w.writeheader()
        w.writerows(rows)


def report(path: Path) -> str:
    """The latest run of each (dataset, language, step) with the change since the one before; runs are told apart by (date, sha)."""
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    runs: dict[tuple[str, str, str, str], list[tuple[str, str]]] = {}
    values: dict[tuple, float] = {}
    for r in rows:
        key = (r["dataset"], r["language"], r["step"], r["metric"])
        run = (r["date"], r["sha"])
        if run not in runs.setdefault(key, []):
            runs[key].append(run)
        values[(*key, *run)] = float(r["value"])
    lines = [f"{'dataset':<9}{'lang':<6}{'step':<11}{'metric':<22}{'value':>9}{'change':>9}  run"]
    for key in sorted(runs):
        latest = runs[key][-1]
        value = values[(*key, *latest)]
        change = f"{value - values[(*key, *runs[key][-2])]:+.4f}" if len(runs[key]) > 1 else "new"
        lines.append(f"{key[0]:<9}{key[1]:<6}{key[2]:<11}{key[3]:<22}{value:>9.4f}{change:>9}  {latest[0]} {latest[1]}")
    return "\n".join(lines)
