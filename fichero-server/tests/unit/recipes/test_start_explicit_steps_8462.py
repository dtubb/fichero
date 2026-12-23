"""Start given explicit steps runs each one or says why it skipped, and never says "started" when nothing will run
(#8462), tested to the spec `recipes.start-explicit-steps-run-or-say-skipped`
(docs/contributor_manual/specs/source/models-chains-and-projects.md).

WHY: `recipes start-project --steps read-a-page,tie-text-to-lines` on pages the first named step had already done
printed a workflow as started and exited 0; the done step ran on no page, and nothing said so.
The done state is stubbed at `done.split_done` (the one place that counts a step's done pages); the route is real.
"""

from __future__ import annotations

import pytest

from fichero_server.models import Document, DocType


@pytest.fixture(autouse=True)
def _kraken_readers_on_this_mac(monkeypatch):
    from fichero_server.recipes import start

    monkeypatch.setattr(start, "_kraken_reader_here", lambda name: True)


@pytest.fixture(autouse=True)
def hold_the_run(monkeypatch):
    """Start queues the run; these tests pin what Start answers, so the run waits (as test_start_is_the_first_yes)."""
    from fichero_server.execution import jobs
    from fichero_server.recipes import start

    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)
    monkeypatch.setattr(start, "local_models_this_mac_cannot_serve", lambda runs, names=None: [])
    monkeypatch.setattr(start, "local_models_to_download", lambda runs: [])


RECIPE = {"fichero_recipe": 1, "id": "t/explicit", "version": "0.2.0", "title": "t", "steps": [
    {"id": "lines", "job": "find-lines", "model": {"kraken": "blla", "kraken_version": "bundled"}},
    {"id": "dates", "job": "work-out-dates", "model": {}},  # its own workflow card (a rule extractor), not merged with Kraken's
]}


def _save(client, recipe):
    r = client.put("/api/recipes/project", json={"answers": {"purpose": "transcribe", "cloud_allowed": False},
                                                 "recipe": recipe})
    assert r.status_code == 200, r.text


def _pages(db):
    pdf = Document(name="deed.pdf", doc_type=DocType.file)
    db.save(pdf)
    for n in (1, 2):
        db.save(Document(name=f"p{n}", doc_type=DocType.page, parent_id=pdf.id, sequence=n))


def _find_lines_done_on_every_page(monkeypatch):
    """The find-lines step is done on both pages (as after a run that found their lines); the other steps count as they do."""
    from fichero_server.recipes import done

    real = done.split_done

    def split(db, card, pages, memo=None):
        if card.get("job") == "find-lines":
            return [], len(pages)
        return real(db, card, pages, memo=memo)

    monkeypatch.setattr(done, "split_done", split)


def test_named_steps_all_done_on_every_page_are_refused_and_said_skipped(client, db, monkeypatch):
    """Nothing would run, so Start does not answer as started: the 422 names the step skipped and the --redo hint."""
    _pages(db)
    _save(client, RECIPE)
    _find_lines_done_on_every_page(monkeypatch)

    r = client.post("/api/recipes/project/start", json={"steps": ["lines"]})

    assert r.status_code == 422, r.text
    assert "skipped: already done on 2 pages (use --redo)" in r.text
    assert client.get("/api/recipes/project/start").json()["started"] is None


def test_a_done_named_step_is_skipped_and_the_others_named_run(client, db, monkeypatch):
    """Explicit steps, one done and one not: the done one is in `skipped` with its count and the hint, the other runs."""
    _pages(db)
    _save(client, RECIPE)
    _find_lines_done_on_every_page(monkeypatch)

    r = client.post("/api/recipes/project/start", json={"steps": ["lines", "dates"]})

    assert r.status_code == 200, r.text
    body = r.json()
    skipped = [s for s in body["skipped"] if s["step"] == "lines"]
    assert skipped and skipped[0]["why"] == "skipped: already done on 2 pages (use --redo)", (
        body["skipped"], [(run["steps"], run.get("done"), run.get("of")) for run in body["runs"]])
    assert body["started"] is not None
    assert all("lines" not in run["steps"] for run in body["runs"])
    assert any("dates" in run["steps"] for run in body["runs"]), body["runs"]


def test_a_redo_runs_the_done_step_again(client, db, monkeypatch):
    """`--redo` on the same named step is the way to run it on pages already done (#5689)."""
    _pages(db)
    _save(client, RECIPE)
    _find_lines_done_on_every_page(monkeypatch)

    r = client.post("/api/recipes/project/start", json={"steps": ["lines"], "redo": ["lines"]})

    assert r.status_code == 200, r.text
    assert r.json()["started"] is not None
    assert any("lines" in run["steps"] for run in r.json()["runs"])
