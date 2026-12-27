"""Several recipes in one project, each for its own language/script (`recipes-run.scoped.*`, #8323): read them, save them
(audited, undoable), and show the split plan of a mixed set before it starts. The matching is `recipes/scoped.py`."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action as registry_action, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.api.routes.document.format_import import ErrorDetail as _ErrorDetail
from fichero_server.db import Database

from fichero_server.api.routes.system.recipe_cloud_cap import router  # one mount (#8323)


def _library(db: Database) -> Path:
    return Path(db.path).parent


class ScopeRule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    language: str | None = Field(None, description="the pages' language, by name (Spanish, Latin)")
    script: str | None = Field(None, description="the pages' script, ISO 15924 (Latn, Hant)")
    hand: str | None = Field(None, description="the pages' hand (secretary)")
    folder_id: str | None = Field(None, description="a folder: every page under it")


class ScopedRecipe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(description="the recipe's name inside the project, unique")
    name: str | None = Field(None, description="what a person calls it")
    scope: ScopeRule
    recipe: dict[str, Any] = Field(description="the recipe itself, as the project's own is")


class ScopedRecipes(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipes: list[ScopedRecipe] = Field(default_factory=list)
    pins: dict[str, str] = Field(default_factory=dict, description="page id -> recipe id: a page set by hand to a recipe keeps it")


class ScopedPlanRow(BaseModel):
    recipe_id: str
    name: str
    scope: dict[str, str]
    pages: int
    page_ids: list[str]
    cost_usd: float | None = None


class NoRecipePages(BaseModel):
    pages: int
    page_ids: list[str]
    words: str


class ScopedPlan(BaseModel):
    recipes: list[ScopedPlanRow]
    no_recipe: NoRecipePages
    why: dict[str, str] = Field(description="page id -> which recipe applies to it and why")
    words: str = Field(description="the plan in one sentence: how many pages go to each recipe")


def _as_dict(value: ScopedRecipes) -> dict[str, Any]:
    return {"recipes": [r.model_dump(exclude_none=True) for r in value.recipes], "pins": dict(value.pins)}


@router.get("/project/scoped", response_model=ScopedRecipes)
async def read_scoped(db: Database = Depends(get_library_database)) -> ScopedRecipes:
    """The project's recipes for one language or script each, and the pages set by hand to one."""
    from fichero_server.recipes import scoped

    try:
        return ScopedRecipes(**scoped.read(_library(db)))
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=f"The scoped recipes cannot be read: {exc}") from exc


@router.put("/project/scoped", response_model=ScopedRecipes, responses={422: {"model": _ErrorDetail,
                    "description": "a scope names nothing, or a page is set to a recipe the project does not have"}})
async def save_scoped(request: ScopedRecipes, db: Database = Depends(get_library_database_for_write),
                      ctx: ActionContext = Depends(action_context)) -> ScopedRecipes:
    """Save the project's scoped recipes whole, in one audited, undoable step."""
    try:
        registry.invoke(db, "project.save_scoped_recipes", _as_dict(request), ctx)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return request


@router.get("/project/scoped/plan", response_model=ScopedPlan)
async def scoped_plan(db: Database = Depends(get_library_database)) -> ScopedPlan:
    """What a Start on this project's pages does before it starts: how many pages go to each recipe, and the pages no recipe
    covers, which use the project's own recipe ("no recipe for this language")."""
    import asyncio

    from fichero_server.recipes import scoped

    library = _library(db)
    held = scoped.read(library)
    facts = await asyncio.to_thread(scoped.page_facts, db, library)
    try:
        return ScopedPlan(**scoped.plan_split(facts, held["recipes"], held["pins"]))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class SaveScopedParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipes: list[dict[str, Any]] = Field(default_factory=list)
    pins: dict[str, str] = Field(default_factory=dict)


def _invert_scoped(before: dict | None, after: dict | None, ctx: ActionContext):
    return ("project.save_scoped_recipes", before or {"recipes": [], "pins": {}})


@registry_action("project.save_scoped_recipes", SaveScopedParams, domains=["project"], undoable=True, invert=_invert_scoped)
def _action_save_scoped(db: Database, params: SaveScopedParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.recipes import scoped

    library = _library(db)
    before = scoped.read(library)
    scoped.write(library, params.recipes, params.pins)
    after = {"recipes": params.recipes, "pins": params.pins}
    return after, ChangeSpec(domains=["project"], target_ids=[], before=before, after=after, emit_type="project.scoped_recipes_saved")
