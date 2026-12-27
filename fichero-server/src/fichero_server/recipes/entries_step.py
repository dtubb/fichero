"""The Diary Entries step of a started recipe (`source.onboard.auto.diary-entries`, #5581), run by `runner._run_card`."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any


def run_entries(db: Any, card: dict[str, Any], documents: list[str], stop: Callable[[], bool],
                step: dict[str, Any]) -> tuple[str | None, str, str | None]:
    """A diary or register split into its dated entries (`source.onboard.auto.diary-entries`, #5581): the Diary
    Entries workflow's own splitter, with the step's model, over the pages that have text. The step's account
    (`entries`) says how many pages it split, how many had no text, and what it made of their entries."""
    from fichero_server.llm import LLMConfig
    from fichero_server.models import Document
    from fichero_server.workflows.tools.diary_entries import split_pages_into_entries

    pages = [page for page in (db.get(Document, doc_id) for doc_id in documents) if page is not None]
    with_text = [page for page in pages if (page.page_content or "").strip()]
    config = LLMConfig(provider=card["provider"], model=card["model"])
    try:
        _made, totals, errors, _lines = asyncio.run(split_pages_into_entries(
            db, with_text, config, stop=stop))
    except Exception as exc:  # noqa: BLE001 -- the model's failure, in its words, on the step
        step["entries"] = {"pages": len(with_text), "without_text": len(pages) - len(with_text)}
        return None, "failed", f"the entries were not split: {exc}"
    step["entries"] = {"pages": len(with_text), "without_text": len(pages) - len(with_text), **totals}
    if stop():  # stopped before its next page (#5609): `pages` says how many it split
        return None, "cancelled", "Stopped by you"
    if errors:
        return None, "failed", "; ".join(errors)
    return None, "done", None
