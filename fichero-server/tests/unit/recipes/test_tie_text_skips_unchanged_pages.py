"""Tie Text to Lines knows what it has done (#7329, `recipes-run.speed.reruns-only-what-changed`): a page whose best reading is
already tied to its working lines is done, one with a new reading or new lines is not, and the plan no longer says "cannot tell".

WHY: the plan said "cannot tell what is done; runs on every page" and the step walked every page again."""

from __future__ import annotations

from types import SimpleNamespace

from fichero_server.models import DocType, Document, FileType
from fichero_server.recipes import done

CARD = {"steps": ["tie"], "job": "tie-text-to-lines", "card": "workflow", "model": "m"}


def _page(db, name):
    doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image)
    db.save(doc)
    return doc.id


def test_a_page_with_no_reading_or_no_lines_is_not_done(client, db):
    page = _page(db, "bare")
    assert done.split_done(db, CARD, [page]) == ([page], 0)


def test_tied_pages_are_skipped_and_changed_ones_run(client, db, monkeypatch):
    tied, changed = _page(db, "tied"), _page(db, "changed")
    monkeypatch.setattr("fichero_server.checking.tie_text.page_reading", lambda _db, doc: SimpleNamespace(id=f"r-{doc}"))
    monkeypatch.setattr("fichero_server.llm.working_lines.working_lines", lambda _db, doc: SimpleNamespace(lines=[doc]))
    monkeypatch.setattr("fichero_server.checking.tie_text._already_tied", lambda _db, lines, rid: lines == [tied] and rid == f"r-{tied}")
    assert done.split_done(db, CARD, [tied, changed]) == ([changed], 1)
