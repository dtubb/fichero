"""`runner.memory.background-embed-never-unloads-a-user-run` (#8112): with a fake Kraken that loads once per run, the embeds run after it.
"""
from __future__ import annotations

import time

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


def test_with_a_fake_kraken_and_a_fake_embedder_under_a_small_budget_kraken_loads_once_and_the_embeds_run_after(
    db, app_db, monkeypatch
):
    monkeypatch.setattr(jobs, "_scheduler", jobs._Scheduler())
    jobs.set_mode("automatic")
    monkeypatch.setenv("FICHERO_JOB_THROTTLE", "0")
    events: list[str] = []
    loads: list[str] = []
    monkeypatch.setitem(jobs.KINDS, EMBED_KIND, jobs.Kind(run=lambda _db, subject: events.append(f"embed:{subject}"),
                                                          model="embedder", lane="embed", name="Embed for search"))
    run = "run-8112b"
    runner._running_workflows[run] = {"status": "running", "workflow_name": "Transcribe (Kraken)"}
    monkeypatch.setattr(jobs, "_kraken_pages_in_flight", lambda: runner._running_workflows[run]["status"] == "running")
    try:
        for doc in ("p1", "p2", "p3"):  # the page's Kraken read: the model loads once, the save collects the embed
            if not loads:
                loads.append("kraken")
            events.append(f"kraken:{doc}")
            _save(db, doc, run)
            time.sleep(0.4)  # the gap between two pages, when an embed used to get in
        assert [e for e in events if e.startswith("embed")] == []
        runner._running_workflows[run]["status"] = "completed"
        assert release_held_embeds(run) == 3
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and len([e for e in events if e.startswith("embed")]) < 3:
            time.sleep(0.05)
    finally:
        runner._running_workflows.pop(run, None)
    assert loads == ["kraken"]
    assert events[:3] == ["kraken:p1", "kraken:p2", "kraken:p3"]
    assert sorted(events[3:]) == ["embed:p1", "embed:p2", "embed:p3"]
