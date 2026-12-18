"""data.durability.kill-matrix (#8048), load leg: the engine killed during a migration on a library of 100,000 pages.

The same child processes as `tests/unit/db/test_kill_matrix.py`, with 100,000 rows in `documents` instead of 20. After the
SIGKILL the library still opens, every row is there and an indexed UPDATE and DELETE work.
"""

from __future__ import annotations

import pytest

from tests.unit.db import test_kill_matrix as matrix

pytestmark = [pytest.mark.timing, pytest.mark.slow, pytest.mark.nightly]

PAGES = 100_000


def test_a_library_of_100000_pages_killed_during_a_migration_reopens_with_every_row(
    tmp_path, monkeypatch
):
    monkeypatch.setenv(matrix.ROWS_ENV, str(PAGES))
    path = tmp_path / "library.duckdb"
    matrix._killed(
        matrix._REAL_KILL, path, "library", "documents", "language", "after-alter"
    )
    out = matrix._report(matrix._REAL_CHECK, path, "library", "documents", "language")
    assert out["column"], "documents.language was not added again"
    assert out["rows"] == PAGES, out
    assert not out["errors"], out["errors"]
