"""A recipe parked on a step whose run PAUSED for a cause says the cause (`activity.failure.credit-exhausted-pauses`,
`runner.cli-mcp.same-words`; #6354).

WHY: the step's run paused for no credit carried its `failure` and "Paused: Out of credit at OpenRouter"; the recipe's own row,
the one a person and an agent see, said only "Paused with its run"."""
# ruff: noqa: F811 -- fixtures
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

import pytest

from fichero_server.api.routes.system import activity
from fichero_server.execution import jobs
from fichero_server.llm import failure as failure_table
from fichero_server.recipes import runner
from fichero_server.workflows.activity import get_activity_tracker


@pytest.fixture(autouse=True)
def _lane_stays_asleep(monkeypatch):
    monkeypatch.setattr(jobs, "wake_lane", lambda db: None)
    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)


def _parked(db, thread: str, *, failure: dict | None) -> str:
    """A recipe parked on the step run `thread`, which is paused, with `failure` when it paused for a cause."""
    runner.register_job_kinds()
    recipe = jobs.enqueue(db, runner.KIND, f"parked-{thread}")
    with pytest.raises(jobs.JobDeferred):
        runner._park(db, recipe, {"runs": []}, {"id": "read"}, thread)
    store = get_activity_tracker(str(db.path)).store

    async def seed():
        await store.save_workflow_run(thread_id=thread, workflow_id="wf", workflow_name="Read each line",
                                      started_at=datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc))
        await store.update_workflow_run(thread, status="paused", failure=failure,
                                        error=failure_table.paused_reason(failure["kind"], "openrouter") if failure else None)

    asyncio.run(seed())
    return recipe


def _no_credit() -> dict:
    paused = {"provider": "openrouter", "cause": "out-of-credit", "detail": "402 Payment Required"}
    return failure_table.credit_pause_failure(paused, step="Read each line", done=3, total=10).model_dump(mode="json")


def test_a_recipe_parked_on_a_step_paused_for_no_credit_says_so_with_the_steps_failure(db):
    recipe = _parked(db, "thread-credit-1", failure=_no_credit())
    state, reason, status = asyncio.run(activity._recipe_state(db, recipe))
    assert reason == "Paused: Out of credit at OpenRouter"
    assert status["paused_failure"]["kind"] == "no-credit" and status["paused_failure"]["pages_done"] == 3
    assert [a["kind"] for a in status["paused_failure"]["actions"]][0] == "resume"


def test_a_recipe_parked_on_a_step_a_person_paused_keeps_its_words_and_carries_no_failure(db):
    recipe = _parked(db, "thread-person-1", failure=None)
    state, reason, status = asyncio.run(activity._recipe_state(db, recipe))
    assert reason == jobs.PAUSED_WITH_RUN and status.get("paused_failure") is None


def test_the_activity_summary_serves_the_parked_recipes_block_with_the_cause_and_its_failure(client, db):
    """A live recipe run is a block of the summary, not a row of the list (`activity.summary.one-row-per-run-in-list`)."""
    recipe = _parked(db, "thread-credit-2", failure=_no_credit())
    answer = client.get("/api/activity/jobs").json()
    block = next(b for b in answer["activity"]["live"] if b["id"] == recipe)
    assert block["reason"] == "Paused: Out of credit at OpenRouter"
    assert block["failure"]["kind"] == "no-credit" and block["failure"]["pauses"] is True
    assert "OpenRouter is out of credit" in block["failure"]["words"]


def test_a_block_parked_on_a_step_a_person_paused_carries_no_failure(client, db):
    recipe = _parked(db, "thread-person-2", failure=None)
    block = next(b for b in client.get("/api/activity/jobs").json()["activity"]["live"] if b["id"] == recipe)
    assert block["failure"] is None and block["reason"] == jobs.PAUSED_WITH_RUN
