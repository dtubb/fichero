"""`training-window.switch.never-silent-always-undoable` (#7713): a step's model changes only through the one writer, every
switch is listed with who or what made it, when, why and both scores, and Switch Back restores the model it replaced.
Through the routes, the way the Recipes window reads and acts."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_server.recipes.project import read_project_setup, write_project_setup
from tests.unit.training.test_trained_model_cycle import BASE, CHOSEN, NEW, RECIPE, _ctx, _evaluated, _project, cycle


@pytest.fixture(autouse=True)
def homes(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_KRAKEN_DATA_DIR", str(tmp_path / "kraken-data"))


def _switches(client, step: str = "read") -> dict:
    r = client.get(f"/api/training/steps/{step}/switches")
    assert r.status_code == 200, r.text
    return r.json()


def test_every_switch_is_listed_and_switch_back_restores_the_earlier_model(client, db):
    library = _project(db)
    assert _switches(client) == {"step": "read", "switches": [], "can_switch_back": False}
    _evaluated(db, 0.05, 0.08)
    cycle.take_offer(db, step_id="read", model=NEW, ctx=_ctx(library))

    listed = _switches(client)
    [made] = listed["switches"]
    assert listed["can_switch_back"] and made["kind"] == "switch" and made["by"] == "person"
    assert made["from"] == RECIPE["steps"][0]["model"] and made["to"] == {"trained": NEW}
    assert (made["from_cer"], made["to_cer"]) == (0.08, 0.05) and made["at"] and made["because"]
    assert read_project_setup(library)["recipe"]["steps"][0]["model"] == {"trained": NEW}

    r = client.post("/api/training/steps/read/switch-back")
    assert r.status_code == 200, r.text
    back = r.json()
    assert [e["kind"] for e in back["switches"]] == ["back", "switch"] and not back["can_switch_back"]  # newest first
    assert back["switches"][0]["to"] == RECIPE["steps"][0]["model"]
    recipe = read_project_setup(library)["recipe"]
    assert recipe["steps"][0]["model"] == RECIPE["steps"][0]["model"] and recipe["overrides"] == [CHOSEN]  # the choice is back


def test_a_switch_back_cannot_be_repeated_and_a_step_never_switched_has_none(client, db):
    library = _project(db)
    assert client.post("/api/training/steps/read/switch-back").status_code == 409  # never switched
    _evaluated(db, 0.05, 0.08)
    cycle.take_offer(db, step_id="read", model=NEW, ctx=_ctx(library))
    assert client.post("/api/training/steps/read/switch-back").status_code == 200
    assert client.post("/api/training/steps/read/switch-back").status_code == 409  # already undone


def test_a_recipe_that_moved_on_refuses_the_switch_back(client, db):
    library = _project(db)
    _evaluated(db, 0.05, 0.08)
    cycle.take_offer(db, step_id="read", model=NEW, ctx=_ctx(library))
    recipe = read_project_setup(library)["recipe"]
    recipe["steps"][0]["model"] = {"zenodo": "10.5281/zenodo.1"}  # the person chose another reader since
    write_project_setup(library, {"purposes": ["transcribe"]}, recipe)
    r = client.post("/api/training/steps/read/switch-back")
    assert r.status_code == 409 and "no longer reads" in r.json()["detail"]


def test_an_automatic_switch_is_listed_with_what_made_it(client, db):
    library = Path(db.path).parent
    write_project_setup(library, {"purposes": ["transcribe"]}, dict(RECIPE))
    from fichero_server.recipes.project import write_noise_band

    write_noise_band(library, 0.01, pages=20, model=BASE)
    assert _evaluated(db, 0.05, 0.08)["adopted"] == NEW
    [made] = _switches(client)["switches"]
    assert made["by"] != "person" and made["kind"] == "switch" and made["to"] == {"trained": NEW}
    assert made["from_cer"] == 0.08 and made["to_cer"] == 0.05
    assert client.post("/api/training/steps/read/switch-back").status_code == 200
    assert read_project_setup(library)["recipe"]["steps"][0]["model"] == RECIPE["steps"][0]["model"]
