"""A row that ended failed or stopped is run again only by a person (#6584, `activity.run.failed-is-never-requeued-by-itself`).

Spec: docs/contributor_manual/specs/ui/activity-pane.md. WHY (owner 2026-11-13, decision 15): work that had failed started
again by itself. The last hole: a recipe parked on a step's paused run whose row was since deleted came back to the lane,
read the missing run as a failed step and went on to its next steps. It is held instead, paused, saying "Its step's run is
gone. Continue to run that step again", at the open and when the lane takes it up; only Continue runs the step again.

Through `jobs.resume` (what a library open calls), the real jobs table and a real lane thread; no model is called.
"""
from __future__ import annotations

import json
import time

import pytest

from fichero_server.execution import jobs
from fichero_server.recipes import runner

KIND = "t-never-requeued"


@pytest.fixture(autouse=True)
def rows_are_made_with_the_lanes_held():
    """A row is enqueued waiting and then given its state: the lanes are held meanwhile, then let go by the test."""
    jobs.set_mode("paused")
    yield
    jobs.set_mode("automatic")


def _row(db, kind, subject, state, reason=None, detail=None):
    job_id = jobs.enqueue(db, kind, subject)
    db.execute("UPDATE jobs SET state = ?, reason = ?, detail = ? WHERE id = ?", [state, reason, detail, job_id])
    return job_id


def _rows(db):
    return sorted(db.execute_fetchall("SELECT id, state, reason FROM jobs"))


def _parked(db, subject, child):
    detail = {"awaiting": {"card": "read", "child": child}}
    return _row(db, runner.KIND, subject, "waiting", jobs.PAUSED_WITH_RUN, json.dumps(detail))


def test_an_opened_library_left_a_minute_starts_nothing_and_the_parked_recipe_says_its_step_run_is_gone(db, monkeypatch):
    ran: list[str] = []
    monkeypatch.setitem(jobs.KINDS, KIND, jobs.Kind(run=lambda db, subject: ran.append(subject), model=None, name="Thumbnail"))
    runner.register_job_kinds()
    monkeypatch.setattr(runner, "_run", lambda db, job_id: ran.append(job_id))
    failed_run = _row(db, runner.KIND, "recipe:yesterday", "failed", "Anthropic has no credit left")
    failed_thumbnail = _row(db, KIND, "page.png", "failed", "The thumbnail for page.png could not be made.")
    parked = _parked(db, "recipe:parked", "a-step-run-that-was-deleted")

    jobs.resume(db)  # the open
    jobs.set_mode("automatic")  # Run Automatically is on
    jobs.wake_lane(db)
    time.sleep(1.5)  # the lanes look: every lane thread has had its pick

    assert ran == [], "no row was taken up, so no model was called"
    assert _rows(db) == sorted([
        (failed_run, "failed", "Anthropic has no credit left"),
        (failed_thumbnail, "failed", "The thumbnail for page.png could not be made."),
        (parked, "paused", "Its step's run is gone. Continue to run that step again"),
    ]), "no new row, the failed rows unchanged, the parked recipe paused with its line"


def test_a_recipe_parked_on_a_run_that_is_still_there_keeps_its_own_words_at_the_open(db):
    runner.register_job_kinds()
    step = _row(db, "workflow", "thread-still-there", "paused", "Paused by you")
    parked = _parked(db, "recipe:parked", step)

    jobs.resume(db)

    assert db.execute_fetchone("SELECT state, reason FROM jobs WHERE id = ?", [parked]) == ("paused", jobs.PAUSED_WITH_RUN)


def test_a_parked_recipe_whose_step_runs_row_is_gone_but_whose_state_is_kept_keeps_its_own_words_at_the_open(db, monkeypatch):
    """The open and the lane decide "the step run is gone" the same way: Continue adopts a run whose own state is kept, so the
    row must not say Continue runs the step again."""
    from fichero_server.execution import runner as engine

    runner.register_job_kinds()
    monkeypatch.setattr(engine, "_get_workflow_state", lambda thread: {"status": "paused"})
    parked = _parked(db, "recipe:parked", "a-run-whose-row-was-cleared")

    jobs.resume(db)

    assert db.execute_fetchone("SELECT state, reason FROM jobs WHERE id = ?", [parked]) == ("paused", jobs.PAUSED_WITH_RUN)


@pytest.mark.parametrize("detail", ['{"awaiting": {"child":', "null", '["awaiting"]', '{"awaiting": "a word"}'])
def test_a_parked_row_whose_detail_cannot_be_read_does_not_stop_the_open_from_holding_unfinished_work(db, detail):
    """One bad parked row raised inside `resume`, so the rows a quit left unfinished were never paused and started by themselves."""
    runner.register_job_kinds()
    bad = _row(db, runner.KIND, "recipe:bad-detail", "paused", jobs.PAUSED_WITH_RUN, detail)
    left = _row(db, KIND, "page.png", "waiting")

    jobs.resume(db)

    assert db.execute_fetchone("SELECT state FROM jobs WHERE id = ?", [left]) == ("paused",), "the quit-hold still ran"
    assert db.execute_fetchone("SELECT state, reason FROM jobs WHERE id = ?", [bad]) == ("paused", jobs.PAUSED_WITH_RUN)


def test_the_hold_raises_for_a_step_run_with_no_row_and_no_state_and_adopts_one_that_has_either(db, monkeypatch):
    from fichero_server.execution import runner as engine

    monkeypatch.setattr(engine, "_get_workflow_state", lambda thread: None)  # the run's own state is gone too
    with pytest.raises(jobs.JobPaused, match="Its step's run is gone. Continue to run that step again"):
        runner._hold_if_step_run_is_gone(db, "a-step-run-that-was-deleted")

    # A run whose job row was cleared but whose own state is kept is adopted, never held (## 666).
    monkeypatch.setattr(engine, "_get_workflow_state", lambda thread: {"status": "completed"})
    runner._hold_if_step_run_is_gone(db, "a-step-run-that-was-deleted")
    step = _row(db, "workflow", "thread-there", "paused")
    monkeypatch.setattr(engine, "_get_workflow_state", lambda thread: None)
    runner._hold_if_step_run_is_gone(db, step)


def test_a_job_that_holds_itself_for_the_person_ends_paused_with_its_words_and_is_not_picked_again(db, monkeypatch):
    took: list[str] = []

    def run(db, subject):
        took.append(subject)
        raise jobs.JobPaused(jobs.STEP_RUN_GONE)

    monkeypatch.setitem(jobs.KINDS, KIND, jobs.Kind(run=run, model=None, name="Recipe"))
    job_id = jobs.enqueue(db, KIND, "held")
    jobs.set_mode("automatic")
    state = "SELECT state, reason, finished_at FROM jobs WHERE id = ?"
    for _ in range(200):
        if db.execute_fetchone(state, [job_id])[0] == "paused":
            break
        time.sleep(0.05)
    assert db.execute_fetchone(state, [job_id]) == ("paused", jobs.STEP_RUN_GONE, None)

    jobs.wake_lane(db)
    time.sleep(1.0)
    assert took == ["held"], "a paused row is not taken up again by itself"

    assert jobs.pause_job(db, job_id, False) == "waiting", "the person's Continue lets it go"
