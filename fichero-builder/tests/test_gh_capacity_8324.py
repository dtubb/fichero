"""#8324: the concurrency count is read from the runs list as it stands, a runner fault is not a red, and the status reports GitHub per workflow."""
from __future__ import annotations

import time

from fichero_builder import ci

JOB_LIVE = [{"status": "in_progress"}]


def _runs(live: int, done: int) -> list[dict]:
    """A recorded runs list: `live` in progress, `done` completed (as the runs JSON of 2026-12-21 07:00-10:00 had them)."""
    return [{"id": n, "status": "in_progress"} for n in range(live)] + [{"id": 1000 + n, "status": "completed", "conclusion": "failure"} for n in range(done)]


def test_one_run_in_progress_and_149_completed_count_as_one_job_in_use():
    asked = []

    def jobs_of(run_id):
        asked.append(run_id)
        return JOB_LIVE  # a stale job list on a completed run must not count either
    assert ci.busy_jobs(_runs(1, 149), jobs_of) == 1
    assert asked == [0], "a completed run is not asked about"


def test_queued_and_waiting_runs_count_their_unfinished_jobs_only():
    runs = [{"id": 1, "status": "queued"}, {"id": 2, "status": "in_progress"}, {"id": 3, "status": "waiting"}]
    jobs = {1: [{"status": "queued"}], 2: [{"status": "completed"}, {"status": "in_progress"}, {"status": "queued"}], 3: []}
    assert ci.busy_jobs(runs, lambda i: jobs[i]) == 3
    assert ci.busy_jobs([], lambda i: JOB_LIVE) == 0


def _job(conclusion, *steps):
    return {"name": "Guards", "conclusion": conclusion, "steps": [{"name": n, "conclusion": c} for n, c in steps]}


def test_a_failure_before_the_guards_step_or_a_timeout_is_a_runner_fault_and_a_failed_guards_step_is_a_red():
    setup = _job("failure", ("Run actions/checkout@v7", "success"), ("Install the engine", "failure"), ("Guards", ""))
    assert "Install the engine" in ci.runner_fault([setup])
    assert "timed_out" in ci.runner_fault([_job("timed_out")])
    assert ci.runner_fault([_job("failure", ("Install the engine", "success"), ("Guards", "failure"))]) == ""
    assert ci.runner_fault([_job("failure")]) == "", "no steps known: not guessed to be the runner's"
    assert ci.runner_fault([_job("timed_out"), _job("failure", ("Install", "success"), ("Run pytest", "failure"))]) == "", "a real red beside a timed-out leg stays red"
    assert ci.runner_fault([_job("success")]) == ""


def test_one_job_failing_in_set_up_and_another_in_its_tests_is_a_red_not_a_runner_fault():
    setup = _job("failure", ("Install the engine", "failure"), ("Guards", ""))
    red = _job("failure", ("Install the engine", "success"), ("Guards", "failure"))
    assert ci.runner_fault([setup, red]) == ""
    assert ci.runner_fault([red, setup]) == ""
    assert "Install the engine" in ci.runner_fault([setup, setup])


def test_a_record_with_no_jobs_does_not_read_the_journal(monkeypatch):
    monkeypatch.setattr(ci.journal, "read", lambda *a, **k: (_ for _ in ()).throw(AssertionError("journal read")))
    ci.record([], "abc", ci.Cfg())


def test_the_status_reports_minutes_and_outcomes_per_workflow_this_month():
    ts = time.strftime("%Y-%m-%dT10:00:00")
    rows = [{"ts": ts, "event": "ci", "state": "job", "kind": "actions", "workflow": "guards.yml", "minutes": 3},
            {"ts": ts, "event": "ci", "state": "job", "kind": "actions", "workflow": "guards.yml", "minutes": 2},
            {"ts": ts, "event": "ci", "state": "job", "kind": "actions", "workflow": "swift.yml", "minutes": 40},
            {"ts": "2020-01-01T10:00:00", "event": "ci", "state": "job", "kind": "actions", "workflow": "guards.yml", "minutes": 99},
            {"ts": ts, "event": "try", "kind": "guards", "ok": True},
            {"ts": ts, "event": "try", "kind": "guards", "ok": False},
            {"ts": ts, "event": "try", "kind": "guards", "ok": None, "fault": "step 'Install the engine' failed before the tests ran"},
            {"ts": ts, "event": "try", "kind": "compile", "ok": None, "state": "none"}]
    got = ci.by_workflow(rows)
    assert got["guards.yml"] == {"minutes": 5.0, "green": 1, "red": 1, "runner_fault": 1, "not_run": 0}
    assert got["swift.yml"] == {"minutes": 40.0, "green": 0, "red": 0, "runner_fault": 0, "not_run": 1}
