"""`GET /api/claims/{id}/revisions` answers the app's own caller, and pages (#7972)."""

from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from fichero_server.api.routes.claim import revisions as route
from fichero_server.knowledge import statement_revisions as sr

from ._shape_helpers import claim


def _statement_with_versions(db, versions: int):
    c = claim(text="v0").model_copy(update={"source_document_id": "doc-1"})
    db.save(c)
    for n in range(1, versions + 1):
        c = c.model_copy(update={"text": f"v{n}"})
        with sr.changing(kind="edit", by="tester", by_kind="person"):
            db.save(c)
    return c


def _list(db, claim_id, *, limit=100, offset=0):
    return asyncio.run(route.list_claim_revisions(claim_id, request=None, limit=limit, offset=offset, db=db))


def test_the_whole_library_caller_reads_the_history_of_a_statement_on_a_page(db, monkeypatch):
    """`document_reader` answers None for a caller who may read every page (the Mac app): that is not a refusal."""
    monkeypatch.setattr(route, "optional_library_path", lambda request: None)
    monkeypatch.setattr(route, "document_reader", lambda request, path: None)
    c = _statement_with_versions(db, 2)
    assert [r.before["text"] for r in _list(db, c.id).items] == ["v0", "v1"]


def test_a_caller_who_may_not_read_the_page_is_refused(db, monkeypatch):
    monkeypatch.setattr(route, "optional_library_path", lambda request: None)
    monkeypatch.setattr(route, "document_reader", lambda request, path: lambda document_id: False)
    c = _statement_with_versions(db, 1)
    with pytest.raises(HTTPException) as refused:
        _list(db, c.id)
    assert refused.value.status_code == 403


def test_the_list_pages_and_count_stays_the_total(db, monkeypatch):
    monkeypatch.setattr(route, "optional_library_path", lambda request: None)
    monkeypatch.setattr(route, "document_reader", lambda request, path: None)
    c = _statement_with_versions(db, 5)
    page = _list(db, c.id, limit=2, offset=1)
    assert page.count == 5
    assert [r.before["text"] for r in page.items] == ["v1", "v2"]
    tail = _list(db, c.id, limit=2, offset=4)
    assert tail.count == 5
    assert [r.before["text"] for r in tail.items] == ["v4"]


def test_an_unknown_statement_is_not_found(db):
    with pytest.raises(HTTPException) as missing:
        _list(db, "nope")
    assert missing.value.status_code == 404


def test_a_page_of_the_history_is_one_window_in_the_history_order(db):
    from fichero_server.knowledge.statement_revisions import history, history_page

    c = _statement_with_versions(db, 5)
    whole = [r.id for r in history(db, c.id)]
    assert [r.id for r in history_page(db, c.id, 2, 1)] == whole[1:3]
    assert [r.id for r in history_page(db, c.id, 10, 4)] == whole[4:]
