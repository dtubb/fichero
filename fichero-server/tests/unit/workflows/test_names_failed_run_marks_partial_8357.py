"""A names run that fails keeps what its pages made and marks it partial; the run says where it covered (#8357).

WHY: the step failed 90 of 90 pages on one folder yet stored 27 entities from 4 pages under the failed run, with
nothing saying so. Ruled 2026-12-23 (manager): keep them, mark them partial with the run id and the error, and
report the coverage per folder.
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
    """The step embeds what it stored on a background thread; these tests are about the run record, so that thread
    must not try to load the embedding model (it errored a later test when the machine holds none)."""
    monkeypatch.setattr(Database, "flush_deferred_embeddings", lambda self: None)


def _fail_the_second_page(monkeypatch):
    calls: list[str] = []

    async def model(**kwargs):
        calls.append(kwargs["prompt"])
        if len(calls) > 1:
            raise ValueError("1 validation error for ContentRepresentation: kind key None")
        return extract_all_module._EntitiesOnly(people=[{"name": "Anna Maria"}], places=[], organizations=[],
                                                dates=[], events=[])

    monkeypatch.setattr(module, "chat_structured_with_fallback", model)


def test_a_failed_page_fails_the_run_and_marks_what_the_other_pages_stored(library, tmp_path, monkeypatch):
    path, db, folder, _seen = library
    _page(db, folder, tmp_path, "a.jpg", imported=True)
    bad = _page(db, folder, tmp_path, "b.jpg", imported=True)
    _fail_the_second_page(monkeypatch)

    result = _run(path, folder.id)

    assert "1 of 2 pages failed" in result["error"] and "validation error" in result["error"]
    (entity,) = [e for e in db.query(KnowledgeEntity) if e.canonical_name == "Anna Maria"]
    partial = entity.metadata["partial_run"]
    assert partial["run_id"] == "entities-read-the-working-pass" and "validation error" in partial["error"]
    assert result["summary"]["partial"]["entity_ids"] == [entity.id]
    (failed,) = result["summary"]["left_out"]
    assert failed["document_id"] == bad.id and "validation error" in failed["why"]


def test_the_summary_reports_each_folders_coverage(library, tmp_path, monkeypatch):
    path, db, folder, _seen = library
    _page(db, folder, tmp_path, "a.jpg", imported=True)
    _page(db, folder, tmp_path, "b.jpg", imported=True)
    _page(db, folder, tmp_path, "blank.jpg", imported=False)
    _fail_the_second_page(monkeypatch)

    (row,) = _run(path, folder.id)["summary"]["coverage"]

    assert (row["folder_id"], row["folder"]) == (folder.id, "Corpus")
    assert (row["pages_selected"], row["pages_read"], row["pages_extracted"]) == (3, 2, 1)
    assert sorted(f["name"] for f in row["pages_failed"]) == ["b.jpg", "blank.jpg"]
    assert {f["name"]: f["why"] for f in row["pages_failed"]}["blank.jpg"] == module.NO_TEXT


def test_a_run_with_no_failed_page_marks_nothing(library, tmp_path):
    path, db, folder, _seen = library
    _page(db, folder, tmp_path, "a.jpg", imported=True)

    result = _run(path, folder.id)

    assert not result.get("error") and "partial" not in result["summary"]
    assert all("partial_run" not in e.metadata for e in db.query(KnowledgeEntity))
    assert result["summary"]["coverage"][0]["pages_extracted"] == 1


def test_a_page_whose_names_cannot_be_written_leaves_no_entity_counted_or_marked(library, tmp_path, monkeypatch):
    path, db, folder, _seen = library
    _page(db, folder, tmp_path, "a.jpg", imported=True)
    _page(db, folder, tmp_path, "b.jpg", imported=True)
    names = iter(["Anna Maria", "Bernardo Lopez"])

    async def model(**kwargs):
        return extract_all_module._EntitiesOnly(people=[{"name": next(names)}], places=[], organizations=[],
                                                dates=[], events=[])

    real_write = module.write_mentions
    writes: list[str] = []

    def write_then_break(*args, **kwargs):
        writes.append(kwargs["name"])
        if len(writes) > 1:
            raise RuntimeError("the page's mentions cannot be written")
        return real_write(*args, **kwargs)

    monkeypatch.setattr(module, "chat_structured_with_fallback", model)
    monkeypatch.setattr(module, "write_mentions", write_then_break)

    result = _run(path, folder.id)

    assert "1 of 2 pages failed" in result["error"]
    stored = {e.canonical_name: e for e in db.query(KnowledgeEntity)}
    assert "Anna Maria" in stored and "Bernardo Lopez" not in stored
    assert result["summary"]["entities_created"] == 1
    assert result["summary"]["partial"]["entity_ids"] == [stored["Anna Maria"].id]
