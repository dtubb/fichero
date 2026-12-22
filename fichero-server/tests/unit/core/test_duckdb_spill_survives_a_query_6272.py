"""A query bigger than the memory limit spills to the app's spill directory and finishes with every row (#6272)."""
from __future__ import annotations

from fichero_server.core import duckdb_session as ds


def test_a_query_over_the_memory_limit_spills_and_still_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "spill_directory", lambda: tmp_path / "spill")
    conn = ds.connect_utc(str(tmp_path / "lib.duckdb"))
    try:
        conn.execute("SET memory_limit='128MiB'")
        conn.execute("SET threads=1")
        rows = 3_000_000
        # a sort of wide rows over the limit: it must spill rather than fail with an out-of-memory or a lost temp file
        got = conn.execute(
            f"SELECT count(*), min(k) FROM (SELECT i AS k, repeat('x', 100) || i::VARCHAR AS pad "
            f"FROM range({rows}) t(i) ORDER BY pad DESC)").fetchone()
        assert got == (rows, 0)
        assert conn.execute("SELECT current_setting('temp_directory')").fetchone()[0] == str(tmp_path / "spill")
    finally:
        conn.close()
