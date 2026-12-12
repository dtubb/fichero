"""A page marked checked for names or statements (`kg.teach.page-is-checked-for-names`, #5545). Records and the
clearing rule: `knowledge/page_checked.py`.

The write is the audited, undoable action `page.mark_checked` (undo: `page.restore_checked` puts back the mark
that was there before). No endpoints of its own: the router is included in `api/main.py` only so that importing this
module registers the two actions. A read route comes with the app's caller (the endpoint coverage matrix counts a route
no app code calls as a gap); until then the state is `knowledge/page_checked.checked_state`, which each action returns.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.knowledge.page_checked import PageMark, Work, checked_state, new_mark, put_mark, stored_mark
from fichero_server.models import Document

router = APIRouter(prefix="/pages")


def _page(db: Database, document_id: str) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")
    return document


class PageMarkParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    work: Work


class PageRestoreMarkParams(PageMarkParams):
    #: The mark as it was before (None: there was none).
    previous: Optional[PageMark] = None


def _spec(document: Document, work: str, previous: dict | None) -> ChangeSpec:
    return ChangeSpec(
        domains=["document"], target_ids=[document.id], before={"previous": previous},
        after={"document_id": document.id, "work": work}, emit_type="document.updated",
        document_ids=[document.id],
    )


@action("page.mark_checked", PageMarkParams, domains=["document"], undoable=True,
        invert=lambda before, after, ctx: ("page.restore_checked", {**after, "previous": before["previous"]})
        if after else None)
def _action_mark(db: Database, params: PageMarkParams, ctx: ActionContext):
    """Every name (or statement) on this page is confirmed or placed, and what is left is not one."""
    document = _page(db, params.document_id)
    previous = stored_mark(document, params.work)
    put_mark(db, document, params.work, new_mark(db, document, ctx.actor or None))
    return checked_state(db, document, params.work), _spec(document, params.work, previous)


@action("page.restore_checked", PageRestoreMarkParams, domains=["document"], undoable=False)
def _action_restore(db: Database, params: PageRestoreMarkParams, ctx: ActionContext):
    document = _page(db, params.document_id)
    previous = stored_mark(document, params.work)
    put_mark(db, document, params.work, params.previous.model_dump() if params.previous else None)
    return checked_state(db, document, params.work), _spec(document, params.work, previous)
