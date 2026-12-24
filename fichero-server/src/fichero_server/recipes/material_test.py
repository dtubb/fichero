"""Test on your material, the engine's core (`source.try.test-on-your-material`, #2116, #8572).

Piece 3a: which candidates a run takes (the top N by the rules' rank, whose first slots are the measurement and then the
coverage band, `assemble._rank_key`) and the refusals that come before any paid call: a run with no cap, an estimate over
the cap, a paid model whose price is not listed unless the person accepted it, and Fable, Opus or Argon through OpenRouter.
Nothing here reads a page; the readers, the scoring and the stored measurement are separate pieces. The caller sets each
card's band first (`coverage_band.with_coverage`).
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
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
             accept_unpriced: Iterable[str] = (), also: Iterable[Card] = ()) -> Plan:
    """The run's plan, or a refusal before any call: every run holds a cap; a paid model with no listed price is refused
    unless its card id is in `accept_unpriced` (`cloud.accept_unpriced`, which a Hugging Face model uses too); the estimate
    (cost per page, over the pages, for every candidate and for `also`, the reference readers and the reviewer, each priced as
    if it read every page) must fit under the cap."""
    chosen = tuple(candidates)
    extra = tuple(also)
    if cap_usd is None:
        raise OverCap("a run needs a spend cap: set one before testing models on your pages")
    accepted = set(accept_unpriced)
    for c in (*chosen, *extra):
        if _through_openrouter(c) and never_on_openrouter(str((c.pin or {}).get("model") or c.id)):
            raise NotTestable(f"{c.id} is never sent through OpenRouter")
        if paid(c) and c.cost_per_page <= 0 and c.id not in accepted:
            raise NotTestable(f"{c.id} has no listed price: accept it (cloud.accept_unpriced) to test it, or choose another")
    cost = round(sum(c.cost_per_page for c in (*chosen, *extra)) * pages, 6)
    if cost > cap_usd:
        raise OverCap(f"testing would cost about ${cost:.2f}, over this run's cap of ${cap_usd:.2f}: nothing was sent")
    return Plan(chosen, pages, cost, cap_usd)


# --- Piece 3b: read, score, penalise ---------------------------------------------------------------


@dataclass(frozen=True)
class Reading:
    """What reading one page with one model returned: its lines, what the call cost and how long it took."""
    lines: list[str]
    cost_usd: float = 0.0
    seconds: float = 0.0


#: (card, page id) -> Reading; the real ones are the HF Jobs and OpenRouter readers, tests pass their own.
Read = Callable[[Card, str], Reading]
#: (reviewer, page id, line index, first reader's line, second reader's line) -> the line the reviewer chooses.
Review = Callable[[Card, str, int, str, str], str]


@dataclass(frozen=True)
class Result:
    card_id: str
    cer: float
    penalty: float
    penalty_reason: str
    score: float                 # cer plus the script-sanity penalty, at most 1: lower is better
    pages: int
    cost_per_page: float
    seconds_per_page: float
    reference: str               # corrected | consensus | mixed
    lines: dict[str, list[str]] = field(default_factory=dict)   # what the model read, as read: never corrected
    flags: dict[str, int] = field(default_factory=dict)


def make_reference(first: Card, second: Card, reviewer: Card, pages: Iterable[str], read: Read,
                   review: Review) -> dict[str, list[str]]:
    """The reference for pages with no corrected reading: two readers read each page, and the reviewer is asked only for the
    lines they disagree on."""
    out: dict[str, list[str]] = {}
    for page in pages:
        a, b = read(first, page).lines, read(second, page).lines
        lines = []
        for i in range(max(len(a), len(b))):
            x, y = (a[i] if i < len(a) else ""), (b[i] if i < len(b) else "")
            lines.append(x if x == y else review(reviewer, page, i, x, y))
        out[page] = lines
    return out


def run_test(plan: Plan, pages: list[str], read: Read, *, truth: dict[str, list[str]] | None = None,
             references: tuple[Card, Card, Card] | None = None, review: Review | None = None,
             scripts: Iterable[str] = (), pua: Iterable[str] = ()) -> list[Result]:
    """Read `pages` with each of the plan's candidates and score them, best first (lowest score, then card id). A page with a
    corrected reading in `truth` is scored against it by CER; the others against the two-readers-and-a-reviewer reference
    (`references` = first, second, reviewer; `review` picks a line). A missing line counts as unread, an extra one as inserted."""
    from fichero_server.recipes import script_sanity as ss
    from fichero_server.training.one_trainer import character_error_rate

    truth = truth or {}
    missing = [p for p in pages if p not in truth]
    if missing and (references is None or review is None):
        raise NotTestable(f"{len(missing)} of the pages have no corrected reading, and no reference readers were given")
    consensus = make_reference(*references, missing, read, review) if missing else {}
    reference = {p: truth.get(p) or consensus[p] for p in pages}
    kind = "corrected" if not missing else "consensus" if len(missing) == len(pages) else "mixed"
    results = []
    for card in plan.candidates:
        pairs: list[tuple[str, str]] = []
        cost = seconds = 0.0
        lines: dict[str, list[str]] = {}
        reports = []
        for page in pages:
            got = read(card, page)
            cost, seconds = cost + got.cost_usd, seconds + got.seconds
            lines[page] = list(got.lines)
            want = reference[page]
            pairs += [(want[i] if i < len(want) else "", got.lines[i] if i < len(got.lines) else "")
                      for i in range(max(len(want), len(got.lines)))]
            reports.append(ss.check_page(got.lines, scripts, pua))
        pen = ss.penalty(reports)
        cer = character_error_rate(pairs)
        n = len(pages) or 1
        results.append(Result(card.id, cer, pen.share, pen.reason, min(1.0, cer + pen.share), len(pages), cost / n, seconds / n,
                              kind, lines, pen.counts))
    return sorted(results, key=lambda r: (r.score, r.card_id))
