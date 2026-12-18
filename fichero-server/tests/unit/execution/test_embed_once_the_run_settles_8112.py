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


def test_a_twenty_page_run_queues_one_embed_per_document_after_it_ends_not_twenty(db, live_run):
    docs = [f"doc{i}" for i in range(20)]
    for _step in range(2):  # two steps save each of the twenty pages
        for doc in docs:
            _save(db, doc, live_run)
    assert _embeds(db) == 0
    assert release_held_embeds(live_run) == 20
    assert _embeds(db) == 20


def test_a_run_that_fails_at_step_3_of_5_queues_one_embed_per_settled_document_after_it_stops(db, live_run):
    for step in range(3):  # steps 1 to 3 save; step 3 fails and steps 4 and 5 never run
        for doc in ("p1", "p2"):
            _save(db, doc, live_run)
        assert _embeds(db) == 0, f"step {step + 1} queued an embed while the run was live"
    runner._running_workflows[live_run]["status"] = "failed"
    assert release_held_embeds(live_run) == 2
    assert _embeds(db) == 2


@pytest.mark.parametrize("status", ["cancelled", "paused"])
def test_a_cancelled_or_paused_run_queues_the_embeds_of_its_settled_documents(db, live_run, status):
    for doc in ("p1", "p2", "p3"):
        _save(db, doc, live_run)
    assert _embeds(db) == 0
    runner._running_workflows[live_run]["status"] = status
    assert release_held_embeds(live_run) == 3
    assert _embeds(db) == 3


def test_a_recipe_without_a_search_stage_holds_its_steps_pages_until_its_last_step(db):
    from fichero_server.recipes.runner import end_search_watch

    runner._running_workflows["step-a"] = {"status": "running", "recipe_run": "recipe-8112"}
    runner._running_workflows["step-b"] = {"status": "running", "recipe_run": "recipe-8112"}
    try:
        _save(db, "p1", "step-a")
        assert release_held_embeds("step-a") == 0  # the first step's workflow ends: nothing is queued
        _save(db, "p1", "step-b")
        _save(db, "p2", "step-b")
        assert release_held_embeds("step-b") == 0
        assert _embeds(db) == 0
        end_search_watch(db, "recipe-8112", "owner")  # the recipe's last step has finished
        assert _embeds(db) == 2
    finally:
        runner._running_workflows.pop("step-a", None)
        runner._running_workflows.pop("step-b", None)
        release_held_embeds("recipe-8112")


def test_a_failing_release_does_not_raise_into_the_runs_cleanup(db, live_run, monkeypatch):
    from fichero_server.importers import derivatives

    _save(db, "p1", live_run)
    monkeypatch.setattr(derivatives, "_enqueue_embeds", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db closed")))
    assert release_held_embeds(live_run) == 0
