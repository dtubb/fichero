"""`agent-setup.recipe.reasoning-per-pass` (#9639): a pass of a recipe states its reasoning level (none, low, medium or
high), the plan carries it to the reading call, the call sends it, and the run records what was sent. A model that takes no
reasoning setting says so. Every provider here is a fake."""
from __future__ import annotations

import asyncio

import pytest

from fichero_server import llm
from fichero_server.llm import reasoning_policy as policy
from fichero_server.recipes.recipe import check_recipe
from fichero_server.recipes.start import plan_start
from tests.unit.recipes.test_start_plan import LINES, _recipe
from tests.unit.llm.test_reading_reasoning_8297 import CATALOGUE, _Provider, _answer, _config

CLOUD_READ = {"id": "read", "job": "read-a-line", "model": {"cloud": "openrouter", "model": "maker/may-reason"},
              "runs_on": "cloud:openrouter"}


@pytest.fixture(autouse=True)
def _catalogue():
    policy.set_catalogue(CATALOGUE)
    yield
    policy.set_catalogue(None)


def _read_run(level):
    step = {**CLOUD_READ, **({"reasoning": level} if level else {})}
    plan = plan_start(_recipe(LINES, step), stays_local=False)
    return next(r for r in plan["workflows"] if "read" in r["steps"])


def test_a_step_that_names_a_level_outside_the_four_is_refused_in_words():
    problems = check_recipe(_recipe(LINES, {**CLOUD_READ, "reasoning": "extreme"}))
    assert any("reasoning" in p and "none, low, medium or high" in p for p in problems), problems
    for level in ("none", "low", "medium", "high"):
        assert not any("reasoning" in p for p in check_recipe(_recipe(LINES, {**CLOUD_READ, "reasoning": level})))


def test_each_pass_sends_and_records_its_reasoning_level(monkeypatch):
    # the plan carries the step's level to the read node, and a step that states none carries none
    assert _read_run("medium")["tool_config"]["transcribe"]["reasoning"] == "medium"
    assert "reasoning" not in (_read_run(None).get("tool_config") or {}).get("transcribe", {})

    # the read node turns a level into the call's effort, and the call sends it
    for level, effort in (("none", "disabled"), ("low", "low"), ("medium", "medium"), ("high", "high")):
        assert policy.effort_for_level(level) == effort
    sent = {}
    for level in ("low", "high"):
        provider = _Provider(_answer("uno"))

        async def ready(*a, **k):
            return None

        async def once(make, config):
            return await make()

        monkeypatch.setattr(llm, "get_langchain_model", provider.model_for)
        monkeypatch.setattr(llm, "_ensure_managed_local_provider_ready", ready)
        monkeypatch.setattr(llm, "_enforce_local_only_provider", lambda *a, **k: None)
        monkeypatch.setattr(llm, "_resilient", once)
        config = _config("maker/may-reason", reasoning_effort=policy.effort_for_level(level))
        asyncio.run(llm.vision(["data:image/png;base64,AAAA"], f"Read the page. ({level})", config))
        (sent[level],) = provider.configs
        assert policy.request_body(sent[level]) == {"effort": level}

    # the record says what was asked and what was sent
    assert policy.sent_record(sent["high"]) == {"asked": "high", "sent": {"effort": "high"}, "note": None}
    assert policy.sent_record(_config("maker/may-reason", reasoning_effort="disabled")) == {
        "asked": "none", "sent": {"enabled": False}, "note": None}


def test_a_model_that_cannot_do_as_asked_says_so_in_the_record():
    plain = policy.sent_record(_config("maker/plain", reasoning_effort="high"))
    assert plain["sent"] is None and "takes no reasoning setting" in plain["note"]
    must = policy.sent_record(_config("maker/must-reason", reasoning_effort="disabled"))
    assert must["asked"] == "none" and must["sent"]["effort"] == "low" and "cannot answer without reasoning" in must["note"]
