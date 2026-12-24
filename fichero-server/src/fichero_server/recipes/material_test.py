"""Test on your material, the engine's core (`source.try.test-on-your-material`, #2116, #8572).

Piece 3a: which candidates a run takes (the top N by the rules' rank, whose first slots are the measurement and then the
coverage band, `assemble._rank_key`) and the refusals that come before any paid call: a run with no cap, an estimate over
the cap, a paid model whose price is not listed unless the person accepted it, and Fable, Opus or Argon through OpenRouter.
Nothing here reads a page; the readers, the scoring and the stored measurement are separate pieces. The caller sets each
card's band first (`coverage_band.with_coverage`).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from fichero_server.recipes.assemble import Answers, Card, _refusal, rank_key

NEVER_FILE = Path(__file__).parent / "seed" / "openrouter-never.txt"


class NotTestable(ValueError):
    """A candidate that must not be sent: refused, in words, before any call."""


class OverCap(NotTestable):
    """The run has no cap, or its estimate passes the cap."""


@lru_cache(maxsize=1)
def _never_words() -> frozenset[str]:
    return frozenset(line.strip().lower() for line in NEVER_FILE.read_text(encoding="utf-8").splitlines()
                     if line.strip() and not line.startswith("#"))


def never_on_openrouter(model_id: str) -> bool:
    """Whether a model id holds one of the words the run never sends through OpenRouter (Fable, Opus, Argon)."""
    return bool(_never_words() & set(re.split(r"[/\-_.:]+", model_id.lower())))


def _through_openrouter(card: Card) -> bool:
    return card.runs_on == "cloud:openrouter" or (card.pin or {}).get("cloud") == "openrouter"


def paid(card: Card) -> bool:
    """A candidate that costs money to read with: anything not on this Mac."""
    return card.runs_on != "this-mac"


def pick_candidates(cards: Iterable[Card], a: Answers, job: str, n: int, material: str | None = None) -> list[Card]:
    """The top `n` cards that can do `job` for the project, in the rules' order (measurement, then coverage band)."""
    material = material or a.material
    kept = [c for c in cards
            if c.runs_here and not c.offered_only and job in c.jobs and _refusal(job, c, a, material) is None
            and not (_through_openrouter(c) and never_on_openrouter(str((c.pin or {}).get("model") or c.id)))]
    return sorted(kept, key=lambda c: rank_key(job, c, material, a))[:n]


@dataclass(frozen=True)
class Plan:
    candidates: tuple[Card, ...]
    pages: int
    cost_usd: float
    cap_usd: float


def plan_run(candidates: Iterable[Card], *, pages: int, cap_usd: float | None,
             accept_unpriced: Iterable[str] = ()) -> Plan:
    """The run's plan, or a refusal before any call: every run holds a cap; a paid model with no listed price is refused
    unless its card id is in `accept_unpriced` (`cloud.accept_unpriced`, which a Hugging Face model uses too); the estimate
    (cost per page, over the pages, for every candidate) must fit under the cap."""
    chosen = tuple(candidates)
    if cap_usd is None:
        raise OverCap("a run needs a spend cap: set one before testing models on your pages")
    accepted = set(accept_unpriced)
    for c in chosen:
        if _through_openrouter(c) and never_on_openrouter(str((c.pin or {}).get("model") or c.id)):
            raise NotTestable(f"{c.id} is never sent through OpenRouter")
        if paid(c) and c.cost_per_page <= 0 and c.id not in accepted:
            raise NotTestable(f"{c.id} has no listed price: accept it (cloud.accept_unpriced) to test it, or choose another")
    cost = round(sum(c.cost_per_page for c in chosen) * pages, 6)
    if cost > cap_usd:
        raise OverCap(f"testing would cost about ${cost:.2f}, over this run's cap of ${cap_usd:.2f}: nothing was sent")
    return Plan(chosen, pages, cost, cap_usd)
