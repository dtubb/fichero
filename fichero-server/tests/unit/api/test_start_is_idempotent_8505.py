"""Start is idempotent (`source.project.start-is-idempotent`, #8505 bug 2).

Why it matters: when `recipes start-project` times out client-side, the engine may already have queued
the run. A repeat Start must answer the run it started, never queue a duplicate the person cannot tell
apart from the first (and cannot cancel).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_server.models import Document, DocType


@pytest.fixture(autouse=True)
def _kraken_readers_on_this_mac(monkeypatch):
    from fichero_server.recipes import start

    monkeypatch.setattr(start, "_kraken_reader_here", lambda name: True)


RECIPE = {"fichero_recipe": 1, "id": "t/kraken", "version": "0.2.0", "title": "t", "steps": [
    {"id": "lines", "job": "find-lines", "model": {"kraken": "blla", "kraken_version": "bundled"}},
    {"id": "read", "job": "read-a-line", "model": {"zenodo": "10.5281/zenodo.13788177"}},
]}


@pytest.fixture(autouse=True)
def hold_the_run(monkeypatch):
    """Start queues the run; the tests here pin only which run a repeat answers, so no model is fetched."""
    from fichero_server.execution import jobs
    from fichero_server.recipes import start

    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)
    monkeypatch.setattr(start, "local_models_this_mac_cannot_serve", lambda runs, names=None: [])
    monkeypatch.setattr(start, "local_models_to_download", lambda runs: [])


def _save(client, recipe):
    r = client.put("/api/recipes/project", json={"answers": {"purpose": "transcribe", "cloud_allowed": False},
                                                 "recipe": recipe})
    assert r.status_code == 200, r.text


def _project_with_pages(client, db):
    pdf = Document(name="deed.pdf", doc_type=DocType.file)
    db.save(pdf)
    for n in (1, 2):
        db.save(Document(name=f"p{n}", doc_type=DocType.page, parent_id=pdf.id, sequence=n))
    _save(client, RECIPE)


def _start(client, key=None):
    headers = {"Idempotency-Key": key} if key else {}
    r = client.post("/api/recipes/project/start", json={}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["started"]["job_id"]


def test_a_repeat_with_the_same_key_answers_the_run_it_started(client, db):
    """A timed-out Start retried with the same Idempotency-Key gets the first run back, and no second run is queued."""
    _project_with_pages(client, db)
    first = _start(client, key="k-first")
    assert _start(client, key="k-first") == first


def test_a_repeat_with_the_same_arguments_within_the_window_answers_the_run_it_started(client, db):
    """With no key, the same project and arguments made within 120 seconds of the first Start are that Start again."""
    _project_with_pages(client, db)
    first = _start(client)
    assert _start(client) == first


def test_a_different_key_starts_a_new_run(client, db):
    """A new key is a new request: a second Start the person means to make is not swallowed."""
    _project_with_pages(client, db)
    first = _start(client, key="k-one")
    assert _start(client, key="k-two") != first


def test_a_repeat_after_the_window_with_no_key_starts_a_new_run(client, db, test_package):
    """Past the 120-second window a keyless Start is a new run, not the old one again."""
    from fichero_server.recipes.project import read_start, write_start

    _project_with_pages(client, db)
    first = _start(client)
    record = read_start(Path(test_package))
    write_start(Path(test_package), {**record, "started_at": "2020-01-01T00:00:00Z"})
    assert _start(client) != first
