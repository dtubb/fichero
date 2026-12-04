"""Pairwise and B-cubed scores of a matcher's clusters against the report half of the check set
(`record.measure.pairs-and-clusters`). Pure: takes `CheckPair` rows and the matcher's clusters.

Pairwise: a proposed pair is a pair of entities in one proposed cluster. Precision is the share of proposed pairs a
person judged that were judged "same"; recall is the share of "same" pairs that were proposed. A proposed pair no one
judged counts in neither.
B-cubed: elements are the entities in the judged pairs of the cut. The true cluster of an element is its connected
component over the "same" pairs; the proposed cluster is the matcher's cluster cut down to the elements. Per element,
precision is |proposed ∩ true| / |proposed| and recall is |proposed ∩ true| / |true|; the figures are their means.
Within-archive and across-archive cuts are scored apart; an entity the matcher did not cluster is a cluster of one.
"""
from __future__ import annotations

from itertools import combinations

from fichero_server.knowledge.check_set import PAIR_ACROSS, PAIR_WITHIN, CheckPair

CUTS = (PAIR_WITHIN, PAIR_ACROSS)


def _ratio(num: int | float, den: int | float) -> float | None:
    return num / den if den else None


def _components(elements: set[str], same: list[tuple[str, str]]) -> dict[str, frozenset[str]]:
    parent = {e: e for e in elements}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in same:
        parent[find(a)] = find(b)
    groups: dict[str, set[str]] = {}
    for e in elements:
        groups.setdefault(find(e), set()).add(e)
    return {e: frozenset(groups[find(e)]) for e in elements}


def _score_cut(pairs: list[CheckPair], proposed_pairs: set[frozenset[str]], cluster_of: dict[str, frozenset[str]]) -> dict:
    same = {frozenset((p.left_entity_id, p.right_entity_id)) for p in pairs if p.truth == "same"}
    judged = {frozenset((p.left_entity_id, p.right_entity_id)) for p in pairs}
    hits = len(proposed_pairs & same)
    judged_proposed = len(proposed_pairs & judged)
    elements = {e for p in pairs for e in (p.left_entity_id, p.right_entity_id)}
    truth = _components(elements, [tuple(s) for s in same])
    b_p = b_r = 0.0
    for e in elements:
        mine = (cluster_of.get(e) or frozenset((e,))) & elements | {e}
        both = len(mine & truth[e])
        b_p += both / len(mine)
        b_r += both / len(truth[e])
    n = len(elements)
    return {
        "pairs": len(pairs), "elements": n,
        "pairwise_precision": _ratio(hits, judged_proposed), "pairwise_recall": _ratio(hits, len(same)),
        "bcubed_precision": _ratio(b_p, n), "bcubed_recall": _ratio(b_r, n),
    }


def score_pairs_and_clusters(report: list[CheckPair], clusters: list[set[str]], method: str, version: str) -> dict:
    """Figures of `method` at `version` on `report` (the report half of `split_check_set`), one block per cut."""
    cluster_of = {e: frozenset(c) for c in clusters for e in c}
    proposed = {frozenset(p) for c in clusters for p in combinations(sorted(c), 2)}
    archive: dict[str, str | None] = {}
    for p in report:
        archive[p.left_entity_id], archive[p.right_entity_id] = p.left_archive, p.right_archive

    def cut_of(pair: frozenset[str]) -> str | None:
        a, b = (archive.get(e) for e in pair)
        if a is None or b is None:
            return None
        return PAIR_ACROSS if a != b else PAIR_WITHIN

    out: dict = {"method": method, "version": version}
    for cut in CUTS:
        out[cut] = _score_cut(
            [p for p in report if p.kind == cut], {p for p in proposed if cut_of(p) == cut}, cluster_of
        )
    return out
