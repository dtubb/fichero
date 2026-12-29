"""What "test on your material" measured, kept per model for the project's language and script
(`source.try.test-on-your-material`, piece 3c, #2116).

One row per (model, languages, scripts, material) in the project folder, `recipe/measurements.yaml`; a newer run of the same
key replaces the older. `overlay` puts a matching row on a card as its measurement on the person's pages
(`cer_measured_here` and `measured`), which `assemble._rank_key` ranks before the coverage band: a measurement outranks it.
The row keeps the score (CER plus the script-sanity penalty), what made it up, the cost per page and seconds per page.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any, Iterable

from fichero_server.recipes.assemble import Answers, Card, Measurement

FILE = Path("recipe") / "measurements.yaml"


def _read(library: Path) -> list[dict[str, Any]]:
    path = Path(library) / FILE
    if not path.is_file():
        return []
    import yaml  # imported on first use: the app import does not load PyYAML

    rows = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    return [r for r in rows if isinstance(r, dict)]


def _key(row: dict[str, Any]) -> tuple:
    return (row["card"], tuple(sorted(row["languages"])), tuple(sorted(row["scripts"])), row.get("material"))


def record(library: Path, results: Iterable[Any], a: Answers, material: str, date: str) -> list[dict[str, Any]]:
    """Keep each result (a `material_test.Result`) as the model's measurement for the project's languages and scripts."""
    keep = {_key(r): r for r in _read(library)}
    for r in results:
        row = {"card": r.card_id, "languages": sorted(a.languages), "scripts": sorted(a.scripts), "material": material,
               "score": round(r.score, 6), "cer": round(r.cer, 6), "penalty": round(r.penalty, 6),
               "penalty_reason": r.penalty_reason, "pages": r.pages, "cost_per_page": round(r.cost_per_page, 6),
               "seconds_per_page": round(r.seconds_per_page, 3), "reference": r.reference, "date": date}
        keep[_key(row)] = row
    import yaml  # imported on first use: the app import does not load PyYAML

    path = Path(library) / FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump(list(keep.values()), sort_keys=True, allow_unicode=True), encoding="utf-8")
    tmp.replace(path)
    return list(keep.values())


def measurement_for(library: Path | None, card_id: str, a: Answers, material: str) -> dict[str, Any] | None:
    """The newest row for this model that covers all the project's languages and scripts, for its material (or none)."""
    if library is None:
        return None
    rows = [r for r in _read(library) if r["card"] == card_id and a.languages <= set(r["languages"])
            and a.scripts <= set(r["scripts"]) and r.get("material") in (None, material)]
    return max(rows, key=lambda r: str(r["date"])) if rows else None


def overlay(cards: list[Card], library: Path | None, a: Answers, material: str) -> list[Card]:
    """The cards with their measurement on the project's pages where one was recorded: it outranks the coverage band."""
    out = []
    for c in cards:
        row = measurement_for(library, c.id, a, material)
        if row is None:
            out.append(c)
            continue
        measured = tuple(Measurement(s, material, float(row["score"]), str(row["date"]), int(row["pages"])) for s in sorted(a.scripts))
        out.append(replace(c, cer_measured_here=float(row["score"]), measured=measured))
    return out
