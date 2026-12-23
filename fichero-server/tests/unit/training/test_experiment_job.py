"""`mql.exp.is-an-engine-job`, `mql.exp.every-run-logged` (#8125): an experiment is a row of the jobs table whose
run appends one complete line to the experiment log, whatever the outcome, and never rewrites a line."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fichero_server.execution import jobs
from fichero_server.training import experiment, experiment_job

RECORD = experiment.ExperimentRecord(step="names", language="es", kind=experiment.CONFIGURATION, model="m",
                                     model_revision="r1", model_licence="apache-2.0")


@pytest.fixture(autouse=True)
def kinds(monkeypatch):
    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)
    experiment_job.register_job_kinds()


def _run(db, job_id):
    subject = db.execute_fetchone("SELECT subject FROM jobs WHERE id = ?", [job_id])[0]
    return jobs.KINDS[experiment_job.KIND].run(db, subject)


def _log(db):
    path = Path(db.path).parent / experiment_job.LOG_NAME
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_a_run_that_succeeds_appends_one_complete_line(db):
    seen = []
    experiment_job.RUNNERS[experiment.CONFIGURATION] = lambda record, should_stop: seen.append(record) or {"dev_score": 0.8}
    job_id = experiment_job.start(db, RECORD, started_by="test")["job_id"]
    _run(db, job_id)
    [line] = _log(db)
    assert line["outcome"] == "done" and line["result"] == {"dev_score": 0.8}
    assert line["record"]["model_revision"] == "r1" and line["hash"] == experiment.record_hash(RECORD)
    assert line["run_id"] == job_id and seen == [RECORD]
    assert json.loads(db.execute_fetchone("SELECT detail FROM jobs WHERE id = ?", [job_id])[0])["record"]["step"] == "names"


def test_a_run_that_fails_appends_one_line_and_still_fails_the_job(db):
    def boom(record, should_stop):
        raise RuntimeError("the trainer fell over")
    experiment_job.RUNNERS[experiment.CONFIGURATION] = boom
    job_id = experiment_job.start(db, RECORD, started_by="test")["job_id"]
    with pytest.raises(RuntimeError, match="fell over"):
        _run(db, job_id)
    [line] = _log(db)
    assert line["outcome"] == "failed" and "fell over" in line["error"] and line["record"]["step"] == "names"


def test_a_stopped_run_appends_one_cancelled_line(db):
    def stopped(record, should_stop):
        db.execute("UPDATE jobs SET state = 'running' WHERE id = ?", [job_id])  # as the scheduler holds it
        assert experiment_job.request_cancel(db, job_id) == "running"
        assert should_stop()
        return None
    experiment_job.RUNNERS[experiment.CONFIGURATION] = stopped
    job_id = experiment_job.start(db, RECORD, started_by="test")["job_id"]
    with pytest.raises(jobs.JobCancelled):
        _run(db, job_id)
    [line] = _log(db)
    assert line["outcome"] == "cancelled"


def test_a_kind_with_no_runner_is_logged_as_failed(db):
    experiment_job.RUNNERS.pop(experiment.CONFIGURATION, None)
    job_id = experiment_job.start(db, RECORD, started_by="test")["job_id"]
    with pytest.raises(LookupError):
        _run(db, job_id)
    assert [line["outcome"] for line in _log(db)] == ["failed"]


def test_a_second_write_for_the_same_run_is_refused(db):
    experiment_job.append_log(db, "run-1", RECORD, "done", result={})
    with pytest.raises(ValueError, match="already logged"):
        experiment_job.append_log(db, "run-1", RECORD, "failed", error="x")
    assert len(_log(db)) == 1


def test_an_incomplete_record_is_refused_before_a_job_exists(db):
    bare = experiment.ExperimentRecord(step="names", language="es", kind=experiment.CONFIGURATION, model="m",
                                       model_revision="", model_licence="mit")
    with pytest.raises(experiment.InvalidExperiment, match="model_revision"):
        experiment_job.start(db, bare, started_by="test")
    assert db.execute_fetchone("SELECT COUNT(*) FROM jobs WHERE kind = ?", [experiment_job.KIND])[0] == 0
