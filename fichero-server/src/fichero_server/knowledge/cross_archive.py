"""Cross-archive candidates (`record.link.blocked-then-scored-on-context`). Pure: takes rows, reads nothing.

Names from two archives are grouped into blocks by a shared key (spelling key, authority record id or
transliteration key); only names inside one block are paired, and only across archives, so the work is one pass per
block and never every pair. A pair is scored on shared context: years in common (within `YEAR_WINDOW`), places in
common, roles in common and co-occurring people in common. Each shared item is named in the pair's evidence with the
stretch it came from in each archive. The result is a list of proposals, best first; nothing is merged or written.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations

from fichero_server.training.calibration import band_of

YEAR_WINDOW = 5
UNMEASURED = "reading not yet measured"
WEIGHTS = {"year": 1.0, "place": 2.0, "role": 1.0, "person": 2.0}


@dataclass(frozen=True)
class ArchiveName:
    archive: str
    record_id: str
    name: str
    keys: frozenset[str]  # spelling, authority and transliteration keys, each prefixed by its kind
    years: dict[int, str] = field(default_factory=dict)  # year -> stretch it was read in
    places: dict[str, str] = field(default_factory=dict)
    roles: dict[str, str] = field(default_factory=dict)
    people: dict[str, str] = field(default_factory=dict)
    #: Calibrated probability of each word the name was read from (None: a word not read). None: the hand has no fit.
    words: tuple[float | None, ...] | None = None


def cap_by_reading(confidence: float, words: tuple[float | None, ...] | None) -> dict:
    """A name's or statement's confidence, never above the lowest calibrated probability of the words it rests on
    (`record.confidence.capped-by-the-reading`). A word not read caps it at 0. With no fit for the hand, or no words, the
    figure is returned as it is and marked `UNMEASURED`; nothing exempts it from a threshold."""
    if not words:
        return {"confidence": confidence, "reading": UNMEASURED}
    return {"confidence": min([confidence] + [0.0 if w is None else w for w in words]), "reading": "capped"}


def block(names: list[ArchiveName]) -> dict[str, list[ArchiveName]]:
    blocks: dict[str, list[ArchiveName]] = defaultdict(list)
    for n in names:
        for k in n.keys:
            blocks[k].append(n)
    return blocks


def _shared(a: dict, b: dict) -> list[tuple]:
    return [(v, a[v], b[v]) for v in a if v in b]


def _shared_years(a: ArchiveName, b: ArchiveName) -> list[tuple]:
    return [(ya, sa, b.years[yb]) for ya, sa in a.years.items() for yb in b.years if abs(ya - yb) <= YEAR_WINDOW]


def score_pair(a: ArchiveName, b: ArchiveName) -> dict:
    items = {"year": _shared_years(a, b), "place": _shared(a.places, b.places),
             "role": _shared(a.roles, b.roles), "person": _shared(a.people, b.people)}
    evidence = [{"kind": kind, "value": v, "stretch_a": sa, "stretch_b": sb}
                for kind, rows in items.items() for v, sa, sb in rows]
    score = sum(WEIGHTS[kind] * len(rows) for kind, rows in items.items())
    return {"a": (a.archive, a.record_id), "b": (b.archive, b.record_id), "score": score, "evidence": evidence}


def sure_enough(name: ArchiveName) -> bool:
    """False when a word the name was read from is in the unsure or not-read band. A hand with no fit (`words` None)
    cannot be judged and stays in."""
    return name.words is None or all(band_of(w) != "unsure" and w is not None for w in name.words)


def search_terms(names: list[ArchiveName]) -> list[str]:
    """The spellings that may seed a search (`record.confidence.unsure-readings-seed-nothing`), sorted."""
    return sorted({n.name for n in names if sure_enough(n)})


def proposals(names: list[ArchiveName]) -> dict:
    """The candidate list and how many names were left out because of their reading."""
    kept = [n for n in names if sure_enough(n)]
    return {"candidates": candidates(kept), "left_out": len(names) - len(kept)}


def candidates(names: list[ArchiveName]) -> list[dict]:
    names = [n for n in names if sure_enough(n)]
    seen: set[frozenset] = set()
    out = []
    for members in block(names).values():
        for a, b in combinations(members, 2):
            if a.archive == b.archive:
                continue
            pair = frozenset([(a.archive, a.record_id), (b.archive, b.record_id)])
            if pair in seen:
                continue
            seen.add(pair)
            out.append(score_pair(a, b))
    return sorted(out, key=lambda c: -c["score"])
