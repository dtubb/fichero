"""#6452 Translate does not work: the language chosen under Translate is the Translate step's, not a Normalise level."""
from __future__ import annotations

from fichero_server.recipes import live_stages
from fichero_server.recipes.answers import normalise, split_saved_translations, translate_languages
from fichero_server.recipes.stages import stage_of
from fichero_server.recipes.start import plan_start
from tests.unit.recipes.test_installed_model_first_to_spec import mac  # noqa: F401  (fixture)
from tests.unit.recipes.test_recipe_execution_to_spec import pages  # noqa: F401  (fixture)
from tests.unit.recipes.test_set_up_steps_5660 import _normalise


def test_the_language_answers_read_as_a_list_of_tags():
    assert translate_languages("english") == (["en"], [])
    assert translate_languages("en, fr") == (["en", "fr"], [])
    assert translate_languages(["en"]) == (["en"], [])


def test_a_saved_translation_level_moves_out_of_normalises_levels():
    assert split_saved_translations(["expanded", "translation:en"]) == (["expanded"], ["en"])
    out = normalise({"job_answers": {"normalise_how_far": ["expanded", "translation:en"]}}, strict=True)
    assert out["job_answers"]["normalise_how_far"] == ["expanded"]
    assert out["job_answers"]["translate_into"] == ["en"]


def test_the_stored_answer_names_the_language_for_the_plan(mac):  # noqa: F811
    recipe = _normalise(["expanded"])
    plan = plan_start(recipe, stays_local=True, job_answers={"translate_into": ["en"]})
    assert not [r for r in plan["runs"] if r.get("tool_config", {}).get("analyze", {}).get("reading_kind") == "translation"]


def test_translate_is_its_own_stage_and_normalise_is_not():
    assert stage_of("translate-transliterate-normalise").id == "normalise"
    assert stage_of("translate").id == "translate"
    status = {"steps": [{"steps": ["translate"], "job": "translate", "state": "done"}], "skipped": []}
    assert [row["stage"] for row in live_stages.stage_counts(status)] == ["translate"]


def test_run_this_step_plans_that_steps_job_only_6456(mac):  # noqa: F811
    recipe = _normalise(["expanded"])
    whole = plan_start(recipe, stays_local=True)
    alone = plan_start(recipe, stays_local=True, only={"normalise"})
    assert {j for r in whole["runs"] for j in r["steps"]} > {"normalise"} and len(whole["runs"]) > len(alone["runs"])
    assert [s for r in alone["runs"] for s in r["steps"]] == ["normalise"]


def test_run_this_step_on_each_step_of_a_recipe_plans_that_step_alone_6456(mac):  # noqa: F811
    recipe = _normalise(["expanded"])
    for step in recipe["steps"]:
        alone = plan_start(recipe, stays_local=True, only={step["id"]})
        ran = [s for r in alone["runs"] for s in r["steps"]]
        assert ran and set(ran) == {step["id"]}, (step["id"], ran)
        assert len(alone["runs"]) <= 1, (step["id"], alone["runs"])
