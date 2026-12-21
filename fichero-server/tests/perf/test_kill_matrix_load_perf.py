"""data.durability.kill-matrix (#8048), load leg: the matrix's cases with 100,000 rows instead of 20.

Runs the same child processes and the same checks as `tests/unit/db/test_kill_matrix.py`: the library `documents` migration
(100,000 pages), the `clients.key_algorithm` ALTER (#8041), and the shapes with unique indexes (#8046), each killed with
SIGKILL and reopened with every row present and an indexed lookup, UPDATE and DELETE working.
"""

from __future__ import annotations

import pytest

from tests.unit.db import test_kill_matrix as matrix

pytestmark = [pytest.mark.timing, pytest.mark.slow, pytest.mark.nightly]

PAGES = 100_000


@pytest.fixture(autouse=True)
def _hundred_thousand_rows(monkeypatch):
    monkeypatch.setenv(matrix.ROWS_ENV, str(PAGES))


@pytest.mark.parametrize(
    ("kind", "table", "column"),
    [
        ("library", "documents", "language"),
        ("app", "clients", "key_algorithm"),
    ],
)
def test_a_real_migration_on_100000_rows_killed_during_the_alter_reopens(
    tmp_path, kind, table, column
):
    path = tmp_path / "db.duckdb"
    matrix._killed(matrix._REAL_KILL, path, kind, table, column, "after-alter")
    out = matrix._report(matrix._REAL_CHECK, path, kind, table, column)
    assert out["column"], f"{table}.{column} was not added again"
    assert out["rows"] == PAGES, out
    assert not out["errors"], out["errors"]


@pytest.mark.parametrize("alter", [True, False], ids=["alter", "wal-writes"])
@pytest.mark.parametrize("shape", ["column-unique", "unique-index", "plain-index"])
def test_a_shape_with_100000_rows_killed_after_a_write_or_an_alter_reopens(
    tmp_path, shape, alter
):
    out = matrix.run_shape(tmp_path, shape, alter)
    assert out["errors"] == []
    assert out["rows"] >= PAGES  # every committed row survives the kill (the WAL writes add more when no ALTER ran)
    assert alter or "extra" not in out["columns"]
    assert out["distinct_ids"] == out["rows"]
