"""The search log's rows and the audited actions that write them (`research.plan.search-log`, #6958)."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.models.research import SearchLogEntry


class SearchLogCreateRequest(BaseModel):
    project_id: str
    task_id: str | None = None
    step_id: str | None = None
    searched_at: datetime | None = None
    catalogue: str
    terms: str
    hits: int = Field(default=0, ge=0)
    source_ids: list[str] = Field(default_factory=list)
    created_by: str = "human"


class SearchLogIdParams(BaseModel):
    entry_id: str


class SearchLogRestoreParams(BaseModel):
    snapshot: dict[str, Any]


def create_search_log_impl(db: Database, request: SearchLogCreateRequest) -> SearchLogEntry:
    fields = request.model_dump(exclude_none=True)
    entry = SearchLogEntry(**fields)
    db.save(entry)
    return entry



def _spec(row_id: str, *, verb: str, before: dict[str, Any] | None = None, after: dict[str, Any] | None = None) -> ChangeSpec:
    return ChangeSpec(
        domains=["research"], target_ids=[row_id], before=before, after=after,
        emit_type=f"research.{verb}", research_ids=[row_id], row_kind="search_log",
    )


@action(
    "research.search_log.create",
    SearchLogCreateRequest,
    domains=["research"],
    undoable=True,
    invert=lambda before, after, ctx: ("research.search_log.delete", {"entry_id": after["id"]})
    if after and after.get("id")
    else None,
)
def _action_create_search_log(
    db: Database, params: SearchLogCreateRequest, ctx: ActionContext
) -> tuple[SearchLogEntry, ChangeSpec]:
    entry = create_search_log_impl(db, params)
    return entry, _spec(entry.id, verb="created", after=entry.model_dump(mode="json"))


@action(
    "research.search_log.delete",
    SearchLogIdParams,
    domains=["research"],
    undoable=True,
    invert=lambda before, after, ctx: ("research.search_log.restore", {"snapshot": before}) if before else None,
)
def _action_delete_search_log(
    db: Database, params: SearchLogIdParams, ctx: ActionContext
) -> tuple[dict[str, Any], ChangeSpec]:
    entry = db.get(SearchLogEntry, params.entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail=f"Search log row not found: {params.entry_id}")
    before = entry.model_dump(mode="json")
    db.delete(entry)
    return {"status": "deleted", "id": params.entry_id}, _spec(
        params.entry_id, verb="deleted", before=before, after={"id": params.entry_id}
    )


@action("research.search_log.restore", SearchLogRestoreParams, domains=["research"])
def _action_restore_search_log(
    db: Database, params: SearchLogRestoreParams, ctx: ActionContext
) -> tuple[SearchLogEntry, ChangeSpec]:
    entry = SearchLogEntry(**params.snapshot)
    db.save(entry)
    return entry, _spec(entry.id, verb="updated", after=entry.model_dump(mode="json"))
