"""`hands.heldout.every-builder-refuses` (#6969): a page drawn held out (`training.held_out`) is in no set a model
learns from, and every function under `training/` that walks a scope's pages asks `is_held_out`."""
from __future__ import annotations

import ast
from pathlib import Path

import fichero_server.training
from fichero_server.training import held_out
from fichero_server.training.kraken_set import PERSON, export_training_set
from fichero_server.training.yolo_set import export_region_set
from tests.unit.training.test_distill_reasoning_to_spec import CHECKED, TEACHER as REASONER, _run, models, project  # noqa: F401
from tests.unit.training.test_held_out_one_in_ten import _correct
from tests.unit.training.test_kraken_training_set import TEACHER, _page, notebook  # noqa: F401  (the fixture)
from tests.unit.training.test_yolo_regions_training import corrected  # noqa: F401  (the fixture)


def _draw_held_out(db, monkeypatch, page) -> None:
    monkeypatch.setattr(held_out, "SHARE", 1)  # every page drawn falls held out
    held_out.draw_on_correction(db, page.id)
    assert held_out.is_held_out(db, page.id)


def test_a_teachers_kraken_set_leaves_a_drawn_page_out_and_lists_it(db, tmp_path, notebook, monkeypatch):  # noqa: F811
    kept, test = (_page(db, tmp_path, f"SM_NPQ_C09_00{i}", notebook) for i in (1, 2))
    _draw_held_out(db, monkeypatch, test)
    out = tmp_path / "set"
    made = export_training_set(db, scope_ids=[notebook.id], teacher=TEACHER, held_out_ids=[], out_dir=out)

    assert [p.document_id for p in made.pages] == [kept.id]
    assert made.held_out == [{"document_id": test.id, "name": test.name}]
    assert not list(out.glob("SM_NPQ_C09_002*"))


def test_the_persons_set_shown_by_the_preview_route_leaves_a_drawn_page_out(client, db, tmp_path, notebook,  # noqa: F811
                                                                           monkeypatch):
    kept, test = (_page(db, tmp_path, f"SM_NPQ_C09_00{i}", notebook) for i in (1, 2))
    monkeypatch.setattr(held_out, "SHARE", 10**9)  # no page falls held out by the hash
    _correct(client, db, kept)
    monkeypatch.setattr(held_out, "SHARE", 1)
    _correct(client, db, test)
    assert held_out.drawn(db) == {kept.id: False, test.id: True}

    r = client.get("/api/training/set", params={"teacher": PERSON, "scope_ids": [notebook.id]})
    assert r.status_code == 200, r.text
    assert (r.json()["pages"], r.json()["lines"]) == (1, 1)
    assert r.json()["held_out"] == [{"document_id": test.id, "name": test.name}]


def test_the_region_set_leaves_a_drawn_page_out_of_training_and_of_validation(db, tmp_path, corrected, monkeypatch):  # noqa: F811
    folder, first, second = corrected
    _draw_held_out(db, monkeypatch, second)
    made = export_region_set(db, scope_ids=[folder.id], held_out_ids=[], out_dir=tmp_path / "set")

    assert (made.pages, made.held_out) == (1, [])
    images = tmp_path / "set" / "images"
    assert [p.name for split in ("train", "val") for p in (images / split).glob("*.jpg")] == [f"{first.id}.jpg"]


def test_the_reasons_job_asks_about_no_line_of_a_drawn_page(client, db, project, models, monkeypatch):  # noqa: F811
    folder, kept, test, lines = project
    _draw_held_out(db, monkeypatch, test)
    r = client.post("/api/training/reasons", json={"scope_ids": [folder.id], "checked": CHECKED, "provider": "omlx",
                                                   "model": REASONER, "held_out_ids": [], "prompt_file": None})
    assert r.status_code == 200, r.text
    _run(db, "gather-reasons", r.json()["job_id"])
    result = client.get(f"/api/training/reasons/{r.json()['job_id']}").json()["result"]
    assert result["lines"] == sum(1 for line in lines if line.document_id == kept.id) > 0


def test_every_function_in_training_that_walks_a_scopes_pages_asks_is_held_out():
    """The guard: `pages_in_scope` is the walk every set builder under `training/` starts from. A function that calls
    it and never calls `is_held_out` fails here by name."""
    silent, asking = [], []
    for path in sorted(Path(fichero_server.training.__file__).parent.glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            called = {getattr(c.func, "attr", getattr(c.func, "id", None)) for c in ast.walk(node) if isinstance(c, ast.Call)}
            if "pages_in_scope" in called:
                (asking if "is_held_out" in called else silent).append(f"{path.name}:{node.name}")
    assert silent == []
    assert asking == ["kraken_set.py:build_training_set", "reasons.py:checked_lines", "yolo_set.py:export_region_set"]
