"""`designer.model.where-it-runs-is-part-of-the-choice` (#6173): the chooser lists where a step runs, beside the model.
Every choosable step lists this Mac and Hugging Face Jobs; a place it cannot use is listed with the reason, never hidden
(#6406), and Hugging Face Jobs has one id, `huggingface-jobs`, on every route (#6816)."""
from __future__ import annotations

from fichero_server.recipes.cards import seed_cards
from fichero_server.recipes.start import place_on_huggingface, place_runs
from fichero_server.recipes.step_choices import step_choices

KRAKEN_READ = {"id": "read", "job": "read-a-line", "model": {"kraken": "catmus-medieval"}}
RECIPE = {"steps": [{"id": "lines", "job": "find-lines"}, KRAKEN_READ, {"id": "names", "job": "find-names-tag-words"}]}

NO_TOKEN_WORDS = "add a Hugging Face token in Settings › AI to run it there"


def _rule(*, may_leave=True, cap=10.0, spent=0.0):
    """The plan's own rule, as the chooser is given it."""
    return lambda sendable: place_on_huggingface(sendable, pages_may_leave=may_leave, cap_usd=cap, spent_usd=spent)


def _no_token(sendable):
    return {"place": "this-mac", "target": None, "why": NO_TOKEN_WORDS, "fix": "settings:ai"}


READY = _rule()
NO_TOKEN = _no_token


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


def test_at_the_spending_cap_the_chooser_and_the_plan_both_say_no_in_the_same_words():
    """One rule: the chooser reads `place_on_huggingface`, the plan's own check, including this month's spend."""
    rule = _rule(cap=10.0, spent=10.0)
    hf = _where(_menus(rule)["read"])["huggingface-jobs"]
    run = {"steps": ["read"], "job": "read-a-line", "card": "workflow", "provider_override": "kraken",
           "model_override": "catmus-medieval", "runs_on": "this-mac", "chosen_place": "huggingface-jobs"}
    [planned] = place_runs([run], 100, cloud_allowed=True, hf_allowed=True, hf_cap_usd=10.0, hf_spent_usd=10.0)
    assert not hf["can"] and planned["place"] == "this-mac"
    assert hf["why"] == planned["why"] and "reached" in hf["why"]


def test_a_step_that_cannot_run_there_yet_still_lists_the_place_and_says_why():
    menus = _menus(READY)
    for step in ("lines", "names"):
        hf = _where(menus[step])["huggingface-jobs"]
        assert not hf["can"] and hf["why"], step


def test_the_route_builds_the_chooser_rule_from_the_projects_cap_and_this_months_spend(monkeypatch):
    from fichero_server.api.routes.system import recipes as route
    from fichero_server.recipes import places

    monkeypatch.setattr(route, "_hf_spent", lambda _db, _answers: 10.0)
    monkeypatch.setattr(places, "may_leave_to", lambda _answers, _place: True)
    answers = {"hf_spend_cap_usd": 10}
    assert "reached" in route._hf_placer(None, answers, True)(True)["why"]
    no_token = route._hf_placer(None, answers, False)(True)
    assert no_token["fix"] == "settings:ai" and no_token["place"] == "this-mac"
