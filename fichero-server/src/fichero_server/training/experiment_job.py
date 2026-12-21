"""An experiment as an engine job and its append-only log (`mql.exp.is-an-engine-job`, `mql.exp.every-run-logged`, #8125).

One experiment is one row of the jobs table (kind `experiment`, its record in the row's detail). The run hands the
record to the runner registered for its kind, and whatever happens (done, failed, stopped) appends exactly one line
to `experiments.jsonl` in the project folder with the full record. A line is never rewritten; a second write for the
same run is refused. No branch, worktree or commit is made. A kind with no runner registered fails loudly.
"""
from __future__ import annotations

import dataclasses
import json
import uuid
from pathlib import Path
from typing import Any, Callable

from fichero_server.execution import jobs
from fichero_server.training import experiment
from fichero_server.training.experiment import ExperimentRecord

KIND = "experiment"
LOG_NAME = "experiments.jsonl"

#: Record kind -> the function that runs one experiment: `(record, should_stop) -> result dict`. The runners start
#: the existing evaluation and training jobs; none is registered here.
RUNNERS: dict[str, Callable[[ExperimentRecord, Callable[[], bool]], dict[str, Any]]] = {}


def _log_path(db: Any) -> Path:
    return Path(db.path).parent / LOG_NAME


def append_log(db: Any, run_id: str, record: ExperimentRecord, outcome: str, *, result: dict[str, Any] | None = None,
               error: str = "") -> None:
    path = _log_path(db)
    if path.exists() and any(json.loads(line)["run_id"] == run_id
                             for line in path.read_text(encoding="utf-8").splitlines() if line):
        raise ValueError(f"run {run_id} is already logged")
    line = {"run_id": run_id, "outcome": outcome, "hash": experiment.record_hash(record),
            "record": dataclasses.asdict(record), "result": result, "error": error}
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n")


def _row(db: Any, job_id: str) -> tuple[str, dict[str, Any]]:
    row = jobs.read_job(db, job_id)
    if row is None or row["kind"] != KIND:
        raise LookupError(f"no {KIND} job {job_id}")
    return row["state"], json.loads(row["detail"] or "{}")


def start(db: Any, record: ExperimentRecord, *, started_by: str) -> dict[str, str]:
    experiment.require_complete(record)
    detail = {"record": dataclasses.asdict(record)}
    job_id = jobs.enqueue(db, KIND, f"experiment:{uuid.uuid4()}", started_by=started_by, detail=json.dumps(detail))
    return {"job_id": job_id}


def run(db: Any, subject: str) -> dict[str, Any] | None:
    job_id = jobs.job_id_for(db, KIND, subject)
    _state, detail = _row(db, job_id)
    record = ExperimentRecord(**{**detail["record"], "preprocessing": tuple(detail["record"]["preprocessing"]),
                                 "postprocessing": tuple(detail["record"]["postprocessing"]),
                                 "data_classes": tuple(detail["record"]["data_classes"])})
    jobs.save_detail(db, job_id, json.dumps(detail), reason=f"Running {record.kind} on {record.step}, {record.language}")

    def should_stop() -> bool:
        return bool(_row(db, job_id)[1].get("cancel"))

    try:
        runner = RUNNERS.get(record.kind)
        if runner is None:
            raise LookupError(f"no runner is registered for {record.kind} experiments")
        result = runner(record, should_stop)
    except Exception as exc:
        append_log(db, job_id, record, "failed", error=str(exc))
        raise
    if should_stop():
        append_log(db, job_id, record, "cancelled")
        raise jobs.JobCancelled("Stopped by you")
    append_log(db, job_id, record, "done", result=result)
    return result


def request_cancel(db: Any, job_id: str) -> str:
    state, detail = _row(db, job_id)
    if state == "waiting":
        jobs.cancel_waiting(db, job_id)
        return "cancelled"
    if state == "running":
        detail["cancel"] = True
        jobs.save_detail(db, job_id, json.dumps(detail))
    return state


def register_job_kinds() -> None:
    if KIND not in jobs.KINDS or jobs.KINDS[KIND].run is None:
        jobs.register_kind(KIND, lambda db, subject: run(db, subject), model=None, lane="remote",
                           name="Run an experiment", cancel=request_cancel)
