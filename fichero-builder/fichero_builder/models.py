"""One model per role from the rules file (dev-workflows.models.by-config): `harness.toml` [models] names, per role,
a provider and a model; a role whose provider is not in [models].providers is a Question for a person, never a
silent fallback. A role changes model only by someone editing the file. Imports nothing from the engine."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from fichero_builder import toml_cache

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


def provider_of_model(cfg: dict, model: str) -> str:
    """The provider of the first of the reviewer, reviewer_fast roles that runs `model`; claude-code when none does (a model name alone has no provider)."""
    return next((r["provider"] for k in ("reviewer", "reviewer_fast") if isinstance(r := cfg.get(k), dict) and r.get("model") == model and r.get("provider")), "claude-code")


def up_model(model: str, up: str) -> str:
    """The model a step's one round runs on: `up` when set, keeping the role's context-window suffix (`opus[1m]`): a step up never
    lowers the window the role was given."""
    if not up:
        return model
    suffix = model[model.rfind("["):] if model.endswith("]") and "[" in model else ""
    return up if "[" in up or not suffix else up + suffix


def load(root) -> dict:
    return toml_cache.parse(Path(root) / "harness.toml").get("models", {})  # #9331: parsed once per change of the file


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


# The model ladder (#8216, #8188): the smallest model that lands a step starts it, one model up when it fails, never down mid-step.
LADDER = ("haiku", "sonnet", "opus")
SMALL_KINDS = ("test-fix", "guard", "rename", "doc-spec")  # these start on Haiku where the lane's model is Sonnet
SMALL_ROLE = "small_builder"  # the [models] role a small step starts on when harness.toml declares it (#8417)
SMALL_BRIEF = 6000  # characters: a longer brief points at more than a small model reads
SMALL_FILES = 3  # code and doc files a small step may name
MIN_STEPS, MIN_GREEN = 10, 0.6  # a kind whose first-time-green rate over its last 10 sized steps is under 60% starts one model up
_FILE = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.(?:py|swift|md|toml|json|html|sh|txt))\b")


def kind_of(text: str) -> str:
    """A step's kind from its brief: builder-code, guard, rename, test-fix, doc-spec, else feature."""
    low, files = text.lower(), set(_FILE.findall(text))
    if "scripts/check_" in low or re.search(r"\bguard\b", low):
        return "guard"
    if re.search(r"\brename\b", low):
        return "rename"
    if files and all("test" in f.rsplit("/", 1)[-1] for f in files) or re.search(r"\b(fix the (failing |flaky )?test|test fix)\b", low):
        return "test-fix"
    if any(f.startswith(("fichero-builder/", "scripts/harness_")) for f in files):
        return "builder-code"
    if (files and all(f.endswith(".md") for f in files)) or ("spec" in low and not files):
        return "doc-spec"
    return "feature"


def _first_green(s: dict) -> bool:
    return not s.get("fix_rounds", 0) and (not s.get("sized") or s["sized"] == SMALL_ROLE or s.get("ran_on") == s["sized"])


NAMED_MODEL = re.compile(r"(?mi)^\s*(?:model|writer model)\s*:\s*\S")


def sized_start(text: str, lane_model: str, steps: list[dict], small: bool = False, ladder: tuple = ()) -> str:
    """With `ladder` ([loop].writer_ladder, #8216) every step of a Sonnet lane starts on `ladder[0]` unless its brief names a model
    (a `Model: x` line). Otherwise:
    'small_builder' (when `small`: [models].small_builder is declared) or 'haiku' for a small kind of step on a Sonnet lane, else ''
    (the lane's model). A kind whose last 10 sized, landed steps were first-time-green under 60% of the time is not small any more."""
    if NAMED_MODEL.search(text):  # a brief that names its model is never sized: it runs on its lane's (role's) model
        return ""
    if ladder and "sonnet" in lane_model:
        return ladder[0]
    kind = kind_of(text)
    if kind not in SMALL_KINDS or not (small or "sonnet" in lane_model) or len(text) > SMALL_BRIEF or len(set(_FILE.findall(text))) > SMALL_FILES:
        return ""
    last = [s for s in steps if s.get("kind") == kind and s.get("sized") and s.get("state") == "landed"][-MIN_STEPS:]
    if len(last) >= MIN_STEPS and sum(_first_green(s) for s in last) / len(last) < MIN_GREEN:
        return ""
    return SMALL_ROLE if small else "haiku"


def step_role(step: dict) -> str:
    """'small_builder' while a step sized onto that role has had no red check and no two empty rounds; '' (the builder role) after."""
    if step.get("sized") != SMALL_ROLE or step.get("model_up") or step.get("fix_rounds") or (step.get("rounds", 0) >= 2 and not step.get("head")):
        return ""
    return SMALL_ROLE



def step_model(step: dict, lane_model: str) -> str:
    """The model a sized step runs on now: its start model, one up once a check was red (`fix_rounds`) or two rounds went by with no commit;
    never lower than the start, never past the top. An unsized step runs on its lane's model.
    A step queued under [loop].writer_ladder (its `ladder`, #8216) climbs that list instead, and a restart, or a `ran_on` already
    above its start, also moves it up: a reset of its rounds or restarts never sends it back down."""
    start, ladder = step.get("sized"), tuple(step.get("ladder") or LADDER)
    if not start or start not in ladder or "sonnet" not in lane_model or step.get("model_up"):
        return lane_model
    up = bool(step.get("fix_rounds") or (step.get("rounds", 0) >= 2 and not step.get("head")))
    if step.get("ladder"):
        ran = step.get("ran_on")
        up = up or bool(step.get("restarts")) or (ran in ladder and ladder.index(ran) > ladder.index(start))
    return ladder[min(ladder.index(start) + up, len(ladder) - 1)]


def report(steps: list[dict]) -> list[dict]:
    """One row per (kind, model) over landed steps: steps, first-time-green rate, mean rounds, mean seconds, mean USD and mean tokens before
    the first commit (the steps that recorded them)."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for s in steps:
        if s.get("state") == "landed" and s.get("kind") and s.get("ran_on"):
            groups.setdefault((s["kind"], s["ran_on"]), []).append(s)

    def mean(g, k):
        v = [x[k] for x in g if x.get(k) is not None]
        return round(sum(v) / len(v), 4) if v else None
    return [{"kind": k, "model": m, "steps": len(g), "first_green": round(sum(_first_green(x) for x in g) / len(g), 2),
             "rounds": mean(g, "rounds"), "seconds": mean(g, "seconds"), "usd": mean(g, "usd"), "turns": mean(g, "turns"), "tokens_first": mean(g, "tokens_first")}
            for (k, m), g in sorted(groups.items())]
