from __future__ import annotations

from fichero_server.knowledge.check_set import PAIR_ACROSS, PAIR_WITHIN, CheckPair
from fichero_server.knowledge.pairs_and_clusters import score_pairs_and_clusters


def _pair(a, b, truth, kind=PAIR_WITHIN, la="A", ra="A"):
    return CheckPair(kind=kind, left_entity_id=a, right_entity_id=b, truth=truth, decided_by="person",
                     decided_at=None, left_archive=la, right_archive=ra, source="t", source_id=f"{a}{b}")


def _report():
    return [
        _pair("a", "b", "same"), _pair("b", "c", "same"), _pair("a", "d", "different"), _pair("c", "d", "different"),
        _pair("x", "y", "same", PAIR_ACROSS, "A", "B"), _pair("x", "z", "different", PAIR_ACROSS, "A", "B"),
    ]


def test_exact_clusters_score_one():
    r = score_pairs_and_clusters(_report(), [{"a", "b", "c"}, {"d"}, {"x", "y"}, {"z"}], "m", "1")
    for cut in (PAIR_WITHIN, PAIR_ACROSS):
        assert (r[cut]["pairwise_precision"], r[cut]["pairwise_recall"]) == (1.0, 1.0)
        assert (r[cut]["bcubed_precision"], r[cut]["bcubed_recall"]) == (1.0, 1.0)
    assert (r["method"], r["version"]) == ("m", "1")


def test_one_giant_cluster_high_pairwise_recall_low_bcubed_precision():
    r = score_pairs_and_clusters(_report(), [{"a", "b", "c", "d", "x", "y", "z"}], "m", "1")
    w = r[PAIR_WITHIN]
    assert w["pairwise_recall"] == 1.0
    assert w["pairwise_precision"] == 0.5  # 2 of the 4 judged pairs are same
    assert w["bcubed_recall"] == 1.0
    assert w["bcubed_precision"] < 0.7  # d's true cluster is {d}: 1/4; a,b,c: 3/4
    assert w["bcubed_precision"] == (3 * 0.75 + 0.25) / 4


def test_cuts_are_scored_apart_and_missing_proposals_lose_recall():
    r = score_pairs_and_clusters(_report(), [{"a", "b", "c"}], "m", "1")
    assert r[PAIR_WITHIN]["pairwise_recall"] == 1.0
    assert r[PAIR_ACROSS]["pairwise_recall"] == 0.0
    assert r[PAIR_ACROSS]["pairwise_precision"] is None  # nothing proposed across
