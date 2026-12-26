"""Route tests patch `AsyncDuckDBCheckpointer.from_db_path`; the routes now take the library's shared checkpointer (#8568), so a
mock cached by one test would be handed to the next. Each test starts and ends with an empty cache."""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _empty_shared_checkpointers():
    from fichero_server.workflows import checkpointer

    checkpointer._SHARED.clear()
    yield
    checkpointer._SHARED.clear()
