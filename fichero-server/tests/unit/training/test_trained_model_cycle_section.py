"""`compute.tune.loop-is-one-visible-cycle` and `compute.tune.start-sheet` through the routes the app's sections call
(#5941, #5440): a recipe step, a fake teacher, a training set, a training job and a landed card read back as one cycle
section, in order; the offer is taken by the caller's own context; the start sheet is served and refuses a place.
Hugging Face is replaced by `FakeHub`. Nothing is trained, downloaded or sent."""
# ruff: noqa: F811  (the fixtures imported from test_training_job are pytest fixtures, used by name)
from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from fichero_server.recipes.project import read_project_setup, write_project_setup
from tests.unit.training.test_kraken_training_set import TEACHER
from tests.unit.training.test_models_live_in_the_project import _train_reader
from tests.unit.training.test_training_job import (  # noqa: F401  (fixtures)
    FakeHub,
    full_size_notebook,
    isolated,
    notebook,
)

class _LateModule:
    """A module the step builds, read on first use, so a base without it fails by assertion."""

    def __init__(self, name: str) -> None:
        self._name = name

    def __getattr__(self, attr: str):
        try:
            module = importlib.import_module(self._name)
        except ImportError as exc:
            raise AssertionError(f"{self._name} does not exist yet: {exc}") from exc
        return getattr(module, attr)


cycle = _LateModule("fichero_server.training.cycle")

pytestmark = pytest.mark.usefixtures("project_says_yes")


def test_a_trained_step_reads_back_one_cycle_in_order_and_the_offer_is_taken(db, notebook, client):
    reader = _train_reader(db, notebook)  # fake teacher, the notebook's set, a training job, the landed card
    library = Path(db.path).parent
    recipe = {"version": 1, "steps": [{"id": "read", "job": "read-a-line", "model": {"zenodo": "10.5281/zenodo.13788177"}}]}
    write_project_setup(library, {"purposes": ["transcribe"]}, recipe)

    before = client.get("/api/training/cycle", params={"model": reader}).json()
    assert list(before["facts"]) == ["teacher", "set", "place", "cost", "score", "switch"]
    assert before["facts"]["teacher"] == TEACHER and before["facts"]["set"]["lines"] > 0
    assert before["facts"]["place"] == "huggingface-jobs"
    assert before["facts"]["cost"] is None and before["facts"]["score"] is None  # nothing measured, nothing invented
    assert before["facts"]["switch"] == "not offered" and before["offer"] is None

    offer = cycle.write_offer(library, step_id="read", trained={"model": reader, "cer": 0.05},
                              current={"model": "kraken-mccatmus", "cer": 0.08}, pages=20, band=0.01,
                              policy="diplomatic", words="better by 3.0 points")
    after = client.get("/api/training/cycle", params={"model": reader}).json()
    assert after["facts"]["switch"] == "offered" and after["offer"] == offer
    assert read_project_setup(library)["recipe"]["version"] == 1  # offered is not taken

    taken = client.post("/api/training/offers/take", json={"step_id": "read", "model": reader})
    assert taken.status_code == 200, taken.text
    assert read_project_setup(library)["recipe"]["steps"][0]["model"] == {"trained": reader}
    assert read_project_setup(library)["recipe"]["version"] == 2
    again = client.post("/api/training/offers/take", json={"step_id": "read", "model": reader})
    assert again.status_code == 404


def test_a_model_the_project_did_not_train_has_no_cycle(client):
    assert client.get("/api/training/cycle", params={"model": "kraken-trained-nope"}).status_code == 404


def test_a_step_gone_from_the_recipe_is_no_offer_not_a_crash(db, notebook, client):
    library = Path(db.path).parent
    write_project_setup(library, {"purposes": ["transcribe"]}, {"version": 1, "steps": [{"id": "read", "job": "read-a-line"}]})
    cycle.write_offer(library, step_id="gone", trained={"model": "m", "cer": 0.05}, current={"model": "b", "cer": 0.08},
                      pages=20, band=0.01, policy="diplomatic", words="better by 3.0 points")
    r = client.post("/api/training/offers/take", json={"step_id": "gone", "model": "m"})
    assert r.status_code == 404


def test_the_start_sheet_is_served_with_measured_figures_and_says_a_refused_place(client, monkeypatch):
    import json

    from fichero_server.execution import jobs
    from fichero_server.recipes import places

    done = json.dumps({"yes": {"to": "huggingface-jobs"}, "price_per_hour_usd": 1.2, "history": [
        {"phase": "preparing", "at": "2026-11-01T10:00:00+00:00"}, {"phase": "running", "at": "2026-11-01T10:05:00+00:00"},
        {"phase": "fetching", "at": "2026-11-01T10:35:00+00:00"}, {"phase": "done", "at": "2026-11-01T10:40:00+00:00"}]})
    monkeypatch.setattr(jobs, "finished_details", lambda db, kind, limit: [("training:x", done)])
    monkeypatch.setattr(places, "get_places", lambda: ["this-mac", "huggingface"])
    query = {"recipe": "r", "base_model": "b", "pages": 3, "lines": 40}
    sheet = client.get("/api/training/start-sheet", params=query).json()
    assert [p["place"] for p in sheet["places"]] == ["this-mac", "huggingface", "acenet"]
    assert sheet["set"] == {"pages": 3, "lines": 40} and sheet["recipe"] == "r" and sheet["base_model"] == "b"
    mac, hf, cluster = sheet["places"]
    assert (hf["minutes"], hf["cost_usd"], hf["allowed"], hf["refusal"]) == (40.0, 0.6, True, None)
    assert mac["minutes"] is None and mac["cost_usd"] is None  # never trained there: no figure, not a guess
    assert cluster["allowed"] is False and "so no pages are sent there" in cluster["refusal"]


def test_the_three_routes_answer_in_named_shapes_and_refuse_input_out_of_bounds(client):
    """An untyped answer reaches the app's generated client as a blob; an unbounded id is an unbounded request."""
    from fichero_server.api.main import app

    paths = app.openapi()["paths"]
    for path, method in (("/api/training/start-sheet", "get"), ("/api/training/cycle", "get"), ("/api/training/offers/take", "post")):
        schema = paths[path][method]["responses"]["200"]["content"]["application/json"]["schema"]
        assert "$ref" in schema, f"{path} answers an untyped object: {schema}"
    assert client.post("/api/training/offers/take", json={"step_id": "", "model": "m"}).status_code == 422
    assert client.post("/api/training/offers/take", json={"step_id": "read", "model": "m" * 300}).status_code == 422
