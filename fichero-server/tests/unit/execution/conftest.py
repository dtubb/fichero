import pytest

from fichero_server.execution import jobs


@pytest.fixture(autouse=True)
def fresh_scheduler(monkeypatch, app_db):
    """A scheduler with nothing loaded and the pause off, per test: the module's scheduler and
    the pause are process-wide, and a model left loaded by another test would change the order."""
    monkeypatch.setattr(jobs, "_scheduler", jobs._Scheduler())
    jobs.set_mode("automatic")  # neither paused nor started (`activity.mode.start-stop`)
    yield
    jobs.set_mode("automatic")


@pytest.fixture
def live_run():
    """A running workflow whose saves collect their embeds (#8112); its hold is released on teardown."""
    from fichero_server.execution import runner
    from fichero_server.importers.embed_hold import release_held_embeds

    runner._running_workflows["run-8112"] = {"status": "running", "workflow_name": "Transcribe (Kraken)"}
    yield "run-8112"
    runner._running_workflows.pop("run-8112", None)
    release_held_embeds("run-8112")


@pytest.fixture
def embeds():
    """Count the embed jobs queued in a library."""
    from fichero_server.importers.derivatives import EMBED_KIND

    return lambda db: db.execute_fetchone("SELECT count(*) FROM jobs WHERE kind = ?", [EMBED_KIND])[0]


@pytest.fixture
def save_page():
    """A page's save, as a workflow step does it: queue its embed under the run."""
    from fichero_server.importers.derivatives import queue_embedding

    return lambda db, doc, run: queue_embedding(doc, library_path=str(db.path), db=db, run_id=run)
