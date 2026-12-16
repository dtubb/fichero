"""The page mark's shared parts and the action that takes it away (`kg.teach.page-is-marked-by-a-person`, #5545).

`page.unmark_checked` clears the mark a person set; its undo is `page.restore_checked` (api/routes/document/page_checked.py),
which puts back the mark the audit row recorded. The mark itself and its clearing rule: `knowledge/page_checked.py`.
"""
from __future__ import annotations

from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.knowledge.page_checked import Work, checked_state, put_mark, stored_mark
from fichero_server.models import Document

# The audit rows whose `before.previous` an undo may restore: the two writers of a mark.
MARK_WRITERS = ("page.mark_checked", "page.unmark_checked")


class PageMarkParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    work: Work


def marked_page(db: Database, document_id: str) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")
    return document


def mark_spec(document: Document, work: str, previous: dict | None, audit_id: str | None = None) -> ChangeSpec:
    return ChangeSpec(
        domains=["document"], target_ids=[document.id], before={"previous": previous},
        after={"document_id": document.id, "work": work, **({"audit_id": audit_id} if audit_id else {})},
        audit_id=audit_id, emit_type="document.updated",
        document_ids=[document.id],
    )


@action("page.unmark_checked", PageMarkParams, domains=["document"], undoable=True,
        invert=lambda before, after, ctx: ("page.restore_checked", {**after, "previous": before["previous"]})
        if after else None)
def _action_unmark(db: Database, params: PageMarkParams, ctx: ActionContext):
    """A person takes the mark away; undo puts it back."""
    document = marked_page(db, params.document_id)
    previous = stored_mark(document, params.work)
    put_mark(db, document, params.work, None)
    return checked_state(db, document, params.work), mark_spec(document, params.work, previous, uuid4().hex)
