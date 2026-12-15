"""`activity.waiting-says-why` and the import queue's count (#5690): "Processing imported pages" counts pages, each
once.

Spec: docs/contributor_manual/specs/ui/activity-pane.md. WHY (2026-10-11, the MCP onboarding walk):
a 92-page project's import queue counted 178: every page with its own text was counted when queued and again by
its embed (the page itself among the embed's targets). A PDF's pages are still added to the count, one each, by
its thumbnail job as each page's picture lands (#3308).
"""
from __future__ import annotations

from types import SimpleNamespace

from fichero_server.importers import derivatives
from fichero_server.models import FileType

LIB = "/tmp/counted-once-5690.fichero"


class _Db:
    def __init__(self, children=()):
        self.children = list(children)

    def query(self, _model, parent_id=None):
        return self.children

    def has_embedding(self, _doc_id):
        return True  # already embedded: the count is what is under test, not the embedding


def _page(doc_id, file_type=FileType.image):
    return SimpleNamespace(id=doc_id, page_content="vendió Juan una casa", file_type=file_type)


def _count():
    state = derivatives._progress.get(derivatives._key(LIB))
    return (state["done"], state["total"]) if state else None


def test_a_page_with_its_own_text_is_one_page():
    derivatives._progress.pop(derivatives._key(LIB), None)
    derivatives._progress_add(LIB, 1)
    derivatives._embed_document_tree(_page("p1"), _Db(), LIB)
    assert _count() == (0, 1), "its embed is the same page, not another"
    derivatives._progress_tick(LIB)  # the stage's own end
    assert _count() is None, "done: 1 of 1"


def test_a_pdfs_pages_are_added_one_each(monkeypatch):
    """The thumbnail job adds them and counts each as its picture lands (#3308); the embed adds none."""
    from fichero_server.api import change_stream
    from fichero_server.db import storage
    from fichero_server.models import DocType

    monkeypatch.setattr(storage, "ensure_thumbnail", lambda page, **kwargs: f"{page.id}.jpg")
    monkeypatch.setattr(change_stream, "emit_change", lambda *args, **kwargs: None)
    derivatives._progress.pop(derivatives._key(LIB), None)
    derivatives._progress_add(LIB, 1)
    pdf = _page("book", FileType.pdf)
    pages = [_page("b1", None), _page("b2", None)]
    for page in pages:
        page.doc_type = DocType.page
    db = _Db(pages)
    derivatives._pdf_page_pictures(pdf, db, LIB)
    assert _count() == (2, 3), "the book and its two pages, two of them done"
    derivatives._embed_document_tree(pdf, db, LIB)
    assert _count() == (2, 3), "the embed counts no page again"
    derivatives._progress.pop(derivatives._key(LIB), None)


def test_a_page_whose_picture_fails_says_why_and_is_counted(monkeypatch):
    """The failure is recorded on the page (`derivative_error`, the key a retry selects on), not only logged."""
    from fichero_server.api import change_stream
    from fichero_server.db import storage
    from fichero_server.models import DocType

    def render(page, **kwargs):
        if page.id == "b1":
            raise ValueError("no such page in the file")
        return f"{page.id}.jpg"

    monkeypatch.setattr(storage, "ensure_thumbnail", render)
    monkeypatch.setattr(change_stream, "emit_change", lambda *args, **kwargs: None)
    derivatives._progress.pop(derivatives._key(LIB), None)
    derivatives._progress_add(LIB, 1)
    pages = [_page("b1", None), _page("b2", None)]
    for page in pages:
        page.doc_type = DocType.page
        page.metadata = {}
    db = _Db(pages)
    db.get = lambda _model, doc_id: next(page for page in pages if page.id == doc_id)
    db.save = lambda doc: None
    derivatives._pdf_page_pictures(_page("book", FileType.pdf), db, LIB)
    assert pages[0].metadata == {"derivative_error": "ValueError: no such page in the file"}
    assert pages[1].metadata == {}
    assert _count() == (2, 3), "the failed page is still a page the queue is done with"
    derivatives._progress.pop(derivatives._key(LIB), None)
