"""`runner.local.embed-once-the-run-settles` (#8220): a line a recipe step writes queues no re-embed and no names re-read
until the run ends; a person's correction still queues both at once."""
from __future__ import annotations

import pytest

from fichero_server.actions.page_text_cache import REEMBED_KIND, REREAD_NAMES_KIND, queue_reembed
from fichero_server.execution import jobs, runner
from fichero_server.importers.derivatives import EMBED_KIND
from fichero_server.importers.embed_hold import release_held_embeds
from fichero_server.llm.working_lines import write_readings
from fichero_server.models import DocType, Document
from tests.unit.jobs.conftest import fresh_scheduler  # noqa: F401  (the jobs folder's reset this test relied on before its move)

pytest_plugins = ["tests._embed_hold_8112"]  # live_run: a running workflow, released on teardown


def _queued(db) -> dict[str, int]:
    rows = db.execute_fetchall("SELECT kind, count(*) FROM jobs WHERE kind IN (?, ?, ?) GROUP BY kind",
                               [REEMBED_KIND, REREAD_NAMES_KIND, EMBED_KIND])
    return {kind: n for kind, n in rows}


@pytest.fixture
def pages(db, monkeypatch):
    from fichero_server.importers import nlp_draft

    monkeypatch.setattr(nlp_draft, "auto_nlp_enabled", lambda: True)
    docs = [Document(name=f"p{i}", doc_type=DocType.file, page_content="") for i in range(5)]
    for doc in docs:
        db.save(doc)
    jobs.set_paused(True)  # nothing runs: what is queued is what is counted
    yield docs
    jobs.set_paused(False)


def _write(db, doc, run_id, text="line"):
    """What a write that changed the page's text does after it commits: queue its re-embed (`queue_reembed`)."""
    queue_reembed(db, [doc.id], run_id=run_id)


def test_the_action_layer_hands_the_writes_run_id_to_the_queue(db, pages, monkeypatch):
    """A recipe step's `write_readings` reaches `queue_reembed` with the run's id, and a person's edit with none."""
    from fichero_server.actions import page_text_cache

    seen = []
    monkeypatch.setattr(page_text_cache, "queue_reembed", lambda _db, ids, **kw: seen.append(kw.get("run_id")))
    write_readings(db, document_id=pages[0].id, readings=[(None, "x")], artifact_id=None, run_id="run-x")
    write_readings(db, document_id=pages[0].id, readings=[(None, "y")], artifact_id=None, run_id=None)
    assert seen == ["run-x", None]


def test_lines_written_under_a_live_run_queue_nothing_until_it_ends_then_one_embed_and_one_names_job_per_page(db, pages, live_run):
    for step in range(3):  # three writes of each page
        for doc in pages:
            _write(db, doc, live_run, f"text {step}")
    assert _queued(db) == {}, "a job was queued while the run was live"
    assert release_held_embeds(live_run) == 5
    assert _queued(db) == {EMBED_KIND: 5, REREAD_NAMES_KIND: 5}


def test_a_correction_with_no_run_queues_the_reembed_and_names_job_at_once(db, pages):
    _write(db, pages[0], None)
    assert _queued(db) == {REEMBED_KIND: 1, REREAD_NAMES_KIND: 1}


def test_a_run_that_has_ended_holds_nothing(db, pages):
    runner._running_workflows["done-8220"] = {"status": "completed"}
    try:
        _write(db, pages[0], "done-8220")
    finally:
        runner._running_workflows.pop("done-8220", None)
    assert _queued(db) == {REEMBED_KIND: 1, REREAD_NAMES_KIND: 1}
