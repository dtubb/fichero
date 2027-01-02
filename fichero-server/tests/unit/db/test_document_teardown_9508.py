"""Removing a document takes its job rows the way Activity's delete does (#9508).

A job row is marked cleared, never hard-deleted, so the tree and Undo keep their record. A running row is skipped,
because a lane thread is still working on it. A job is matched by its subject, never by a document id in parent_id.
"""

from __future__ import annotations

from fichero_server.db.document_teardown import remove_document_subtree
from fichero_server.execution import jobs
from fichero_server.models import Document, DocType


def _doc(doc_id: str) -> Document:
    return Document(id=doc_id, name=doc_id, doc_type=DocType.file)


def _job(db, job_id: str, *, subject: str, state: str, parent_id: str | None = None) -> None:
    jobs._ensure(db)
    db.execute(
        "INSERT INTO jobs (id, kind, subject, state, created_at, parent_id) VALUES (?, 'test', ?, ?, now(), ?)",
        [job_id, subject, state, parent_id],
    )


def _job_row(db, job_id: str):
    return db.execute_fetchone("SELECT state, cleared_at FROM jobs WHERE id = ?", [job_id])


def test_a_finished_job_of_a_removed_document_is_marked_cleared_not_deleted(db):
    db.save(_doc("doc-9508-a"))
    _job(db, "job-9508-a", subject="doc-9508-a", state="done")

    remove_document_subtree(db, ["doc-9508-a"])

    row = _job_row(db, "job-9508-a")
    assert row is not None, "the finished job row was hard-deleted"
    assert row[1] is not None, "the finished job row was not marked cleared"


def test_a_running_job_of_a_removed_document_is_left_alone(db):
    db.save(_doc("doc-9508-b"))
    _job(db, "job-9508-b", subject="doc-9508-b", state="running")

    remove_document_subtree(db, ["doc-9508-b"])

    row = _job_row(db, "job-9508-b")
    assert row is not None, "a running job row was deleted under its lane thread"
    assert row[1] is None, "a running job row was marked cleared"


def test_a_job_whose_parent_id_equals_a_removed_document_id_is_not_touched(db):
    db.save(_doc("doc-9508-c"))
    _job(db, "job-9508-c", subject="some-other-subject", state="done", parent_id="doc-9508-c")

    remove_document_subtree(db, ["doc-9508-c"])

    row = _job_row(db, "job-9508-c")
    assert row is not None, "a job was deleted because its parent_id named a document id"
    assert row[1] is None, "a job was marked cleared because its parent_id named a document id"
