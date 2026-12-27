"""What each candidate carries for the project beyond its card: its coverage band and its measurement on the project's pages
(`designer.filter.coverage-band`, `source.try.test-on-your-material`). Kept out of the routes module, which is at its size baseline."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from fichero_server.recipes.assemble import Answers, Card


class CandidateMeasurement(BaseModel):
    """What "Test on these pages" measured for this model, for the project's language and script (`source.try.test-on-your-material`)."""

    score: float = Field(description="the model's score, lower is better: CER plus the script-sanity penalty (at most 1); it outranks the coverage band")
    cer: float = Field(description="the character error rate against the corrected reading, or against the two readers' reference")
    penalty: float = Field(description="the share of characters the script-sanity check flagged, added to the CER")
    penalty_reason: str = Field(description="what was flagged, in words; empty when nothing was")
    pages: int
    cost_per_page: float = Field(description="US$ a page cost in the test; 0 on this Mac")
    seconds_per_page: float
    reference: str = Field(description="corrected (against a person's corrected reading), consensus (two readers and a reviewer) or mixed")
    date: str


def apply(cards: list[Card], a: Answers, library_path: str | None, material: str | None) -> list[Card]:
    """Each card's band for the project, then a measurement on the project's pages, which outranks the band: before the filters and the rank read them."""
    from fichero_server.recipes.coverage_band import with_coverage  # lazy: off the app import (#8119)
    from fichero_server.recipes.material_measurements import overlay  # lazy: off the app import (#8119)

    return overlay(with_coverage(cards, a), Path(library_path) if library_path else None, a, material)


def fields(card: Card, library_path: str | None, a: Answers, material: str | None) -> dict[str, Any]:
    """The candidate's coverage and measurement fields as the route serves them."""
    from fichero_server.recipes.material_measurements import measurement_for  # lazy: off the app import (#8119)

    return {"measurement": measurement_of(measurement_for(Path(library_path) if library_path else None, card.id, a, material)), "coverage": card.coverage,
            "coverage_source": card.coverage_source, "coverage_words": card.coverage_words}


def measurement_of(row: Optional[dict[str, Any]]) -> Optional[CandidateMeasurement]:
    return None if row is None else CandidateMeasurement(
        score=row["score"], cer=row["cer"], penalty=row["penalty"], penalty_reason=row["penalty_reason"], pages=row["pages"],
        cost_per_page=row["cost_per_page"], seconds_per_page=row["seconds_per_page"], reference=row["reference"], date=str(row["date"]))


class EvidenceFields(BaseModel):
    """The fields a candidate carries for the project's languages and scripts (`designer.filter.coverage-band`, #4948; `source.try.test-on-your-material`)."""

    measurement: Optional[CandidateMeasurement] = Field(default=None, description="its measurement on the project's pages from Test on these pages, for the project's languages and scripts; null: not tested here; it outranks the coverage band")
    coverage: str = Field(default="unknown", description="its coverage band for the project's languages and scripts: covered, unknown or poor")
    coverage_source: str = Field(default="heuristic", description="where the band came from: loove (tokenizer coverage), character-set (a codec against the glyphs) or heuristic (unknown)")
    coverage_words: str = Field(default="", description="the band in one sentence, with its source")
