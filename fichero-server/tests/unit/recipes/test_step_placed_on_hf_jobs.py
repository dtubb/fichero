"""`designer.model.where-it-runs-is-part-of-the-choice` (#6173): the chooser lists where a step runs, beside the model.
Every choosable step lists this Mac and Hugging Face Jobs; a place it cannot use is listed with the reason, never hidden
(#6406), and Hugging Face Jobs has one id, `huggingface-jobs`, on every route (#6816)."""
from __future__ import annotations

from fichero_server.recipes.cards import seed_cards
from fichero_server.recipes.step_choices import step_choices

KRAKEN_READ = {"id": "read", "job": "read-a-line", "model": {"kraken": "catmus-medieval"}}
RECIPE = {"steps": [{"id": "lines", "job": "find-lines"}, KRAKEN_READ, {"id": "names", "job": "find-names-tag-words"}]}
READY = {"why": "", "fix": ""}
NO_TOKEN = {"why": "add a Hugging Face token in Settings › AI to run it there", "fix": "settings:ai"}


def _menus(hf, recipe=RECIPE):
    return {m["step"]: m for m in step_choices(recipe, {}, list(seed_cards()), may_leave=True, hf=hf)}


def _where(menu):
    return {p["place"]: p for p in menu["places"]}


def test_a_kraken_reading_step_lists_hugging_face_jobs_as_a_place_it_can_use():
    where = _where(_menus(READY)["read"])
    assert list(where) == ["this-mac", "huggingface-jobs"]
    assert where["huggingface-jobs"]["can"] and where["huggingface-jobs"]["why"] == ""
    assert _menus(READY)["read"]["place"] == "this-mac"


def test_the_step_the_person_put_on_hugging_face_says_so():
    recipe = {"steps": [{**KRAKEN_READ, "place": "huggingface-jobs"}]}
    assert _menus(READY, recipe)["read"]["place"] == "huggingface-jobs"


def test_with_no_token_the_place_is_listed_with_the_reason_and_the_set_up_link():
    hf = _where(_menus(NO_TOKEN)["read"])["huggingface-jobs"]
    assert not hf["can"] and "token" in hf["why"] and hf["fix"] == "settings:ai"


def test_a_step_that_cannot_run_there_yet_still_lists_the_place_and_says_why():
    menus = _menus(READY)
    for step in ("lines", "names"):
        hf = _where(menus[step])["huggingface-jobs"]
        assert not hf["can"] and hf["why"], step
