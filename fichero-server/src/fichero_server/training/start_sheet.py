"""The start sheet: where a training run could go, with what it costs and how long it takes, before anything starts
(`compute.tune.start-sheet`, `compute.tune.start`, #5440).

One sheet for a recipe and a base model (`compute.tune.start`'s two parameters): this Mac, Hugging Face and the cluster,
each with its cost and time from `figures` (`measured_figures`: what this project's newest finished training there took;
None where it never trained there: no guess), the set's size, and whether the app's places allow it. `start` refuses a place the sheet shows refused. Nothing here reads a token, opens a
library or starts a Job.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING, Any

from fichero_server.recipes import places

if TYPE_CHECKING:
    from fichero_server.db import Database

#: The three places a training step can run, in the order the sheet lists them: (place id, the person's word for it).
PLACES = (("this-mac", "this Mac"), ("huggingface", "Hugging Face"), ("acenet", "the cluster"))
#: A training job's place (`training.job`'s `yes.to`) -> the sheet's place. ponytail: a cluster set up under another id
#: and training on this Mac (its own job kind) have no figure yet; add them here when their rows record a place.
_JOB_PLACES = {"huggingface-jobs": "huggingface", "acenet": "acenet"}
#: How many of the latest finished training jobs are read for the figures.
_MOST_JOBS = 50


class PlaceRefused(ValueError):
    """The place is not on the sheet, or the app's places do not allow it."""


def measured_figures(db: Database) -> dict[str, dict[str, Any]]:
    """Each place's figures as this project's newest finished training job there took them: `minutes` from preparing the
    set to the model landed, and `cost_usd`, its running phase at the hardware's price by the hour (None where the place
    has no such price). A place with no finished training is absent."""
    from fichero_server.execution import jobs

    found: dict[str, dict[str, Any]] = {}
    for _subject, raw in jobs.finished_details(db, "train-a-model", _MOST_JOBS):  # `training.job.KIND`, newest first
        detail = json.loads(raw)
        place = _JOB_PLACES.get((detail.get("yes") or {}).get("to"))
        at = {h["phase"]: datetime.fromisoformat(h["at"]) for h in reversed(detail.get("history") or [])}
        if place is None or place in found or not {"preparing", "running", "fetching", "done"} <= set(at):
            continue
        price = detail.get("price_per_hour_usd")
        found[place] = {"minutes": round((at["done"] - at["preparing"]).total_seconds() / 60, 1),
                        "cost_usd": None if price is None
                        else round(price * (at["fetching"] - at["running"]).total_seconds() / 3600, 4)}
    return found


def build(*, recipe: str, base_model: str, pages: int, lines: int, figures: dict[str, dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for place, label in PLACES:
        figure = figures.get(place) or {}
        why = places.refusal(place)
        rows.append({"place": place, "label": label, "cost_usd": figure.get("cost_usd"), "minutes": figure.get("minutes"),
                     "allowed": why is None, "refusal": why})
    return {"recipe": recipe, "base_model": base_model, "set": {"pages": pages, "lines": lines}, "places": rows}


def start(sheet: dict[str, Any], *, place: str) -> dict[str, Any]:
    """The run's three choices (recipe, base model, place), or a refusal in words."""
    row = next((p for p in sheet["places"] if p["place"] == place), None)
    if row is None:
        raise PlaceRefused(f"{place} is not a place this run can go to ({', '.join(p['place'] for p in sheet['places'])})")
    if not row["allowed"]:
        raise PlaceRefused(row["refusal"])
    return {"recipe": sheet["recipe"], "base_model": sheet["base_model"], "place": place}


def step_answer(step: str) -> dict[str, Any]:
    """One recipe step's training answer (`distill.loop.one-answer-per-step`, #8125): `readiness` is "ready",
    "not-ready" (a pilot step with a piece not built, named in `refusal`) or "cannot-be-trained" (no contract);
    `score` is the measure that scores it and `method` how it trains. Nothing is measured or started here."""
    from fichero_server.recipes.jobs import student_contract

    contract = student_contract(step)
    if contract is None:
        return {"step": step, "readiness": "cannot-be-trained", "score": None, "method": None,
                "refusal": "no student is declared for this step yet; only Names and Modernize have one"}
    refusal = "; ".join(f"{piece}: {reason}" for piece, reason in contract.missing) or None
    return {"step": step, "readiness": "ready" if contract.available else "not-ready",
            "score": contract.metric, "method": contract.method, "refusal": refusal}

