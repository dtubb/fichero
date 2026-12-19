"""Fixtures the #8112 embed-hold tests share: import them by name into a test module (a conftest is a pinned file)."""
from __future__ import annotations

import pytest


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
