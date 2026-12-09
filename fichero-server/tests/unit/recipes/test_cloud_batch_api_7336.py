"""A step set to "cheaper, later" goes to the provider's batch API at any size, Normalise and Translate included (#7336).

Spec: docs/contributor_manual/specs/source/recipes-run.md `recipes-run.speed.cloud-batch-api`.
"""
from __future__ import annotations

from fichero_server.recipes import start
from fichero_server.recipes.start import goes_as_provider_batch, plan_start
from tests.unit.recipes.test_installed_model_first_to_spec import mac  # noqa: F401  (fixture)
from tests.unit.recipes.test_recipe_execution_to_spec import pages  # noqa: F401  (fixture)
from tests.unit.recipes.test_set_up_steps_5660 import _level_runs, _normalise

CLOUD = {"provider_override": "anthropic", "model_override": "m"}


def test_the_cheaper_later_setting_sends_a_few_pages_as_a_batch_and_without_it_they_go_plain():
    for job in ("read-a-page", "translate-transliterate-normalise"):
        assert goes_as_provider_batch({"job": job, **CLOUD, "cheaper_later": True}, 3), job
    assert not goes_as_provider_batch({"job": "read-a-page", **CLOUD}, 3)
    assert not goes_as_provider_batch({"job": "translate-transliterate-normalise", **CLOUD}, 3)


def test_normalise_alone_is_not_a_batch_at_the_page_threshold_without_the_setting():
    assert not goes_as_provider_batch({"job": "translate-transliterate-normalise", **CLOUD}, 5000)


def test_cheaper_later_needs_a_provider_with_a_batch_api_and_one_reader():
    assert not goes_as_provider_batch({"job": "read-a-page", "provider_override": "mistral", "cheaper_later": True}, 3)
    assert not goes_as_provider_batch({"job": "read-a-page", **CLOUD, "cheaper_later": True, "readers": {"a": 1}}, 3)


def test_the_step_setting_reaches_every_level_run_of_the_plan(mac):  # noqa: F811
    recipe = _normalise(["expanded", "regularised"])
    recipe["steps"][-1]["settings"]["cheaper_later"] = True
    plan = plan_start(recipe, stays_local=True)
    runs = _level_runs(plan)
    assert len(runs) == 2 and all(r["cheaper_later"] for r in runs)
    assert not any(r.get("cheaper_later") for r in _level_runs(plan_start(_normalise(["expanded"]), stays_local=True)))
