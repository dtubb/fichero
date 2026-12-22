"""A query that spills to DuckDB's temp directory keeps its spill files until it ends, while another library spills and
closes beside it (#6272: GET children of a large folder returned 500 "Could not read enough bytes").

DuckDB names its spill files the same in every instance (`duckdb_temp_storage_DEFAULT-0.tmp`), so two libraries that
spill into one directory overwrite, then delete, each other's files."""
from __future__ import annotations

from pathlib import Path

from fichero_server.core import duckdb_session

#: Sorted on a hash: far more than the limit below, so the sort spills.
QUERY = "SELECT i, md5(i::VARCHAR) AS h FROM range(1000000) t(i) ORDER BY h"


def _spill_files(conn) -> list[Path]:
    """Read on a cursor of its own: a statement on `conn` itself would close the result still being read."""
    temp_dir = conn.cursor().execute("SELECT current_setting('temp_directory')").fetchall()[0][0]
    return [f for f in Path(temp_dir).glob("*") if f.is_file()]


def test_a_spilled_query_reads_to_the_end_while_another_library_spills_and_closes(tmp_path, monkeypatch):
    monkeypatch.setattr(duckdb_session, "spill_directory", lambda: tmp_path / "spill")
    a = duckdb_session.connect_utc(str(tmp_path / "a.duckdb"))
    b = duckdb_session.connect_utc(str(tmp_path / "b.duckdb"))
    try:
        for conn in (a, b):  # after both connects: a connect re-shares the budget
            conn.execute("SET memory_limit='32MiB'")
            conn.execute("SET threads=1")
        result = a.execute(QUERY)
        first = result.fetchmany(10_000)
        assert _spill_files(a), "the query did not spill: the test proves nothing"

        b.execute(QUERY).fetchall()  # the other library spills too, then closes (its spill files deleted)
        b.close()

        rest = result.fetchall()
        assert len(first) + len(rest) == 1_000_000
        hashes = [row[1] for row in first + rest]
        assert hashes == sorted(hashes)
    finally:
        a.close()
        b.close()  # closing twice is harmless
