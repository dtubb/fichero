"""A page resumed at open whose original is gone ends its thumbnail job failed, naming the file (#5408).

Spec: docs/contributor_manual/specs/importer/importer.md -- `importer.derivative-source-found-for-resumed-documents`.
WHY: opening a project logged "Derivative stage: source not found for 'SM_NPQ_C01_051'" for 51 pending pages, again at
every open, and nothing in Activity said which pages or what to do. Through the open's own re-queue
(`db.manager.resume_pending_derivatives`), the launch alert's Continue (`jobs.continue_after_quit`) and the real job
lane. If this regresses, the pages stay pending without a word and are queued again at every open.
"""
from __future__ import annotations

import time
from pathlib import Path

from PIL import Image

from fichero_server.db.manager import db_manager, resume_pending_derivatives
from fichero_server.execution import jobs
from fichero_server.importers import derivatives
from fichero_server.models import DocType, Document, FileType, Status


def _linked(db, path: Path) -> Document:
    doc = Document(name=path.name, doc_type=DocType.file, file_type=FileType.image, path=str(path),
                   status=Status.pending, metadata={"ingest_mode": "link", "source_path": str(path)})
    db.save(doc)
    return doc


def _wait_for(predicate, seconds=60.0):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


def _thumbnail_rows(db):
    return dict(db.execute_fetchall("SELECT subject, state FROM jobs WHERE kind = 'thumbnail'"))


def test_a_resumed_page_whose_original_is_gone_fails_naming_the_file_and_the_one_that_is_there_is_made(
        test_package, tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "_scheduler", jobs._Scheduler())
    monkeypatch.setattr(derivatives, "auto_nlp_enabled", lambda: False)
    db = db_manager.get_database(test_package)
    there = tmp_path / "notebook" / "SM_NPQ_C01_050.jpg"
    there.parent.mkdir()
    Image.new("RGB", (60, 80), "white").save(there)
    here, gone = _linked(db, there), _linked(db, tmp_path / "notebook" / "SM_NPQ_C01_051.jpg")
    jobs.set_paused(True)
    try:
        resume_pending_derivatives(db, test_package)
        jobs.continue_after_quit(db, None)
        jobs.set_paused(False)
        assert _wait_for(lambda: set(_thumbnail_rows(db).values()) <= {"done", "failed"} and len(_thumbnail_rows(db)) == 2), \
            _thumbnail_rows(db)
    finally:
        jobs.set_paused(False)

    assert _thumbnail_rows(db) == {here.id: "done", gone.id: "failed"}
    [(said,)] = db.execute_fetchall("SELECT reason FROM jobs WHERE kind = 'thumbnail' AND subject = ?", [gone.id])
    assert said == "SM_NPQ_C01_051.jpg isn't where it was imported from: Locate Originals…"

    resume_pending_derivatives(db, test_package)  # the next open
    assert _thumbnail_rows(db) == {here.id: "done", gone.id: "failed"}, "a failed page is not queued again by itself"
