"""The checkpointer is initialised once per library, not once per request (#8568: six "Initialized DuckDB checkpointer" lines in two
seconds, each a new connection and its DDL, while the activity poll ran several times a second)."""
from __future__ import annotations

import logging

from fichero_server.workflows.checkpointer import AsyncDuckDBCheckpointer


def test_requests_for_one_library_share_one_checkpointer(tmp_path, caplog) -> None:
    path = tmp_path / "library.duckdb"
    caplog.set_level(logging.INFO, logger="fichero_server.workflows.checkpointer")

    first = AsyncDuckDBCheckpointer.shared_for(path)
    second = AsyncDuckDBCheckpointer.shared_for(str(path))

    assert second is first, "a second request opened a new checkpointer for the same library"
    inits = [r for r in caplog.records if "Initialized DuckDB checkpointer" in r.getMessage()]
    assert len(inits) == 1, f"initialised {len(inits)} times for one library"


def test_a_different_library_gets_its_own_checkpointer(tmp_path) -> None:
    a = AsyncDuckDBCheckpointer.shared_for(tmp_path / "a.duckdb")
    b = AsyncDuckDBCheckpointer.shared_for(tmp_path / "b.duckdb")
    assert a is not b


def test_a_closed_shared_checkpointer_is_replaced_not_reused(tmp_path) -> None:
    path = tmp_path / "closed.duckdb"
    first = AsyncDuckDBCheckpointer.shared_for(path)
    first.conn.close()
    second = AsyncDuckDBCheckpointer.shared_for(path)
    assert second is not first, "a request was handed a checkpointer whose connection is closed"
    second.conn.execute("SELECT 1")  # and it works
