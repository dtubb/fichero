"""A step's switch history (`training-window.switch.never-silent-always-undoable`, #7713): every change of a step's model by
the one writer (`cycle.set_trained_on_step`) is listed with who or what made it, when, both scores and the model it
replaced; Switch Back restores that earlier model, and the trained one stays on disk. Kept beside the recipe, in
`switches.yaml`, oldest first; a switch back is a line of its own, never an edit of the line it undoes.
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fichero_server.core.atomic_json import card_lock

if TYPE_CHECKING:
    from fichero_server.actions.registry import ActionContext
    from fichero_server.db import Database

SWITCHES = "switches.yaml"
SWITCH, BACK = "switch", "back"


class NothingToSwitchBack(LookupError):
    """The step has no switch to undo: none was made, the last was already undone, or the recipe has moved on."""


def _path(library: str | Path) -> Path:
    from fichero_server.recipes.project import FOLDER

    return Path(library) / FOLDER / SWITCHES


def _all(library: str | Path) -> list[dict[str, Any]]:
    import yaml

    path = _path(library)
    return list(yaml.safe_load(path.read_text(encoding="utf-8")) or []) if path.is_file() else []


def switch_history(library: str | Path, step_id: str) -> list[dict[str, Any]]:
    """The step's switches, newest first, each with the model it replaced and the two scores (None where not measured)."""
    return [e for e in reversed(_all(library)) if e["step"] == step_id]


def record_switch(library: str | Path, *, step_id: str, kind: str, previous_model: Any, model: Any,
                  previous_override: dict[str, Any] | None, by: str, because: str, from_cer: float | None,
                  to_cer: float | None, policy: str | None) -> dict[str, Any]:
    """Append one line. `previous_override` is the project override the switch replaced, so a switch back puts the
    person's own choice back as it was."""
    from fichero_server.recipes.project import _write_yaml

    entry = {"step": step_id, "kind": kind, "at": datetime.now(timezone.utc).isoformat(), "by": by, "because": because,
             "from": previous_model, "to": model, "from_cer": from_cer, "to_cer": to_cer, "policy": policy,
             "previous_override": copy.deepcopy(previous_override)}
    with card_lock(_path(library)):
        _write_yaml(_path(library), [*_all(library), entry])
    return entry


def _project_override(recipe: dict[str, Any], step_id: str) -> dict[str, Any] | None:
    return next((o for o in recipe.get("overrides") or [] if (o.get("step"), o.get("scope"), o.get("folder_id")) ==
                 (step_id, "project", None)), None)


def switch_back(db: "Database", *, step_id: str, ctx: "ActionContext") -> dict[str, Any]:
    """Restore the model the step's last switch replaced. Refused (`NothingToSwitchBack`) unless the step's newest line is a
    switch and the step still reads with the model it set."""
    from fichero_server.actions.registry import registry
    from fichero_server.recipes.project import read_project_setup

    library = Path(db.path).parent
    last = next(iter(switch_history(library, step_id)), None)
    recipe = read_project_setup(library).get("recipe") or {}
    step = next((s for s in recipe.get("steps") or [] if s.get("id") == step_id), None)
    if last is None or last["kind"] != SWITCH:
        raise NothingToSwitchBack(f"step {step_id} has no switch to undo")
    if step is None or step.get("model") != last["to"]:
        raise NothingToSwitchBack(f"step {step_id} no longer reads with the model its last switch set")
    here = _project_override(recipe, step_id)
    recipe["overrides"] = [o for o in recipe.get("overrides") or [] if o is not here]
    if last["previous_override"]:
        recipe["overrides"].append(last["previous_override"])
    step["model"] = last["from"]
    registry.invoke(db, "project.save_setup", {"recipe": recipe}, ctx)
    return record_switch(library, step_id=step_id, kind=BACK, previous_model=last["to"], model=last["from"],
                         previous_override=here, by=ctx.actor or "person", because=f"switched back from {_name(last['to'])}",
                         from_cer=last["to_cer"], to_cer=last["from_cer"], policy=last["policy"])


def _name(pin: Any) -> str:
    if isinstance(pin, dict):
        return str(next(iter(pin.values()), "")) if pin else "the step's own reader"
    return str(pin) if pin else "the step's own reader"
