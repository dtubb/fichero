"""Scores a method's proposed date and place against the written ones a person confirmed
(`record.measure.date-and-place-against-the-written`). Pure: takes rows, reads nothing.

A row carries the confirmed written year and place and the method's proposal for each. The caller hides the written
values from the method; this module only compares. Date: the absolute error in years, its median, and the shares
within 5 and within 25 years. Place: a path in the gazetteer, widest first; the written place's depth is the level,
and the proposal is right when its path up to that depth equals the written path. A missing proposal is counted as
unproposed and is not an error. Documents without a confirmed written value are not scored for that part.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import median

WITHIN_YEARS = (5, 25)


@dataclass(frozen=True)
class WrittenDocument:
    document_id: str
    written_year: int | None
    written_place: tuple[str, ...] | None
    proposed_year: int | None
    proposed_place: tuple[str, ...] | None


def _ratio(num: int, den: int) -> float | None:
    return num / den if den else None


def score_date_and_place(rows: list[WrittenDocument], method: str, version: str) -> dict:
    dated = [r for r in rows if r.written_year is not None]
    errors = [abs(r.proposed_year - r.written_year) for r in dated if r.proposed_year is not None]
    date = {
        "scored": len(errors), "unproposed": len(dated) - len(errors),
        "median_error_years": median(errors) if errors else None,
    }
    for n in WITHIN_YEARS:
        date[f"share_within_{n}"] = _ratio(sum(e <= n for e in errors), len(errors))

    placed = [r for r in rows if r.written_place]
    scored = [r for r in placed if r.proposed_place]
    by_level: dict[int, dict[str, int]] = {}
    right = 0
    for r in scored:
        depth = len(r.written_place)
        ok = tuple(r.proposed_place[:depth]) == tuple(r.written_place)
        cell = by_level.setdefault(depth, {"scored": 0, "right": 0})
        cell["scored"] += 1
        cell["right"] += ok
        right += ok
    place = {
        "scored": len(scored), "unproposed": len(placed) - len(scored),
        "share_right_at_level": _ratio(right, len(scored)), "by_level": by_level,
    }
    return {"method": method, "version": version, "date": date, "place": place}
