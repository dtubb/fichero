"""#6452 Translate does not work: the language chosen under Translate is the Translate step's, not a Normalise level."""
from __future__ import annotations

from fichero_server.recipes import live_stages
from fichero_server.recipes.answers import normalise, split_saved_translations, translate_languages
from fichero_server.recipes.stages import stage_of
from fichero_server.recipes.start import plan_start
from tests.unit.recipes.test_installed_model_first_to_spec import mac  # noqa: F401  (fixture)
from tests.unit.recipes.test_recipe_execution_to_spec import pages  # noqa: F401  (fixture)
from tests.unit.recipes.test_set_up_steps_5660 import _normalise


TRANSLATE = {"id": "t", "job": "translate", "settings": {}}
NORMALISE = {"id": "n", "job": "translate-transliterate-normalise", "settings": {}}


def _translate_recipe():
    step = {"id": "translate", "job": "translate", "settings": {}, "model": {"cloud": "anthropic", "model": "claude-haiku-5-5"}}
    return {"fichero_recipe": 1, "id": "t/translate", "version": "0.1.0", "title": "t", "steps": [step]}


def test_the_language_answer_is_a_level_asked_once():
    """The language answer is read once, as a list of tags, and is no Normalise level."""
    assert translate_languages("english") == (["en"], [])
    assert translate_languages("en, fr") == (["en", "fr"], [])
    assert translate_languages(["en"]) == (["en"], [])
    assert split_saved_translations(["expanded", "translation:en"]) == (["expanded"], ["en"])
    assert split_saved_translations(["translation:en", "translation:fr"]) == ([], ["en", "fr"])


def test_the_stored_answers_carry_it():
    out = normalise({"job_answers": {"translate_into": "english"}}, strict=True)
    assert out["job_answers"]["translate_into"] == ["en"]
    assert not out["job_answers"].get("normalise_how_far")
    out = normalise({"job_answers": {"normalise_how_far": ["expanded", "translation:en"]}}, strict=True)
    assert out["job_answers"]["normalise_how_far"] == ["expanded"]
    assert out["job_answers"]["translate_into"] == ["en"]


def test_the_plan_translates_into_the_language_answered(mac):  # noqa: F811
    recipe = _translate_recipe()
    plan = plan_start(recipe, stays_local=False, job_answers={"translate_into": ["en"]})
    [run] = plan["runs"]
    assert run["job"] == "translate" and run["languages"] == ["en"] and run["workflow"] == "Translation into English"
    only_levels = plan_start(_normalise(["expanded"]), stays_local=True, job_answers={"translate_into": ["en"]})
    assert not [r for r in only_levels["runs"] if r.get("tool_config", {}).get("analyze", {}).get("reading_kind") == "translation"]


def test_a_translating_run_is_translates_stage_and_a_level_run_is_normalises():
    assert stage_of("translate-transliterate-normalise").id == "normalise"
    assert stage_of("translate").id == "translate"
    status = {"steps": [{"steps": ["translate"], "job": "translate", "state": "done"}], "skipped": []}
    assert [row["stage"] for row in live_stages.stage_counts(status)] == ["translate"]
    status = {"steps": [{"steps": ["normalise"], "job": "translate-transliterate-normalise", "state": "done"}], "skipped": []}
    assert [row["stage"] for row in live_stages.stage_counts(status)] == ["normalise"]


def _on(recipe):
    from fichero_server.recipes.stages import listing

    return {s["id"]: s["on"] for s in listing(recipe, None)}


def test_translate_is_on_in_the_recipe_when_the_step_translates_and_normalise_when_it_writes_a_level():
    both = _on({"steps": [TRANSLATE, NORMALISE]})
    assert both["translate"] and both["normalise"]
    only_levels = _on({"steps": [NORMALISE]})
    assert only_levels["normalise"] and not only_levels["translate"]
    only_translation = _on({"steps": [TRANSLATE]})
    assert only_translation["translate"] and not only_translation["normalise"]
    assert not _on({"steps": []})["translate"]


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
