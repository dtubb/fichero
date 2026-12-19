"""One model's load, unload and run settings (`models.manage.load-and-unload`, `models.run-settings.per-model`, #6588).

Split from `activity.py`, which holds the Activity window's other routes; the same `/api/activity` prefix. Holds the Models
tree's one list too (`GET /api/activity/models`).
"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.auth import action_context
from fichero_server.api.errors import ErrorDetail
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.api.routes.auth.accounts import _require_authenticated_or_bootstrap, _require_owner_or_bootstrap
from fichero_server.api.routes.ai.hpc import HpcClusterListResponse, cluster_list_answer
from fichero_server.api.routes.ai.providers import (
    ProviderCatalogListResponse, ProviderListResponse, catalog_answer, get_app_database, provider_list_answer,
)
from fichero_server.api.routes.system.activity import ActivityModel, ActivityPlace, ThisMac, TrainedModel
from fichero_server.db import Database
from fichero_server.db.app import AppDatabase
from fichero_server.workflows.model_actions import ModelHoldBody, ModelRunSettingsBody, hold_row  # registers the models.* actions

router = APIRouter(prefix="/activity", tags=["activity"])


class ActivityModelsResponse(BaseModel):
    models: list[ActivityModel] = Field(default_factory=list)
    trained: list[TrainedModel] = Field(default_factory=list, description="the models trained in this project")
    places: list[ActivityPlace] = Field(default_factory=list, description="every place set up, used or not")
    this_mac: Optional[ThisMac] = None
    providers: Optional[ProviderListResponse] = Field(
        default=None, description="the providers list (`GET /api/providers`), read by the engine into this answer")
    catalog: Optional[ProviderCatalogListResponse] = Field(
        default=None, description="the providers catalog (`GET /api/providers/catalog`), read into this answer")
    clusters: Optional[HpcClusterListResponse] = Field(
        default=None, description="the clusters list (`GET /api/hpc/clusters`), read into this answer")


@router.get("/models", response_model=ActivityModelsResponse)
async def activity_models(
    db: Database = Depends(get_library_database),
    app_db: AppDatabase = Depends(get_app_database),
) -> ActivityModelsResponse:
    """The Models tree (`activity.window.models-tree`, `activity.resources.everything-measured`, #6588): every model this
    project used today, the engine holds now or this Mac has installed, by place (this Mac, remote, cloud) and provider,
    loaded or not, active or not, its memory where measured, today's pages, calls and seconds; every place set up; and the
    providers list, the catalog and the clusters list, so the window reads one route (`models.window.one-list`)."""
    from fichero_server.workflows.activity_models import (
        add_credit, chosen_cloud_models, installed_embedders, models, places, this_mac, trained_rows,
    )

    listed = await asyncio.to_thread(places)
    found = await asyncio.to_thread(lambda: models(db, accounts={(p["place"], p["provider"]): p["account"] for p in listed},
                                                   chosen=chosen_cloud_models(), embedders=installed_embedders()))
    add_credit(listed, found)
    return ActivityModelsResponse(models=[ActivityModel(**m) for m in found],
                                  trained=[TrainedModel(**t) for t in await asyncio.to_thread(trained_rows, db)],
                                  places=[ActivityPlace(**p) for p in listed],
                                  this_mac=ThisMac(**await asyncio.to_thread(this_mac, db)),
                                  providers=await asyncio.to_thread(provider_list_answer, app_db),
                                  catalog=await asyncio.to_thread(catalog_answer),
                                  clusters=await asyncio.to_thread(cluster_list_answer, app_db))


class ModelRunSettingsResponse(BaseModel):
    id: str
    kind: str = Field(description="kraken, yolo, mlx or cloud: which knobs the model has")
    settings: dict[str, Any] = Field(description="every knob of its kind; null where it is on Auto")
    bounds: dict[str, list[Any]] = Field(description="per knob: its kind (int, float, choice) and its low and high, or the words allowed")


def _model_run_settings_answer(model_id: str, row: dict[str, Any]) -> ModelRunSettingsResponse:
    from fichero_server.llm import model_run_settings as mrs

    kind = mrs.kind_of(row)
    if kind is None:
        raise HTTPException(status_code=404, detail=f"The engine reads no run settings for {row['name']} ({row['provider']}).")
    return ModelRunSettingsResponse(id=model_id, kind=kind, settings=mrs.model_settings(kind, model_id),
                                    bounds={k: list(v) for k, v in mrs.MODEL_KNOBS[kind].items()})


def _row_or_404(db: Database, model_id: str) -> dict[str, Any]:
    from fichero_server.workflows import model_hold

    try:
        return hold_row(db, model_id)
    except model_hold.ModelHoldError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.words) from exc


@router.get("/models/run-settings", response_model=ModelRunSettingsResponse, dependencies=[Depends(_require_authenticated_or_bootstrap)],
            responses={404: {"model": ErrorDetail}})
async def get_model_run_settings(id: str, db: Database = Depends(get_library_database)) -> ModelRunSettingsResponse:
    """One model's run settings, kept per model per place (`models.run-settings.per-model`, #6588): each knob of its kind,
    null where it is on Auto, and each knob's bounds. 404 for a model not in the list or one the engine reads none for."""
    row = await asyncio.to_thread(_row_or_404, db, id)
    return await asyncio.to_thread(_model_run_settings_answer, id, row)


@router.put("/models/run-settings", response_model=ModelRunSettingsResponse, dependencies=[Depends(_require_owner_or_bootstrap)],
            responses={404: {"model": ErrorDetail}, 422: {"model": ErrorDetail}})
async def put_model_run_settings(
    body: ModelRunSettingsBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ModelRunSettingsResponse:
    """Set (a value) or put on Auto (null) the knobs sent; the others keep their value. 422 in words for a value out of range."""
    row = await asyncio.to_thread(_row_or_404, db, body.id)
    await asyncio.to_thread(_model_run_settings_answer, body.id, row)  # 404 for a model with none
    try:
        registry.invoke(db, "models.set_model_run_settings", {"id": body.id, "values": body.values}, ctx)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await asyncio.to_thread(_model_run_settings_answer, body.id, row)


class ModelHoldResponse(BaseModel):
    id: str
    loaded: bool = Field(description="held in memory after the call")
    freed: list[str] = Field(default_factory=list, description="what an unload let go of, by name")


@router.post("/models/unload", response_model=ModelHoldResponse, dependencies=[Depends(_require_owner_or_bootstrap)],
             responses={404: {"model": ErrorDetail}, 409: {"model": ErrorDetail}, 422: {"model": ErrorDetail}})
async def unload_model(
    body: ModelHoldBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ModelHoldResponse:
    """Unload ONE model (`models.manage.load-and-unload`, #6588), not every idle one: 404 for an id not in the list, 409 when it
    is not loaded or a page is reading with it, 422 for a model the engine does not hold itself."""
    return await asyncio.to_thread(_hold, db, ctx, "models.unload_model", body.id)


@router.post("/models/load", response_model=ModelHoldResponse, dependencies=[Depends(_require_owner_or_bootstrap)],
             responses={404: {"model": ErrorDetail}, 409: {"model": ErrorDetail}, 422: {"model": ErrorDetail}})
async def load_model(
    body: ModelHoldBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ModelHoldResponse:
    """Load ONE model into memory now: 409 when it is loaded or does not fit this Mac (the engine's words for the fit), 422
    where the engine loads it only when a step uses it."""
    return await asyncio.to_thread(_hold, db, ctx, "models.load_model", body.id)


def _hold(db: Database, ctx: ActionContext, action_name: str, model_id: str) -> ModelHoldResponse:
    from fichero_server.workflows.model_hold import ModelHoldError

    try:
        result = registry.invoke(db, action_name, {"id": model_id}, ctx)
    except ModelHoldError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.words) from exc
    return ModelHoldResponse.model_validate(result.result)
