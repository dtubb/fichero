"""The trained model's cycle: a card with its score and its base's, a better model offered, the switch taken (#5240, #4947,
#5337, #5941; `compute.tune.model-comes-back-as-a-card`, `compute.tune.scored-against-your-own-pages`,
`compute.tune.not-default-until-chosen`, `compute.tune.adopted-by-the-recipe`, `compute.tune.loop-is-one-visible-cycle`).

A score is the error per step (the CER on the project's held-out pages) with its range (the project's noise band either
side). Landing writes no default. A model that beats the step's current card past the band is written as an offer beside
the recipe; the recipe's version moves only when `take_offer` is called, which is the person's act.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from fichero_server.core.atomic_json import card_lock, write_json_atomic

OFFERS = "offers.yaml"
FACTS = ("teacher", "set", "place", "cost", "score", "switch")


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
    import yaml

    path = _offers_path(package)
    return list(yaml.safe_load(path.read_text(encoding="utf-8")) or []) if path.is_file() else []


def _write_offers(package: str | Path, offers: list[dict[str, Any]]) -> None:
    from fichero_server.recipes.project import _write_yaml

    _write_yaml(_offers_path(package), offers)


def offer_for_step(package: str | Path, *, step_id: str, trained: dict[str, Any], current: dict[str, Any], pages: int,
                   band: float) -> dict[str, Any] | None:
    """Offer `trained` as a new card for the step when it beats `current` past the band (`training.gate`); None, and
    nothing written, when it does not. The recipe itself is not touched."""
    from fichero_server.training import gate

    verdict = gate.verdict(trained["cer"], current["cer"], band=band, pages=pages)
    if verdict["verdict"] != gate.BETTER:
        return None
    offer = {"step": step_id, "model": trained["model"], "words": verdict["words"], "noise_band": band, "pages": pages,
             "table": [{"model": current["model"], "role": "current", "error_per_step": current["cer"]},
                       {"model": trained["model"], "role": "trained", "error_per_step": trained["cer"]}]}
    with card_lock(_offers_path(package)):
        kept = [o for o in pending_offers(package) if (o["step"], o["model"]) != (step_id, trained["model"])]
        _write_offers(package, [*kept, offer])
    return offer


def take_offer(db: Any, *, step_id: str, model: str, ctx: Any) -> dict[str, Any]:
    """The person takes the offer: the step's card becomes the trained model and the recipe's version goes up by one,
    saved through `project.save_setup` with the caller's `ctx` (authorised, audited, undoable). The offer is spent."""
    from fichero_server.actions.registry import registry
    from fichero_server.recipes.project import read_project_setup

    library = Path(db.path).parent
    with card_lock(_offers_path(library)):
        offers = pending_offers(library)
        if not any((o["step"], o["model"]) == (step_id, model) for o in offers):
            raise NoSuchOffer(f"no offer of {model} is waiting for step {step_id}")
        recipe = read_project_setup(library)["recipe"]
        step = next((s for s in recipe["steps"] if s["id"] == step_id), None)
        if step is None:
            raise NoSuchOffer(f"step {step_id} is not in the recipe any more")
        step["model"] = {"trained": model}
        recipe["version"] = int(recipe.get("version") or 1) + 1
        registry.invoke(db, "project.save_setup", {"recipe": recipe}, ctx)
        _write_offers(library, [o for o in offers if (o["step"], o["model"]) != (step_id, model)])
    return {"step": step_id, "model": model, "version": recipe["version"]}


def cycle_facts(node: dict[str, Any], *, offer: dict[str, Any] | None) -> dict[str, Any]:
    """The stage page's cycle, six facts from one answer: teacher, set, place, cost, score, the switch. A fact the card
    does not hold is None, never a guess."""
    return {"teacher": node.get("teacher"), "set": node.get("training_set"), "place": node.get("trained_where"),
            "cost": node.get("cost_usd"), "score": node.get("score"),
            "switch": "offered" if offer else "not offered"}


def cycle_section(db: Any, model: str) -> dict[str, Any] | None:
    """The stage page's cycle for one trained model: its six facts and the offer waiting for it, or None when this
    project did not train it."""
    from fichero_server.training import model_nodes

    node = model_nodes.model_node(db, model)
    if node is None:
        return None
    offer = next((o for o in pending_offers(Path(db.path).parent) if o["model"] == model), None)
    return {"model": model, "facts": cycle_facts(node, offer=offer), "offer": offer}
