"""#8041: the release gate opens an older app-support folder with the engine and fails when it does not answer."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import upgrade_launch_gate as gate  # noqa: E402

# Each case starts real engines and waits up to 150 s for each (#5187).
pytestmark = [pytest.mark.load_sensitive, pytest.mark.slow]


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


def test_a_packaged_engine_that_traps_in_the_sandbox_is_refused_with_a_clear_message(tmp_path):
    binary = tmp_path / "Fichero Server.app" / "Contents" / "MacOS" / "Fichero Server"
    binary.parent.mkdir(parents=True)
    binary.write_text("#!/bin/bash\nexit 133\n")
    binary.chmod(0o755)
    try:
        gate.launch_check(str(binary.parents[2]), "none", budget=30)
    except SystemExit as e:
        assert "exited 133" in str(e) and "app-sandbox" in str(e) and "staged engine" in str(e)
    else:
        raise AssertionError("an engine that exits 133 at once must be refused, not reported as a launch failure")
