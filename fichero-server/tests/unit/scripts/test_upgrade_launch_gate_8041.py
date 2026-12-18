"""#8041: the release gate opens an older app-support folder with the engine and fails when it does not answer."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import upgrade_launch_gate as gate  # noqa: E402


def test_an_older_database_with_a_replayable_wal_launches():
    assert gate.launch_check("src", "replayable", budget=150) == []


def test_a_poisoned_wal_is_set_aside_and_the_engine_starts():
    # The gate itself requires health, `wal_set_aside` in it and the renamed .wal next to app.duckdb.
    assert gate.launch_check("src", "poisoned", budget=150) == []


def test_a_corrupt_app_database_fails_and_the_message_names_the_log_error():
    problems = gate.launch_check("src", "corrupt", budget=60)
    assert len(problems) == 1
    assert "did not answer /api/health" in problems[0]
    assert "app.duckdb" in problems[0] and "Error" in problems[0]


def test_a_missing_engine_is_refused():
    try:
        gate.launch_check("/nonexistent/Fichero Server.app", "none")
    except SystemExit as e:
        assert "no engine executable" in str(e)
    else:
        raise AssertionError("a missing engine must fail the gate")
