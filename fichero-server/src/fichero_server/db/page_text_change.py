"""Pages whose text a write changes lose their passages (#8475, `search.reads-the-current-reading`). Lives apart from
`db/__init__.py` so that module stays under its size ratchet."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator, Sequence
from typing import Any


@contextlib.contextmanager
def passages_dropped_on_text_change(db: Any, objs: Sequence[Any]) -> Iterator[None]:
    """Around a write, under the write's lock: the documents among ``objs`` whose stored row holds other text have their
    passages taken out once the write is done. The passages are the old reading's words and must not match; the page is
    then uncovered, so a keyword search reads its current text until it is embedded again."""
    from fichero_server.models import Document

    pages = {obj.id: obj.page_content or "" for obj in objs if isinstance(obj, Document)}
    changed: list[str] = []
    if pages:
        params = {f"d{i}": doc_id for i, doc_id in enumerate(pages)}
        placeholders = ", ".join(f"$d{i}" for i in range(len(pages)))
        rows = db._execute(
            f"SELECT id, page_content FROM {db._sql_table_name(Document)} WHERE id IN ({placeholders})",
            params,
            fetch="all",
        ) or []
        stored = {row[0]: row[1] or "" for row in rows}
        changed = [doc_id for doc_id, text in pages.items() if doc_id in stored and stored[doc_id] != text]
    yield
    if changed:
        db._delete_embedding_rows_for_documents(changed)
