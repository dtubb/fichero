"""The run index's save, loaded on first use so app import does not pull in the workflow tools (#3950)."""

from __future__ import annotations

from typing import Any


def save_indexed(db: Any, *rows: Any) -> None:
    from fichero_server.workflows.tools._entity_run_index import save_indexed as save

    save(db, *rows)
