"""The trained model's cycle: a card with its score and its base's, a better model offered, the switch taken (#5240, #4947,
#5337, #5941; `compute.tune.model-comes-back-as-a-card`, `compute.tune.scored-against-your-own-pages`,
`compute.tune.not-default-until-chosen`, `compute.tune.adopted-by-the-recipe`, `compute.tune.loop-is-one-visible-cycle`).

A score is the error per step (the CER on the project's held-out pages) with its range (the project's noise band either
side). Landing writes no default. `evaluation.adopt_trained` is the one rule for a trained reader: past the band it sets
the reader on the step, or, where the person's own choice stands, writes an offer beside the recipe (`write_offer`). Both
that and `take_offer` (the person's act, which alone moves the recipe's version) save through `set_trained_on_step`.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from fichero_server.core.atomic_json import card_lock, write_json_atomic

if TYPE_CHECKING:
    from fichero_server.actions.registry import ActionContext
    from fichero_server.db import Database

OFFERS = "offers.yaml"
#: What the override says made it when the person took an offer: their choice, which no evaluation replaces.
TAKEN_BY = "person"


class NoSuchOffer(LookupError):
    """No offer is waiting for this step and model."""


def _cer(entry: dict[str, Any], policy: str) -> float:
    return float(entry["scores"][policy]["cer"])


def _range(cer: float, band: float) -> list[float]:
    return [round(cer - band, 6), round(cer + band, 6)]


def card_recorder(package: str | Path) -> Callable[[str, dict[str, Any]], None]:
    """Writes a score into a Kraken reader's record inside the project's package (ponytail: Kraken readers; a vision
    student's card takes the same score through `evaluation.card_path` when that step is built)."""
    from fichero_server.training.project_models import kraken_record

    def record(model: str, score: dict[str, Any]) -> None:
        path = kraken_record(package, model)
        with card_lock(path):
            import json

            body = json.loads(path.read_text(encoding="utf-8"))
            body["trained"]["score"] = score
            write_json_atomic(path, body)

    return record


def score_landed(model: str, reader: str, entry: dict[str, Any], *, base: str, base_entry: dict[str, Any], band: float,
                 policy: str, record: Callable[[str, dict[str, Any]], None]) -> dict[str, Any]:
    """The landed model's score beside its base's, both on the project's held-out pages, written on the card."""
    cer, base_cer = _cer(entry, policy), _cer(base_entry, policy)
    score = {"policy": policy, "reader": reader, "error_per_step": cer, "range": _range(cer, band),
             "base": {"model": base, "error_per_step": base_cer, "range": _range(base_cer, band)}}
    record(model, score)
    return score


def _offers_path(package: str | Path) -> Path:
    from fichero_server.recipes.project import FOLDER

    return Path(package) / FOLDER / OFFERS


def pending_offers(package: str | Path) -> list[dict[str, Any]]:
    """The offers still open: its step is in the recipe and does not read with the offered model. Taking one is the
    recipe changing, so an undone take is an open offer again, and an offer whose step left the recipe is not listed."""
    import yaml

    from fichero_server.recipes.project import read_project_setup

    path = _offers_path(package)
    if not path.is_file():
        return []
    recipe = read_project_setup(package).get("recipe") or {}
    reads_with = {s["id"]: s.get("model") for s in recipe.get("steps") or []}
    return [o for o in yaml.safe_load(path.read_text(encoding="utf-8")) or []
            if o["step"] in reads_with and reads_with[o["step"]] != {"trained": o["model"]}]


def write_offer(package: str | Path, *, step_id: str, trained: dict[str, Any], current: dict[str, Any], pages: int,
                band: float, policy: str, words: str) -> dict[str, Any]:
    """Write `trained` as an offered card for the step, with the A/B table against `current`; the recipe is not
    touched. Called once the gate said better (`evaluation.adopt_trained`). Offers no longer open are dropped."""
    from fichero_server.recipes.project import _write_yaml

    offer = {"step": step_id, "model": trained["model"], "words": words, "noise_band": band, "pages": pages,
             "policy": policy,
             "table": [{"model": current["model"], "role": "current", "error_per_step": current["cer"]},
                       {"model": trained["model"], "role": "trained", "error_per_step": trained["cer"]}]}
    with card_lock(_offers_path(package)):
        kept = [o for o in pending_offers(package) if (o["step"], o["model"]) != (step_id, trained["model"])]
        _write_yaml(_offers_path(package), [*kept, offer])
    return offer


def set_trained_on_step(db: Database, recipe: dict[str, Any], step: dict[str, Any], model: str, *, cer: float,
                        policy: str, because: str, by: str, ctx: ActionContext, from_cer: float | None = None) -> None:
    """The one writer of a trained reader on a recipe step: the step's model, and the project override that says who
    set it (`by`), its error and why, replacing the step's earlier project override; saved through
    `project.save_setup` (audited, undoable), and listed in the step's switch history with the model it replaced and both
    scores (`from_cer` is None where the replaced model was not measured)."""
    from fichero_server.actions.registry import registry
    from fichero_server.training import switches

    earlier = next((o for o in recipe.get("overrides") or [] if (o.get("step"), o.get("scope"), o.get("folder_id")) ==
                    (step["id"], "project", None)), None)
    replaced = step.get("model")
    recipe["overrides"] = [o for o in recipe.get("overrides") or []
                           if (o.get("step"), o.get("scope"), o.get("folder_id")) != (step["id"], "project", None)]
    recipe["overrides"].append({"step": step["id"], "scope": "project", "folder_id": None,
                                "model": {"trained": model}, "card": model, "runs_on": "this-mac", "cer": cer,
                                "policy": policy, "because": because, "by": by,
                                "at": datetime.now(timezone.utc).isoformat()})
    step["model"] = {"trained": model}
    registry.invoke(db, "project.save_setup", {"recipe": recipe}, ctx)
    switches.record_switch(Path(db.path).parent, step_id=step["id"], kind=switches.SWITCH, previous_model=replaced,
                           model=step["model"], previous_override=earlier, by=by, because=because, from_cer=from_cer,
                           to_cer=cer, policy=policy)


def take_offer(db: Database, *, step_id: str, model: str, ctx: ActionContext) -> dict[str, Any]:
    """The person takes the offer: the step's card becomes the trained model and the recipe's version goes up by one,
    saved with the caller's `ctx`. The offer is then no longer open (`pending_offers`)."""
    from fichero_server.recipes.project import read_project_setup

    library = Path(db.path).parent
    offer = next((o for o in pending_offers(library) if (o["step"], o["model"]) == (step_id, model)), None)
    if offer is None:
        raise NoSuchOffer(f"no offer of {model} is waiting for step {step_id}")
    recipe = read_project_setup(library)["recipe"]
    step = next(s for s in recipe["steps"] if s["id"] == step_id)
    recipe["version"] = int(recipe.get("version") or 1) + 1
    set_trained_on_step(db, recipe, step, model, cer=offer["table"][1]["error_per_step"], policy=offer["policy"],
                        because=f"offered after training on your corrections, taken by you: {offer['words']}",
                        by=TAKEN_BY, ctx=ctx, from_cer=offer["table"][0]["error_per_step"])
    return {"step": step_id, "model": model, "version": recipe["version"]}


def cycle_facts(node: dict[str, Any], *, offer: dict[str, Any] | None) -> dict[str, Any]:
    """The stage page's cycle, six facts from one answer: teacher, set, place, cost, score, the switch. A fact the card
    does not hold is None, never a guess."""
    return {"teacher": node.get("teacher"), "set": node.get("training_set"), "place": node.get("trained_where"),
            "cost": node.get("cost_usd"), "score": node.get("score"),
            "switch": "offered" if offer else "not offered"}


def cycle_section(db: Database, model: str) -> dict[str, Any] | None:
    """The stage page's cycle for one trained model: its six facts and the offer waiting for it, or None when this
    project did not train it."""
    from fichero_server.training import model_nodes

    node = model_nodes.model_node(db, model)
    if node is None:
        return None
    offer = next((o for o in pending_offers(Path(db.path).parent) if o["model"] == model), None)
    return {"model": model, "facts": cycle_facts(node, offer=offer), "offer": offer}
