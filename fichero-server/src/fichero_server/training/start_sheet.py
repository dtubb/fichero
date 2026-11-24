"""The start sheet: where a training run could go, with what it costs and how long it takes, before anything starts
(`compute.tune.start-sheet`, `compute.tune.start`, #5440).

One sheet for a recipe and a base model (`compute.tune.start`'s two parameters): this Mac, Hugging Face and the cluster,
each with its cost and time from `figures` (None where nothing was measured or listed: no guess), the set's size, and
whether the app's places allow it. `start` refuses a place the sheet shows refused. Nothing here reads a token, opens a
library or starts a Job.
"""
from __future__ import annotations

from typing import Any

from fichero_server.recipes import places

#: The three places a training step can run, in the order the sheet lists them: (place id, the person's word for it).
PLACES = (("this-mac", "this Mac"), ("huggingface", "Hugging Face"), ("acenet", "the cluster"))


class PlaceRefused(ValueError):
    """The place is not on the sheet, or the app's places do not allow it."""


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
