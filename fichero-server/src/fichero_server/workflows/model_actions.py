"""The Models window's audited actions on one model: load, unload, and keep its run settings (#6588).

They live with the models area, not in the activity router (`code-org.layers.actions-live-with-their-area`); the router keeps
the routes and imports this module, which registers the actions."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database


class ModelHoldBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, description="the model's id in the models answer")


class ModelRunSettingsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, description="the model's id in the models answer (it carries its place)")
    values: dict[str, Any] = Field(description="knob -> value; null puts the knob on Auto (Reset to Auto sends every knob null)")


def hold_row(db: Database, model_id: str) -> dict[str, Any]:
    from fichero_server.workflows import model_hold
    from fichero_server.workflows.activity_models import models, places

    listed = places()
    return model_hold.find_row(models(db, accounts={(p["place"], p["provider"]): p["account"] for p in listed}), model_id)


@action("models.unload_model", ModelHoldBody, domains=["activity"], owner_only=True, owner_scope="app")
def _action_unload_model(db: Database, params: ModelHoldBody, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.workflows import model_hold

    freed = model_hold.unload(hold_row(db, params.id))
    return {"id": params.id, "loaded": False, "freed": freed}, ChangeSpec(
        domains=["activity"], before={}, after={"freed": freed}, emit_type="models.unloaded")


@action("models.load_model", ModelHoldBody, domains=["activity"], owner_only=True, owner_scope="app")
def _action_load_model(db: Database, params: ModelHoldBody, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.workflows import model_hold

    name = model_hold.load(hold_row(db, params.id))
    return {"id": params.id, "loaded": True, "freed": []}, ChangeSpec(
        domains=["activity"], before={}, after={"loaded": name}, emit_type="models.loaded")


def _invert_model_run_settings(before: dict | None, after: dict | None, ctx: ActionContext):
    before = before or {}
    return ("models.set_model_run_settings", {"id": before["id"], "values": before["settings"]})


@action("models.set_model_run_settings", ModelRunSettingsBody, domains=["activity"], owner_only=True, owner_scope="app",
        undoable=True, invert=_invert_model_run_settings)
def _action_set_model_run_settings(db: Database, params: ModelRunSettingsBody, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.llm import model_run_settings as mrs

    kind = mrs.kind_of(hold_row(db, params.id))
    if kind is None:
        raise ValueError(f"The engine reads no run settings for {params.id}.")
    before = mrs.model_settings(kind, params.id)
    after = mrs.save_model_settings(kind, params.id, params.values)
    return after, ChangeSpec(domains=["activity"], before={"id": params.id, "settings": before},
                             after={"id": params.id, "settings": after}, emit_type="models.run_settings")
