"""`activity.lane.held-embed-says-why` (#8112): a held embed's row names the run it waits for.
"""
from __future__ import annotations


import pytest

from fichero_server.execution import jobs, runner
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


def test_a_held_embed_says_which_run_it_waits_for_8112(db, live_run, monkeypatch):
    monkeypatch.setattr(jobs, "_kraken_pages_in_flight", lambda: True)
    _save(db, "p1", live_run)
    release_held_embeds(live_run)
    row = db.execute_fetchone("SELECT id FROM jobs WHERE kind = ?", [EMBED_KIND])
    reason = jobs.waiting_reason(db, row[0], EMBED_KIND)
    assert reason == "Waiting for Transcribe (Kraken) to finish"
