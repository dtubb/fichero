"""Corrections to one page make one re-embed job and one names re-read job, each waiting for a quiet period; each new
correction pushes both later (#5360, `activity.derived.coalesced`)."""
from __future__ import annotations

import time

from fichero_server.actions.page_text_cache import QUIET_SECONDS, queue_reembed
from fichero_server.execution import jobs
from fichero_server.models import DocType, Document


def _run_after(db, doc_id, kind="make-a-vector"):
    row = db.execute_fetchone(
        "SELECT run_after FROM jobs WHERE kind = ? AND subject = ? AND state = 'waiting'", [kind, doc_id]
    )
    return row[0]


def test_a_run_of_corrections_is_one_job_held_back_and_pushed_later_by_each(db):
    doc = Document(name="Page", doc_type=DocType.file, page_content="x")
    db.save(doc)
    jobs.set_paused(True)
    try:
        queue_reembed(db, [doc.id])
        first = _run_after(db, doc.id)
        time.sleep(0.05)
        queue_reembed(db, [doc.id])
        second = _run_after(db, doc.id)
        count = db.execute_fetchone("SELECT count(*) FROM jobs WHERE kind = 'make-a-vector' AND subject = ?", [doc.id])[0]
    finally:
        jobs.set_paused(False)
    assert count == 1
    assert first is not None and second > first, "each correction pushes the quiet period later"
    assert QUIET_SECONDS > 0


def test_the_names_reread_waits_for_the_same_quiet_period_and_is_pushed_later_too(db, monkeypatch):
    """WHY: a scholar correcting line after line had the page's names read again after the first correction, on text
    they were still changing; the re-read now waits as the re-embed does."""
    from fichero_server.actions.page_text_cache import REREAD_NAMES_KIND
    from fichero_server.importers import nlp_draft

    monkeypatch.setattr(nlp_draft, "auto_nlp_enabled", lambda: True)
    doc = Document(name="Page", doc_type=DocType.file, page_content="x")
    db.save(doc)
    jobs.set_paused(True)
    try:
        queue_reembed(db, [doc.id])
        first = _run_after(db, doc.id, REREAD_NAMES_KIND)
        embed_first = _run_after(db, doc.id)
        time.sleep(0.05)
        queue_reembed(db, [doc.id])
        second = _run_after(db, doc.id, REREAD_NAMES_KIND)
        count = db.execute_fetchone("SELECT count(*) FROM jobs WHERE kind = ? AND subject = ?", [REREAD_NAMES_KIND, doc.id])[0]
    finally:
        jobs.set_paused(False)
    assert count == 1
    assert first is not None, "the names re-read ran at once, with no quiet period"
    assert first == embed_first, "one quiet period for both jobs of one correction"
    assert second > first, "each correction pushes the names re-read later"
