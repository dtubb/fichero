"""`recipes.override-is-in-the-plan` (#8464, owner 2026-12-22): a `--model provider/model` Start is given is part of the plan's
cloud cap line. So a cloud model it names with no listed price is in `cloud_cap.unpriced_models`, `--accept-unpriced` for that
model is accepted, and Start goes on. Before the fix the accept was refused: 'Start did not ask about huggingface/...'."""
from __future__ import annotations

import pytest

from fichero_server.llm import hf_listing_prices, usage

from tests.unit.recipes.test_installed_model_first_to_spec import mac  # noqa: F401  (fixture)
from tests.unit.recipes.test_recipe_execution_to_spec import pages  # noqa: F401  (fixture)

MODEL = "huggingface/Qwen/Qwen3-VL-8B-Instruct"
ANSWERS = {"purposes": ["transcribe"], "languages": ["es"], "scripts": ["Latn"], "materials": ["handwriting"],
           "cloud_allowed": True}


@pytest.fixture(autouse=True)
def _no_price_and_no_listing(monkeypatch):
    monkeypatch.setattr(usage, "_registry_entry", lambda model, provider="": None)
    monkeypatch.setattr(hf_listing_prices, "refresh", lambda: None)


def _save_recipe(client):
    recipe = client.post("/api/recipes/assemble", json=ANSWERS)
    assert recipe.status_code == 200, recipe.text
    saved = client.put("/api/recipes/project", json={"answers": ANSWERS, "recipe": recipe.json()})
    assert saved.status_code == 200, saved.text


def _library(db):
    from fichero_server.api.routes.system import recipes as routes

    return str(routes._library(db))


def test_the_plan_asks_about_the_model_named_on_the_command_line(client, db, pages, mac):  # noqa: F811
    from fichero_server.api.routes.system import recipes as routes

    _save_recipe(client)
    plan = routes._start_plan(db, model=MODEL)
    assert "huggingface/Qwen/Qwen3-VL-8B-Instruct" in plan["cloud_cap"]["unpriced_models"]


def test_start_with_the_model_accepts_it_and_goes_on(client, db, pages, mac, monkeypatch):  # noqa: F811
    from fichero_server.api.routes.system import recipes as routes
    from fichero_server.llm import spend

    _save_recipe(client)
    invoke = routes.registry.invoke
    monkeypatch.setattr(routes.registry, "invoke",
                        lambda db, name, *a, **k: None if name == "project.start" else invoke(db, name, *a, **k))
    monkeypatch.setattr(routes, "_as_started", lambda db, plan, *_: (_ for _ in ()).throw(LookupError("started")))
    with pytest.raises(LookupError, match="started"):  # the run itself is stubbed: only the accept and the Start are asked of it
        client.post("/api/recipes/project/start", json={"model": MODEL, "accept_unpriced": [MODEL]})
    assert spend.accepted_models(_library(db)) == ["huggingface/Qwen/Qwen3-VL-8B-Instruct"]


def test_an_accept_for_a_model_the_plan_does_not_name_is_still_refused(client, db, pages, mac):  # noqa: F811
    _save_recipe(client)
    said = client.post("/api/recipes/project/start", json={"model": MODEL, "accept_unpriced": ["huggingface/other/Model"]})
    assert said.status_code == 422, said.text
    assert "did not ask about huggingface/other/Model" in said.text
