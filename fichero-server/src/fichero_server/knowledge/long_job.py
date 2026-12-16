"""Job-shaped actions for the long kg routes (`audit.every-mutating-route-uses-the-registry`, #4831).

A rebuild of the derived stores, a link-model training and the applying of a prediction run each take seconds to
minutes: run inside `registry.invoke` they would hold the library's write transaction. So the action only STARTS the
work: it writes the job's row (running, the request as its detail) and its `ActionAudit` row, which holds the job id
and the request, in one transaction. The route then does the work outside that transaction, under `running`, which
ends the row done or failed.

Every registered action is reachable from every door (`POST /api/actions/invoke`, MCP, AppleScript), and from those
the row would stay running with no work behind it. So `start` refuses (`ActionRefused`, a 409) unless the route
invoked the action under `by_route`, and the three actions get no AppleScript verb.

ponytail: the route still answers with the work's result, so the request lasts as long as the work does. Queued
training whose request returns at once is `kg.predict.training-is-a-job` in `specs/kg/kg-predictions.md` (#7366).
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator

from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ActionRefused, ChangeSpec, action
from fichero_server.db import Database

REBUILD_KIND = "kg-rebuild"
TRAIN_KIND = "link-model-train"
APPLY_KIND = "link-predictions-apply"
_NAMES = {
    REBUILD_KIND: "Rebuild the knowledge graph's search and export files",
    TRAIN_KIND: "Train the link model",
    APPLY_KIND: "Apply predicted links",
}

_BY_ROUTE: ContextVar[bool] = ContextVar("long_job_by_route", default=False)


@contextmanager
def by_route() -> Iterator[None]:
    """The route that does the work invokes its job-start action inside this; `start` refuses outside it."""
    token = _BY_ROUTE.set(True)
    try:
        yield
    finally:
        _BY_ROUTE.reset(token)


def register_job_kinds() -> None:
    from fichero_server.execution import jobs

    for kind, name in _NAMES.items():
        if kind not in jobs.KINDS:
            # The route runs the row itself (`jobs.start_own_row`); nothing is left for a lane to run again.
            jobs.register_kind(kind, None, model=None, lane="database", name=name)


def start(db: Database, kind: str, subject: str, params: BaseModel) -> tuple[dict, ChangeSpec]:
    """The body of a job-shaped action: the job's row, running, and the change spec that names it."""
    from fichero_server.execution import jobs

    if not _BY_ROUTE.get():
        raise ActionRefused(f"{_NAMES[kind]}: this action only records the start of work its own route does; call the route.")
    register_job_kinds()
    request = params.model_dump(mode="json")
    job_id = jobs.start_own_row(db, kind, subject, json.dumps(request), replaces_held="Started again")
    return {"job_id": job_id}, ChangeSpec(domains=["job"], target_ids=[], after={"job_id": job_id, "request": request})


@contextmanager
def running(db: Database, kind: str, job_id: str) -> Iterator[None]:
    """The work of a started job: its row ends done, or failed with the failure in row words, and the failure is raised."""
    from fichero_server.execution import jobs

    try:
        yield
    except Exception as exc:
        jobs.end_own_row(db, job_id, "failed", jobs.failed_reason(kind, exc))
        raise
    jobs.end_own_row(db, job_id, "done")


class RebuildRequest(BaseModel):
    """Toggle which derived stores get refreshed."""
    vectors: bool = True
    triples: bool = True


# Not undoable: the derived stores are rebuilt from the canonical rows, which the rebuild does not change.
@action("kg.rebuild", RebuildRequest, domains=["job"], undoable=False)
def _action_start_rebuild(db: Database, params: RebuildRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Start a rebuild of the derived stores: the job's row and the audit row that names it (`long_job`)."""
    return start(db, REBUILD_KIND, "kg", params)


class TrainParams(BaseModel):
    model: str = "TransE"
    embedding_dim: int = 64
    num_epochs: int = 50


# Not undoable: training writes a model file beside the project and no library row.
@action("pykeen.train", TrainParams, domains=["job"], undoable=False)
def _action_start_training(db: Database, params: TrainParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Start a link-model training: the job's row and the audit row that names it (`long_job`)."""
    return start(db, TRAIN_KIND, params.model, params)


class ApplyPredictionRunParams(BaseModel):
    run_id: str
    min_confidence: float = 0.7
    max_links: int = 100


# Not undoable: the job saves the links after this row is written, so the row holds no list of them to take back.
@action("kg.predictions.apply", ApplyPredictionRunParams, domains=["job"], undoable=False)
def _action_start_apply(db: Database, params: ApplyPredictionRunParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    """Start the applying of a prediction run: the job's row and the audit row that names it (`long_job`)."""
    return start(db, APPLY_KIND, params.run_id, params)
