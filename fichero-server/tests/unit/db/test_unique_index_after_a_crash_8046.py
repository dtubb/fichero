"""A unique index written before a kill is repaired like the others (#8046).

Measured on DuckDB 1.5.6: after a kill and a WAL replay, a ``CREATE UNIQUE INDEX`` is stale: an UPDATE or DELETE through it
raises FATAL "Failed to delete all rows from index", and a duplicate key is accepted. ``idx_references_doi`` and
``idx_references_isbn`` are such indexes.
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from fichero_server.core import duckdb_session

_SETUP = r"""
import sys, duckdb
c = duckdb.connect(sys.argv[1])
c.execute("CREATE TABLE refs (id VARCHAR PRIMARY KEY, doi VARCHAR)")
c.execute("CREATE UNIQUE INDEX ux_refs_doi ON refs (doi)")
c.close()
"""
_KILLED = r"""
import os, signal, sys, duckdb
c = duckdb.connect(sys.argv[1])
for i in range(3000):
    c.execute("INSERT INTO refs VALUES (?, ?)", [f"id{i}", f"10.1/{i}"])
os.kill(os.getpid(), signal.SIGKILL)
"""


def _run(code: str, path: Path) -> int:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    return subprocess.run([sys.executable, "-c", code, str(path)], env=env, capture_output=True, timeout=120).returncode


@pytest.fixture
def crashed(tmp_path) -> Path:
    path = tmp_path / "refs.duckdb"
    assert _run(_SETUP, path) == 0
    assert _run(_KILLED, path) == -signal.SIGKILL
    return path


def test_update_and_delete_through_a_unique_index_work_after_a_kill_and_duplicates_are_refused(crashed):
    duckdb_session.connect_utc(str(crashed)).close()  # replays the WAL; the close is the first checkpoint after it
    conn = duckdb_session.connect_utc(str(crashed))
    try:
        conn.execute("UPDATE refs SET doi = '10.9/new' WHERE id = 'id5'")
        conn.execute("DELETE FROM refs WHERE id = 'id7'")
        conn.execute("UPDATE refs SET doi = '10.9/newer' WHERE id = 'id9'")
        conn.execute("DELETE FROM refs WHERE id = 'id11'")
        with pytest.raises(duckdb.ConstraintException):
            conn.execute("INSERT INTO refs VALUES ('dup', '10.1/100')")
        assert conn.execute("SELECT count(*) FROM refs").fetchone()[0] == 3000 - 2
    finally:
        try:
            conn.close()
        except duckdb.Error:
            pass


def test_without_the_rebuild_the_unique_index_is_stale(crashed):
    """The fixture is real: the plain open leaves the index broken, so the test above proves the rebuild."""
    conn = duckdb.connect(str(crashed))
    conn.close()
    conn = duckdb.connect(str(crashed))
    try:
        with pytest.raises(duckdb.FatalException):
            conn.execute("UPDATE refs SET doi = '10.9/new' WHERE id = 'id5'")
    finally:
        try:
            conn.close()
        except duckdb.Error:
            pass


def test_a_unique_index_that_cannot_come_back_is_left_off_and_the_open_goes_on(tmp_path, caplog):
    conn = duckdb.connect(str(tmp_path / "d.duckdb"))
    conn.execute("CREATE TABLE refs (id VARCHAR PRIMARY KEY, doi VARCHAR)")
    conn.execute("CREATE UNIQUE INDEX ux_refs_doi ON refs (doi)")
    conn.execute("INSERT INTO refs VALUES ('a', '10.1/x')")
    # Make the recorded index SQL impossible to apply: the table now holds a duplicate the index would refuse.
    conn.execute("DROP INDEX ux_refs_doi")
    conn.execute("INSERT INTO refs VALUES ('b', '10.1/x')")
    original = conn.execute
    rows = [("ux_refs_doi", "CREATE UNIQUE INDEX ux_refs_doi ON refs (doi)")]

    class _Conn:
        def execute(self, sql, *args):
            if "duckdb_indexes()" in sql:
                return type("R", (), {"fetchall": lambda self: rows})()
            if sql.startswith("DROP INDEX"):
                return original("SELECT 1")
            return original(sql, *args)

    with caplog.at_level(logging.ERROR):
        rebuilt, failed = duckdb_session.rebuild_secondary_indexes(_Conn())
    assert (rebuilt, failed) == (0, 1)
    assert any("ux_refs_doi" in r.message for r in caplog.records)
    assert conn.execute("SELECT count(*) FROM refs").fetchone()[0] == 2  # no row dropped
