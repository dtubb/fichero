"""A name is anchored in the text it was read from; a modern spelling is a second name; an unanchorable name is a defect (#8360).

Behaviour: kg.review.extractor-reads-and-anchors-the-chosen-reading.
"""
# ruff: noqa: F811  (the imported `library` fixture is used by name)
from __future__ import annotations

import pytest

import fichero_server.workflows.tools.extract_all as extract_all_module
from fichero_server.db import Database
from fichero_server.models import KnowledgeEntity
from tests.unit.workflows.test_entities_read_the_working_pass import (  # noqa: F401
    _page,
    _run,
    library,
    module,
)


@pytest.fixture(autouse=True)
def _no_background_embedding(monkeypatch):
    monkeypatch.setattr(Database, "flush_deferred_embeddings", lambda self: None)


def _model_gives(monkeypatch, *people):
    async def model(**kwargs):
        return extract_all_module._EntitiesOnly(people=list(people), places=[], organizations=[], dates=[], events=[])

    monkeypatch.setattr(module, "chat_structured_with_fallback", model)


def test_a_name_the_page_writes_is_no_defect(library, tmp_path, monkeypatch):
    path, db, folder, _seen = library
    _page(db, folder, tmp_path, "a.jpg", imported=True)
    _model_gives(monkeypatch, {"name": "Anna Maria"})

    summary = _run(path, folder.id)["summary"]

    assert summary["defects"] == []
    assert summary["names_not_on_page"] == 0


def test_a_name_the_page_does_not_write_is_a_defect_row_not_a_note(library, tmp_path, monkeypatch):
    path, db, folder, _seen = library
    page = _page(db, folder, tmp_path, "a.jpg", imported=True)
    _model_gives(monkeypatch, {"name": "Bernardo Lopez"})

    summary = _run(path, folder.id)["summary"]

    assert summary["defects"] == [{"document_id": page.id, "name": "Bernardo Lopez", "why": module.NAME_NOT_WRITTEN}]


def test_the_modern_spelling_is_a_second_name_and_the_written_one_is_the_anchor(library, tmp_path, monkeypatch):
    path, db, folder, _seen = library
    _page(db, folder, tmp_path, "a.jpg", imported=True)
    _model_gives(monkeypatch, {"name": "Anna Maria", "modernised": "Ana María"})

    summary = _run(path, folder.id)["summary"]

    (entity,) = [e for e in db.query(KnowledgeEntity) if e.canonical_name == "Anna Maria"]
    assert "Ana María" in entity.aliases
    # The modern spelling is not on the page, yet it is no defect: the anchor is the name as written.
    assert summary["defects"] == []
    assert summary["names_not_on_page"] == 0
    assert not [e for e in db.query(KnowledgeEntity) if e.canonical_name == "Ana María"]


def test_a_page_that_fails_leaves_none_of_its_defects(library, tmp_path, monkeypatch):
    path, db, folder, _seen = library
    _page(db, folder, tmp_path, "a.jpg", imported=True)
    _page(db, folder, tmp_path, "b.jpg", imported=True)
    names = iter(["Anna Maria", "Bernardo Lopez"])

    async def model(**kwargs):
        return extract_all_module._EntitiesOnly(people=[{"name": next(names)}], places=[], organizations=[],
                                                dates=[], events=[])

    real_write = module.write_mentions

    def break_the_second_page(*args, **kwargs):
        if kwargs["name"] == "Bernardo Lopez":
            raise RuntimeError("the page's mentions cannot be written")
        return real_write(*args, **kwargs)

    monkeypatch.setattr(module, "chat_structured_with_fallback", model)
    monkeypatch.setattr(module, "write_mentions", break_the_second_page)

    result = _run(path, folder.id)

    assert "1 of 2 pages failed" in result["error"]
    # Bernardo Lopez is not written on its page (a defect) but its page rolled back: no defect row survives.
    assert result["summary"]["defects"] == []
