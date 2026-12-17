"""Teach a model from the start sheet (#5941, #6588, #7819; `compute.tune.start`): the routes the app's Start, watch and
Stop follow. The app starts a run from the pages a trained model's card names, so the card read by
`GET /api/training/model` carries them (the pages it taught from and the pages kept back); the run it starts is read by
`GET /api/training/jobs/{id}` and stopped by `POST /api/training/jobs/{id}/cancel`. Hugging Face is replaced by `FakeHub`.
Nothing is trained, downloaded or sent."""
# ruff: noqa: F811  (the fixtures imported from test_training_job are pytest fixtures, used by name)
from __future__ import annotations

import pytest

from tests.unit.training.test_models_live_in_the_project import _train_reader
from tests.unit.training.test_training_job import (  # noqa: F401  (fixtures)
    FakeHub,
    full_size_notebook,
    isolated,
    notebook,
)

pytestmark = pytest.mark.usefixtures("project_says_yes")


def test_a_trained_models_card_names_the_pages_to_teach_from_and_the_pages_kept_back(db, notebook, client):
    reader = _train_reader(db, notebook)

    card = client.get("/api/training/model", params={"model": reader}).json()["card"]

    assert card["training_set"]["trained_on"], "the card names no page it taught from: Start has nothing to send"
    assert [h["document_id"] for h in card["held_out"]] == [notebook.test_page.id]


def test_the_run_is_read_and_stopped_through_its_job(db, notebook, client):
    from fichero_server.training import job as training_job
    from tests.unit.training.test_models_live_in_the_project import _request

    hub = FakeHub()
    started = training_job.start(db, _request(notebook), started_by="historian", target_factory=lambda: hub)

    status = client.get(f"/api/training/jobs/{started['job_id']}")
    assert status.status_code == 200 and status.json()["job_id"] == started["job_id"]
    assert status.json()["state"] in ("waiting", "running")

    stopped = client.post(f"/api/training/jobs/{started['job_id']}/cancel")
    assert stopped.status_code == 200 and stopped.json()["job_id"] == started["job_id"]
    assert client.get(f"/api/training/jobs/{started['job_id']}").json()["state"] != "running"


def test_a_finished_run_says_how_its_held_out_score_stands_on_the_job_the_app_follows(db, notebook, client):
    """WHY: the sheet's last line is the run's score on pages it never saw; the job route the sheet follows carries it
    (scoring, or not measured with why), where it was dropped before."""
    from fichero_server.training import job as training_job
    from tests.unit.training.test_models_live_in_the_project import _request, _subject

    hub = FakeHub()
    started = training_job.start(db, _request(notebook), started_by="historian", target_factory=lambda: hub)
    training_job.run(db, _subject(db, started["job_id"]), target=hub, sleep=lambda s: None)

    status = client.get(f"/api/training/jobs/{started['job_id']}").json()

    assert status["state"] == "done" and status["reader_id"]
    assert status["held_out_score"]["state"] in ("scoring", "not measured")


def test_a_run_whose_phase_is_done_reads_as_done_while_its_queue_row_still_runs(db, notebook, client):
    """WHY: the runner marks the phase done before it returns; until the queue row flips, the route the sheet follows
    must already say done (the sheet stops watching), and Stop in that window ends nothing."""
    from fichero_server.training import job as training_job
    from tests.unit.training.test_models_live_in_the_project import _request

    hub = FakeHub()
    started = training_job.start(db, _request(notebook), started_by="historian", target_factory=lambda: hub)
    job_id = started["job_id"]
    db.execute("UPDATE jobs SET state = 'running' WHERE id = ?", (job_id,))
    _state, detail = training_job._row(db, job_id)
    training_job._save(db, job_id, detail, phase="done")
    assert training_job._row(db, job_id)[0] == "running"

    assert client.get(f"/api/training/jobs/{job_id}").json()["state"] == "done"

    assert client.post(f"/api/training/jobs/{job_id}/cancel").status_code == 200
    assert client.get(f"/api/training/jobs/{job_id}").json()["state"] == "done"
