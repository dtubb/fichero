"""Read expanders: records a model keeps inside other rows, added to what `Database`'s reads return (#5395).

A model can store some of its records packed inside other rows (a line's words, `models/packed_words.py`). Its
expander is named here, by model, and imported on the model's first read, so `Database` stays general and every
read path sees the packed records without a caller knowing: `get` (on a miss), `query`, `_query_where`, `query_in`
and `count` each pass their answer through `expand`.

An expander is a module with five functions, each given the database, what SQL found and what was asked:
``expand_get(db, found, id)``, ``expand_query(db, found, filters)``, ``expand_query_where(db, found, filters)``,
``expand_query_in(db, found, (column, values))`` and ``expand_count(db, found, filters)``. A stored row always wins
over a packed record with the same id. `_query_where`'s extra SQL fragment cannot be applied to a packed record, so
its expansion honours the equality filters only; its caller filters what it reads (the one caller, the segments
route's area read, intersects every row with the area).

While an expander runs, and inside `plain_reads()`, reads are plain: they return the stored rows only.
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

_COLUMN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def check_column(name: str) -> str:
    """`name` when it is a plain column name; a ValueError otherwise (it goes into SQL)."""
    if not _COLUMN.fullmatch(name):
        raise ValueError(f"Invalid column name: {name!r}")
    return name


def lean_select_list(exclude: Sequence[str]) -> str:
    """`*`, or `* EXCLUDE (...)` naming columns not read (#8261); each excluded field takes its model default."""
    return f"* EXCLUDE ({', '.join(map(check_column, exclude))})" if exclude else "*"


#: Model name -> the module that expands its reads.
EXPANDERS: dict[str, str] = {"Segment": "fichero_server.models.packed_words"}
_EXPANDING: ContextVar[bool] = ContextVar("read_expanding", default=False)


def expand(db: Any, model: type, read: str, found: Any, asked: Any) -> Any:
    """`found` with the model's packed records added for this read, or `found` unchanged."""
    name = EXPANDERS.get(model.__name__)
    if name is None or _EXPANDING.get():
        return found
    with plain_reads():
        return getattr(importlib.import_module(name), f"expand_{read}")(db, found, asked)


@contextmanager
def plain_reads() -> Iterator[None]:
    """Reads inside this block return the stored rows only (an expander's own reads, a check of what is stored)."""
    token = _EXPANDING.set(True)
    try:
        yield
    finally:
        _EXPANDING.reset(token)
