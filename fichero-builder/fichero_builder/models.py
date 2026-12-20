"""One model per role from the rules file (dev-workflows.models.by-config): `harness.toml` [models] names, per role,
a provider and a model; a role whose provider is not in [models].providers is a Question for a person, never a
silent fallback. A role changes model only by someone editing the file. Imports nothing from the engine."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

ROLES = ("builder", "reviewer", "spec-writer", "helper", "researcher", "manager")  # manager: reads and answers the loop's alerts


EFFORTS = ("low", "medium", "high")


class Question(Exception):
    """Something a person must answer before the role can run."""


@dataclass(frozen=True)
class Model:
    provider: str
    model: str
    context: int = 200_000
    effort: str | None = None  # low | medium | high; None starts the harness's own default


def up_model(model: str, up: str) -> str:
    """The model a step's one round runs on: `up` when set, keeping the role's context-window suffix (`opus[1m]`): a step up never
    lowers the window the role was given."""
    if not up:
        return model
    suffix = model[model.rfind("["):] if model.endswith("]") and "[" in model else ""
    return up if "[" in up or not suffix else up + suffix


def load(root) -> dict:
    f = Path(root) / "harness.toml"
    return tomllib.loads(f.read_text()).get("models", {}) if f.is_file() else {}


def for_role(cfg: dict, role: str, spend=None) -> Model:
    """The role's Model; a Question names what is missing (role, provider, or a provider nobody set up). With `spend` (a
    watcher.Spend), a role on a provider that bills by use and has no weekly cap is a Question too
    (local.spend.metered-provider-needs-a-cap)."""
    m = _for_role(cfg, role)
    if spend is not None:
        from fichero_builder import watcher
        if watcher.is_metered(spend, m.provider) and spend.week_usd.get(m.provider, 0) <= 0:
            raise Question(f"harness.toml [models].{role} uses {m.provider!r}, which bills by use, and [spend.week_usd] gives it no weekly cap")
    return m


def _for_role(cfg: dict, role: str) -> Model:
    row = cfg.get(role)
    if not isinstance(row, dict) or not row.get("provider") or not row.get("model"):
        raise Question(f"harness.toml [models].{role} must name a provider and a model")
    known = cfg.get("providers") or []
    if row["provider"] not in known:
        raise Question(f"harness.toml [models].{role} uses provider {row['provider']!r}, not among providers {known}: set it up or change the role")
    effort = row.get("effort")
    if effort is not None and effort not in EFFORTS:
        raise Question(f"harness.toml [models].{role} effort {effort!r} must be one of {list(EFFORTS)}")
    return Model(row["provider"], row["model"], int(row.get("context", Model.context)), effort)
