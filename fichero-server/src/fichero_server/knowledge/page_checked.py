"""A page marked checked, per kind of work (`kg.teach.page-is-checked-for-names`, #5545).

A person's mark says every name (or statement) on the page is confirmed or placed and what is left is not one. It
lives in `Document.metadata[CHECKED][work]` with who made it, when, and the SHA-256 of the page text the names were
found on (`extract_entities_only._transcription_text`, the text a mention's offsets count in). A mark whose text no
longer matches reads as cleared, in words. The text is compared on every read; no writer of the text clears the
mark itself.
"""
from __future__ import annotations

import hashlib
from typing import Any, Iterable, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field

from fichero_server.models import Document

CHECKED = "checked_for"
Work = Literal["names", "statements"]
WORKS: tuple[str, ...] = get_args(Work)


class PageMark(BaseModel):
    """The stored shape of a mark; an undo's `previous` must parse as one, so a client cannot write another."""
    model_config = ConfigDict(extra="forbid")

    by: str | None = None
    at: str
    text_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def page_text_sha(db: Any, document: Document) -> str:
    from fichero_server.workflows.tools.extract_entities_only import _transcription_text

    return hashlib.sha256(_transcription_text(document, db).encode("utf-8")).hexdigest()


def stored_mark(document: Document, work: str) -> dict | None:
    return ((document.metadata or {}).get(CHECKED) or {}).get(work)


def put_mark(db: Any, document: Document, work: str, mark: dict | None) -> None:
    """Write (or, with None, take away) the page's mark for `work`."""
    metadata = dict(document.metadata or {})
    marks = {k: v for k, v in (metadata.get(CHECKED) or {}).items() if k != work}
    if mark is not None:
        marks[work] = mark
    metadata[CHECKED] = marks
    document.metadata = metadata
    db.save(document)


def new_mark(db: Any, document: Document, actor: str | None) -> dict:
    from fichero_server.core.timeutil import utc_now

    return {"by": actor, "at": utc_now().isoformat(), "text_sha256": page_text_sha(db, document)}


def checked_state(db: Any, document: Document, work: str) -> dict:
    """`{"checked", "by", "at", "cleared"}`: checked only while the page's text is the one the mark was made on;
    a mark on text that has changed since reads `cleared` in words, naming who made it and when."""
    mark = stored_mark(document, work)
    if not isinstance(mark, dict) or not isinstance(mark.get("text_sha256"), str):
        return {"checked": False, "by": None, "at": None, "cleared": None}
    by, at = mark.get("by"), mark.get("at")
    if mark["text_sha256"] != page_text_sha(db, document):
        return {"checked": False, "by": by, "at": at,
                "cleared": f"the page's text changed after the mark ({by}, {at}); check it again"}
    return {"checked": True, "by": by, "at": at, "cleared": None}


def checked_pages(db: Any, document_ids: Iterable[str], work: str) -> list[str]:
    """The ids among `document_ids` whose mark for `work` stands, in the order given."""
    out = []
    for document_id in document_ids:
        document = db.get(Document, document_id)
        if document is not None and checked_state(db, document, work)["checked"]:
            out.append(document_id)
    return out
