"""A page read without the columns the caller drops (#8261)."""
from __future__ import annotations

from typing import Any, Sequence

from fichero_server.db.read_expanders import check_column, lean_select_list


def newest_page(db: Any, model: type, column: str, limit: int, exclude: Sequence[str] = ()) -> list:
    """The `limit` rows with the greatest `column` (id breaks ties), by SQL ORDER BY/LIMIT, without the `exclude` columns."""
    check_column(column)
    table = db._sql_table_name(model)
    db._ensure_table(model)
    rows, columns = db._execute_fetch_with_columns(
        f"SELECT {lean_select_list(exclude)} FROM {table} ORDER BY {column} DESC, id DESC LIMIT $limit", {"limit": limit})
    return db._hydrate_rows(model, columns, rows)
