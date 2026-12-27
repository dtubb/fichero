"""Names, Statements, Dates, Organise, Catalogue, Make a vector, Export and Publish through the real `runner._run_card`
(#8267): one Start over three pages in three folders, every step's rows read from the per-step recorder and each step's
own result read from the library. Models are stubbed where each step calls them (`_models`). Extract to a table and
Split into entries are covered by `test_structured_data_to_spec.py` and `test_catalogue_stage_6087.py`, whose fixtures
need their own job runner."""
# ruff: noqa: F811 -- pytest fixtures imported from the sibling tests are named as test arguments
from __future__ import annotations

import recipe_step_harness as harness

from tests.unit.recipes.test_a_run_through_every_step import STEPS as READING_STEPS
from tests.unit.recipes.test_a_run_through_every_step import _models
from tests.unit.recipes.test_every_stage_resumes_after_a_stop_1134 import (
    _all_pages,
    _described,
    _folders,
    _memory_is_not_the_question,  # noqa: F401  (autouse fixture)
)
from tests.unit.recipes.test_every_step_runs_to_spec import _search, embedded  # noqa: F401  (fixture)
from tests.unit.recipes.test_recipe_execution_to_spec import (  # noqa: F401  (fixtures)
    _finished,
    _recipe,
    _save,
    _start,
    engine,
    pages,
)

COUNTED = ("sql", "cloud_calls", "input_tokens", "output_tokens")
EXTRACTION = {s["id"]: s for s in READING_STEPS if s["id"] in ("lines", "leave", "read", "names", "dates", "find",
                                                               "statements", "catalogue")}


def _ran(client, db, pages, tmp_path, monkeypatch, embedded):
    from fichero_server.finddocs import store as finddocs_store
    from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity
    from fichero_server.recipes import run_view

    _models(monkeypatch)
    rows = harness.record_steps(monkeypatch)
    _folders(db, pages)
    export = {"id": "export", "job": "export", "settings": {"formats": ["pagexml"], "folder": str(tmp_path / "ed")}}
    site = {"id": "site", "job": "publish", "settings": {"where": str(tmp_path / "site")}}
    steps = [*EXTRACTION.values(), _search(), export, site]
    _save(client, _recipe(tmp_path, *steps))
    run = _finished(client, _start(client))
    why = [(s["steps"], s["state"], str(s.get("why"))[:120]) for s in run["steps"]]
    assert run["state"] == "done", why
    return steps, rows, {
        "names": lambda: [e.canonical_name for e in db.query(KnowledgeEntity)] == ["Juan"],
        "statements": lambda: [c.text for c in db.query(KnowledgeClaim) if c.svo_verb == "dixo"] == ["Juan dixo el testigo."] * 3,
        "find": lambda: sum(len(p.documents) for p in finddocs_store.proposals(db)) >= 1,
        "catalogue": lambda: _described(db) == {"Top", "Box 0", "Box 1"},
        "export": lambda: any((tmp_path / "ed").glob("**/*.xml")),
        "site": lambda: (tmp_path / "site" / "src" / "index.md").is_file(),
        _search()["id"]: lambda: set(embedded) == set(_all_pages(db)),
        # The stubbed reading holds no date, so Work out dates gives no page one: the count the run view shows is 0.
        "dates": lambda: run_view._pages_dated(db, _all_pages(db)) == 0,
    }


def test_every_extraction_and_output_step_runs_through_run_card_and_leaves_its_result(
        client, db, pages, tmp_path, engine, embedded, monkeypatch, with_material):
    steps, rows, results = _ran(client, db, pages, tmp_path, monkeypatch, embedded)
    for step in steps:
        mine = [r for r in rows if r["step"] == step["id"]]
        assert mine, (step["id"], sorted({r["step"] for r in rows}))
        for row in mine:
            assert row["state"] == "done" and set(harness.ROW_KEYS) <= set(row), row
            assert all(isinstance(row[k], int) and row[k] >= 0 for k in COUNTED), row
        if step["id"] in results:
            assert results[step["id"]](), step["id"]
