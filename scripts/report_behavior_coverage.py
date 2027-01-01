#!/usr/bin/env python3
"""Behaviour coverage per spec (#9254): which tagged spec behaviours cite a test and which do not.

"Full coverage" means every spec behaviour has a test. A behaviour counts as tested when its block cites a
test (the citations `spec_pipeline.load_behaviors` already parses, Python and Swift alike). This is a report,
not a gate: it always exits 0.

    python scripts/report_behavior_coverage.py            # per-spec table, then the metrics line
    python scripts/report_behavior_coverage.py --json     # the same counts as JSON
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

_SRC = pathlib.Path(__file__).resolve().parent / "spec_pipeline.py"
_SPEC = importlib.util.spec_from_file_location("spec_pipeline", _SRC)
assert _SPEC and _SPEC.loader
_pipeline = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _pipeline
_SPEC.loader.exec_module(_pipeline)

Behavior = _pipeline.Behavior


def coverage_report(behaviors: list) -> dict:
    """Per spec: total behaviours, how many cite a test, and the ids that cite none."""
    specs: dict[str, dict] = {}
    for b in behaviors:
        row = specs.setdefault(b.spec_path, {"total": 0, "tested": 0, "untested": []})
        row["total"] += 1
        if b.tests:
            row["tested"] += 1
        else:
            row["untested"].append(b.id)
    return {
        "total": sum(r["total"] for r in specs.values()),
        "tested": sum(r["tested"] for r in specs.values()),
        "specs": specs,
    }


def metrics_line(report: dict) -> str:
    total, tested = report["total"], report["tested"]
    pct = round(100.0 * tested / total, 1) if total else 0.0
    return f"behavior_coverage tested={tested} total={total} pct={pct}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = coverage_report(_pipeline.load_behaviors())
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    for spec, row in sorted(report["specs"].items()):
        print(f"{row['tested']:>4}/{row['total']:<4} {spec}")
    print(metrics_line(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
