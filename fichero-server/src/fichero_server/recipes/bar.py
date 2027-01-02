"""The bar of a project and the verdict of a yardstick measurement against it (`agent-setup.measure.bar`, #9642).

Fichero proposes a bar per kind (`PROPOSED`); a person's change is kept in `recipe/bar.json` with who made it. Every
measurement on the yardstick is judged part by part: met, not met, or not measured when the items are fewer than the
floor (`bakeoff.MIN_LINES` lines for reading, `samples.MIN_ITEMS` items for extraction, on `bakeoff.MIN_PAGES` pages)
or the part was not measured. The whole is met only when every part is met; a model never rates itself.

`store` takes the name of the person; the caller that reaches it from an agent door must refuse a run or an agent
(`assert_a_person`). No route or tool calls it yet.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fichero_server.core.atomic_json import write_json_atomic
from fichero_server.recipes.bakeoff import MIN_LINES, MIN_PAGES
from fichero_server.recipes.project import FOLDER
from fichero_server.recipes.samples import MIN_ITEMS
from fichero_server.training.evaluation import NOISE_MIN_PAGES

FILE = "bar.json"
#: The parts of each kind's proposed bar, each with its limit (`## The bar` of the setup spec).
PROPOSED: dict[str, dict[str, dict[str, float]]] = {
    "reading": {"cer": {"at_most": 0.02}, "invented_text": {"at_most": 0}, "figures_and_dates_wrong": {"at_most": 0}},
    "extraction": {"quotes_found": {"at_least": 1.0}, "invented_statements": {"at_most": 0},
                   "precision": {"at_least": 0.95}, "recall": {"at_least": 0.85},
                   "dates_complete": {"at_least": 1.0}, "joins_not_accepted": {"at_most": 0}},
}
FLOOR = {"reading": MIN_LINES, "extraction": MIN_ITEMS}


def _path(db: Any) -> Path:
    return Path(db.path).parent / FOLDER / FILE


def _kept(db: Any) -> dict[str, Any]:
    try:
        return json.loads(_path(db).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def _kind(kind: str) -> None:
    if kind not in PROPOSED:
        raise ValueError(f"There is no bar for the kind {kind!r}; the kinds are {', '.join(PROPOSED)}.")


def current(db: Any, kind: str) -> dict[str, Any]:
    """The bar in force: `{"limits", "set_by"}`, Fichero's proposal until a person changes it."""
    _kind(kind)
    kept = _kept(db).get(kind)
    return {"limits": kept["limits"], "set_by": kept["set_by"]} if kept else \
        {"limits": PROPOSED[kind], "set_by": "fichero"}


def store(db: Any, kind: str, limits: dict[str, dict[str, float]], *, person: str) -> dict[str, Any]:
    """Keep a person's change to some parts of the bar; the other parts stay as they are."""
    _kind(kind)
    if not person:
        raise ValueError("Only a person changes the bar: no person was named.")
    if unknown := sorted(set(limits) - set(PROPOSED[kind])):
        raise ValueError(f"The {kind} bar has no part {', '.join(unknown)}.")
    for part, limit in limits.items():
        if set(limit) != set(PROPOSED[kind][part]) or not all(isinstance(v, (int, float)) for v in limit.values()):
            raise ValueError(f"The part {part} takes one limit, {', '.join(PROPOSED[kind][part])}.")
    merged = {**current(db, kind)["limits"], **limits}
    kept = _kept(db)
    kept[kind] = {"limits": merged, "set_by": person}
    _path(db).parent.mkdir(parents=True, exist_ok=True)
    write_json_atomic(_path(db), kept)
    return current(db, kind)


def _part_verdict(limit: dict[str, float], figure: float) -> str:
    ok = figure <= limit["at_most"] if "at_most" in limit else figure >= limit["at_least"]
    return "met" if ok else "not met"


def judge(db: Any, kind: str, measured: dict[str, Any]) -> dict[str, Any]:
    """`measured`: `{"pages", "items", "parts": {part: figure}}`. Every part answers with its figure, limit and item
    count; the whole says met, not met or not measured, with a note on how many more items or how wide the figure is."""
    bar = current(db, kind)
    pages, items, figures = measured["pages"], measured["items"], measured.get("parts") or {}
    floor = FLOOR[kind]
    short = items < floor or pages < MIN_PAGES
    parts = [{"part": name, "figure": figures.get(name), "limit": limit, "items": items,
              "verdict": "not measured" if short or figures.get(name) is None else _part_verdict(limit, figures[name])}
             for name, limit in bar["limits"].items()]
    verdicts = {p["verdict"] for p in parts}
    verdict = "not measured" if "not measured" in verdicts else "not met" if "not met" in verdicts else "met"
    notes = []
    if short:
        notes.append(f"Not measured: {items} items on {pages} pages; needs {floor} on at least {MIN_PAGES}. "
                     f"Ask the person to check {max(0, floor - items)} more items"
                     f" ({max(1, MIN_PAGES - pages)} more pages if short of pages).")
    elif verdict == "not measured":
        notes.append("Not measured: " + ", ".join(p["part"] for p in parts if p["verdict"] == "not measured") + ".")
    if pages < NOISE_MIN_PAGES:
        notes.append(f"On {pages} pages the figure is wide (under {NOISE_MIN_PAGES}); read it as a rough guide.")
    return {"kind": kind, "verdict": verdict, "set_by": bar["set_by"], "pages": pages, "items": items,
            "parts": parts, "note": " ".join(notes)}
