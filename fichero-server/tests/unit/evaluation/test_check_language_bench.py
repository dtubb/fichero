"""The language bench guard (scripts/check_language_bench.py, #8272): it passes on the fixture sets and fails when a pass is
dropped from the export."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from fichero_server.evaluation import language_bench as bench

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_language_bench.py"
_SPEC = importlib.util.spec_from_file_location("check_language_bench", _SCRIPT)
guard = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(guard)


def test_the_guard_passes_on_the_fixture_sets(capsys):
    assert guard.main() == 0
    assert "OK: 2 fixture sets" in capsys.readouterr().out


def test_the_guard_fails_when_a_pass_is_dropped_from_the_export(monkeypatch, capsys):
    real = bench.read_fake

    def without_review(*a, **k):
        passes = real(*a, **k)
        passes.pop("review")
        return passes

    monkeypatch.setattr(bench, "read_fake", without_review)
    assert guard.main() == 1
    assert "the pass 'review' is missing from the export" in capsys.readouterr().out


def test_the_guard_fails_when_a_pass_is_exported_empty(monkeypatch, capsys):
    real = bench.export_lines
    monkeypatch.setattr(bench, "export_lines", lambda cli, doc, out, pass_id=None: [] if pass_id == "review" else real(cli, doc, out, pass_id))
    assert guard.main() == 1
    assert "review CER" in capsys.readouterr().out


def test_judge_names_a_missing_set_and_a_skipped_one():
    expected = {"first-read": 0.05, "review": 0.02}
    ok = {"first-read": {"cer": 0.05}, "review": {"cer": 0.02}}
    problems = guard.judge([{"set": "a", "skipped": "x"}, {"set": "b", "passes": ok}], ["a", "b", "c"], expected)
    assert problems == ["a: skipped (x)", "c: no history row"]
