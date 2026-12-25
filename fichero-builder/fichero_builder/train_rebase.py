"""local.train.areas-run-at-once (#8567): what a running train keeps when another area lands on its tip.

A landing that touches a step's file does not cancel the running train. It merges onto the new tip; on a clean merge the green
rungs the landed files do not reach stand, and only the reached rungs run again. A merge conflict or a red guard on the merge
restarts the train. Pure: the caller supplies each green rung's reach (the files it reads, by the reach the train computes)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Rung:
    name: str
    reach: frozenset  # the files this green rung read when it went green


@dataclass(frozen=True)
class Decision:
    restart: bool  # the train is cancelled and its steps board again on the new tip
    rerun: frozenset  # rung names that run again on the new tip
    keep: frozenset  # rung names whose green result stands
    why: str


def decide(rungs: Iterable[Rung], landed: Iterable[str], *, merge_conflict: bool = False, merge_red: bool = False) -> Decision:
    """A conflict or a red merge restarts every rung. Otherwise a rung is reached when a landed file is in its reach."""
    rungs = list(rungs)
    names = frozenset(r.name for r in rungs)
    if merge_conflict:
        return Decision(True, names, frozenset(), "a merge conflict on the new tip: the train restarts")
    if merge_red:
        return Decision(True, names, frozenset(), "a red guard on the merge: the train restarts")
    landed = frozenset(landed)
    rerun = frozenset(r.name for r in rungs if r.reach & landed)
    return Decision(False, rerun, names - rerun, f"{len(rerun)} rung(s) reached by the landing run again, {len(names - rerun)} kept")
