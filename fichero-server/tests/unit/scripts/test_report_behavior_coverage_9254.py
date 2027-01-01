"""Behaviour coverage per spec (#9254 item 3): which spec behaviours cite a test and which do not.

spec: docs/contributor_manual/specs/harness/building-fichero-locally.md
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[4]
_SCRIPT = _ROOT / "scripts" / "report_behavior_coverage.py"
_SPEC = importlib.util.spec_from_file_location("report_behavior_coverage", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)


def _b(spec: str, bid: str, tests: list[str]):
    return _mod.Behavior(bid, spec, 1, "OK", "APPROVED", None, tests=tests)


def test_counts_with_and_without_a_test_per_spec():
    behaviors = [
        _b("specs/a.md", "a.one", ["test_a.py::test_one"]),
        _b("specs/a.md", "a.two", []),
        _b("specs/b.md", "b.one", []),
    ]
    report = _mod.coverage_report(behaviors)
    assert report["specs"]["specs/a.md"] == {"total": 2, "tested": 1, "untested": ["a.two"]}
    assert report["specs"]["specs/b.md"] == {"total": 1, "tested": 0, "untested": ["b.one"]}
    assert (report["total"], report["tested"]) == (3, 1)


def test_metrics_line_carries_the_counts():
    report = _mod.coverage_report([_b("s.md", "x.y", ["t.py"]), _b("s.md", "x.z", [])])
    assert _mod.metrics_line(report) == "behavior_coverage tested=1 total=2 pct=50.0"


def test_empty_report_is_zero_not_a_division_error():
    report = _mod.coverage_report([])
    assert _mod.metrics_line(report) == "behavior_coverage tested=0 total=0 pct=0.0"


def test_cli_json_over_the_real_specs():
    out = subprocess.run(
        [sys.executable, str(_SCRIPT), "--json"], cwd=_ROOT, capture_output=True, text=True, check=True
    ).stdout
    data = json.loads(out)
    assert data["total"] > 0
    assert data["tested"] <= data["total"]
    assert sum(s["total"] for s in data["specs"].values()) == data["total"]
