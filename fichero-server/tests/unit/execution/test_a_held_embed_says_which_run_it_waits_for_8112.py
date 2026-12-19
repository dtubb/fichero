"""`activity.lane.held-embed-says-why` (#8112): a held embed's row names the run it waits for."""
from __future__ import annotations

from fichero_server.execution import jobs
from fichero_server.importers.derivatives import EMBED_KIND
from fichero_server.importers.embed_hold import release_held_embeds

pytest_plugins = ["tests._embed_hold_8112"]  # the shared fixtures (a conftest is a pinned file)


def test_a_held_embed_says_which_run_it_waits_for_8112(db, live_run, monkeypatch, save_page):
    monkeypatch.setattr(jobs, "_kraken_pages_in_flight", lambda: True)
    save_page(db, "p1", live_run)
    release_held_embeds(live_run)
    row = db.execute_fetchone("SELECT id FROM jobs WHERE kind = ?", [EMBED_KIND])
    # `state_and_reason` is the one read every Activity surface (list, tree, run view) takes a row's state and reason from.
    state, reason = jobs.state_and_reason(db, row[0])
    assert state == "waiting"
    assert reason == "Waiting for Transcribe (Kraken) to finish"
