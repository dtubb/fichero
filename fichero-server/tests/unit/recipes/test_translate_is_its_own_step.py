"""`designer.translate.is-its-own-step` (#6052, #6452): Translate has its own job; Normalise keeps its levels only."""
from __future__ import annotations

from fichero_server.recipes.start import plan_start
from tests.unit.recipes.test_installed_model_first_to_spec import mac  # noqa: F401  (fixture)
from tests.unit.recipes.test_recipe_execution_to_spec import pages  # noqa: F401  (fixture)
from tests.unit.recipes.test_set_up_steps_5660 import QWEN, _normalise

CLOUD = {"cloud": "anthropic", "model": "claude-haiku-5-5"}


def _translate(languages, model=None):
    step = {"id": "translate", "job": "translate", "settings": {"languages": languages}}
    if model:
        step["model"] = model
    return {"fichero_recipe": 1, "id": "t/translate", "version": "0.1.0", "title": "t", "steps": [step]}


def test_translate_is_its_own_step(mac):  # noqa: F811
    plan = plan_start(_translate(["en"], CLOUD), stays_local=False)
    [run] = plan["runs"]
    assert run["steps"] == ["translate"] and run["job"] == "translate" and run["card"] == "translate"
    assert run["workflow"] == "Translation into English" and run["languages"] == ["en"]
    assert (run["provider"], run["model"]) == ("anthropic", "claude-haiku-5-5")
    assert not [r for r in plan["runs"] if r.get("card") == "workflow"]  # no run of the Modernización workflow


def test_several_languages_are_one_run_named_for_all(mac):  # noqa: F811
    [run] = plan_start(_translate(["en", "fr"], CLOUD), stays_local=False)["runs"]
    assert run["languages"] == ["en", "fr"] and run["workflow"] == "Translation into English and French"


def test_a_translate_step_with_no_model_says_so_in_set_up(mac):  # noqa: F811
    plan = plan_start(_translate(["en"]), stays_local=False)
    assert not plan["runs"]
    [skipped] = plan["skipped"]
    assert skipped["step"] == "translate" and skipped["fix"] == "choose-model"


def test_a_saved_translation_among_normalises_levels_is_read_as_the_translate_step(mac):  # noqa: F811
    recipe = _normalise(["regularised", "translation:en"])
    recipe["steps"][-1]["model"] = CLOUD
    plan = plan_start(recipe, stays_local=False)
    cards = {r["job"]: r for r in plan["runs"] if r["job"] in ("translate", "translate-transliterate-normalise")}
    assert cards["translate"]["languages"] == ["en"] and cards["translate"]["card"] == "translate"
    assert cards["translate-transliterate-normalise"]["tool_config"]["analyze"]["reading_level"] == "regularised"
    assert not [r for r in plan["runs"] if r.get("tool_config", {}).get("analyze", {}).get("reading_kind") == "translation"]
