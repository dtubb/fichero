"""`runner.local.embed-once-the-run-settles` (#8112): a live run's saves collect their embeds, queued once per page when the run settles.
"""
from __future__ import annotations


import pytest

from fichero_server.execution import runner
from fichero_server.importers.derivatives import EMBED_KIND, queue_embedding
from fichero_server.importers.embed_hold import release_held_embeds


@pytest.fixture
def live_run():
    runner._running_workflows["run-8112"] = {"status": "running", "workflow_name": "Transcribe (Kraken)"}
    yield "run-8112"
    runner._running_workflows.pop("run-8112", None)
    release_held_embeds("run-8112")


def _embeds(db):
    return db.execute_fetchone("SELECT count(*) FROM jobs WHERE kind = ?", [EMBED_KIND])[0]


def _save(db, doc, run):
    queue_embedding(doc, library_path=str(db.path), db=db, run_id=run)


def test_a_multi_step_reading_run_over_n_documents_queues_n_embeds_after_its_last_step_and_none_during(db, live_run):
    for _step in range(3):  # three steps save every page again
        for doc in ("p1", "p2", "p3"):
            _save(db, doc, live_run)
    assert _embeds(db) == 0
    runner._running_workflows[live_run]["status"] = "completed"
    assert release_held_embeds(live_run) == 3
    assert _embeds(db) == 3  # one per page, not nine


def test_a_run_that_stops_early_queues_the_pages_it_saved(db, live_run):
    _save(db, "p1", live_run)
    runner._running_workflows[live_run]["status"] = "failed"
    release_held_embeds(live_run)
    assert _embeds(db) == 1


def test_a_save_outside_a_live_run_embeds_at_once(db):
    queue_embedding("solo", library_path=str(db.path), db=db, run_id="no-such-run")
    queue_embedding("solo2", library_path=str(db.path), db=db)
    assert _embeds(db) == 2
