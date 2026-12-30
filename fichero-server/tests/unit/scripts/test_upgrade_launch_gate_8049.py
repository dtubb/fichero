"""#8049: killing the engine while it migrates an older app.duckdb leaves a database the next launch opens."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import upgrade_launch_gate as gate  # noqa: E402

# Each case starts real engines and waits up to 150 s for each (#5187).
pytestmark = [pytest.mark.load_sensitive, pytest.mark.slow]


def test_a_kill_at_every_point_of_the_migration_leaves_an_openable_database_with_its_rows():
    assert gate.kill_check("src", budget=60) == []


def test_a_kill_under_a_pdf_backlog_with_concurrent_requests_keeps_the_same_pid_alive(tmp_path):
    assert gate.backlog_check("src", budget=90, reports_dir=tmp_path) == []


def test_a_new_crash_report_fails_the_gate(tmp_path, monkeypatch):
    real = gate._queue_empty

    def empty_then_crash(sock, headers):
        done = real(sock, headers)
        if done:
            (tmp_path / "Fichero Server-2026-12-30.ips").write_text("crash")
        return done

    monkeypatch.setattr(gate, "_queue_empty", empty_then_crash)
    problems = gate.backlog_check("src", budget=90, reports_dir=tmp_path)
    assert len(problems) == 1 and "new crash report" in problems[0] and "Fichero Server-2026-12-30.ips" in problems[0]


def test_only_fichero_reports_since_the_start_count(tmp_path):
    import os

    old, new, other = tmp_path / "Fichero-old.ips", tmp_path / "Fichero-new.ips", tmp_path / "Safari-new.ips"
    for p in (old, new, other):
        p.write_text("x")
    os.utime(old, (100, 100))
    assert gate.new_crash_reports(tmp_path, 1000) == [new]
    assert gate.new_crash_reports(tmp_path / "missing", 0) == []
