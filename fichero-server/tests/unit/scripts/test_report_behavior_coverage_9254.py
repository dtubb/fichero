"""Behaviour coverage per spec (#9254 item 3): which spec behaviours cite a test and which do not.

spec: docs/contributor_manual/specs/harness/building-fichero-locally.md
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "spec_pipeline.py"
_SPEC = importlib.util.spec_from_file_location("spec_pipeline", _SCRIPT)
assert _SPEC and _SPEC.loader
_mod = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _mod
_SPEC.loader.exec_module(_mod)


def _b(spec: str, bid: str, tests: list[str]):
    return _mod.Behavior(bid, spec, 1, "OK", "APPROVED", None, tests=tests)


def test_counts_with_and_without_a_test_per_spec():
    behaviors = [
        _b("spec-a", "a.one", ["test_a.py::test_one"]),
        _b("spec-a", "a.two", []),
        _b("spec-b", "b.one", []),
    ]
    report = _mod.coverage_report(behaviors)
    assert report["specs"]["spec-a"] == {"total": 2, "tested": 1, "untested": ["a.two"]}
    assert report["specs"]["spec-b"] == {"total": 1, "tested": 0, "untested": ["b.one"]}
    assert (report["total"], report["tested"]) == (3, 1)


def test_metrics_line_carries_the_counts():
    report = _mod.coverage_report([_b("spec-s", "x.y", ["t.py"]), _b("spec-s", "x.z", [])])
    assert _mod.metrics_line(report) == "behavior_coverage tested=1 total=2 pct=50.0"


def test_empty_report_is_zero_not_a_division_error():
    report = _mod.coverage_report([])
    assert _mod.metrics_line(report) == "behavior_coverage tested=0 total=0 pct=0.0"


def test_coverage_subcommand_prints_json_counts(monkeypatch, capsys):
    monkeypatch.setattr(_mod, "load_behaviors", lambda: [_b("spec-a", "a.one", ["t.py"]), _b("spec-a", "a.two", [])])
    assert _mod.main(["coverage", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["specs"]["spec-a"] == {"total": 2, "tested": 1, "untested": ["a.two"]}
    assert (data["total"], data["tested"]) == (2, 1)
