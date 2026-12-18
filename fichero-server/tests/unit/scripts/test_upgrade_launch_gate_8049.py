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
