from __future__ import annotations

from fichero_server.knowledge.cross_archive import ArchiveName, candidates, proposals, search_terms


def _n(archive, rid, name, words):
    return ArchiveName(archive, rid, name, frozenset(["sp:x"]), words=words)


def test_names_read_from_unsure_or_unread_words_are_left_out_and_counted():
    a = _n("A", "a1", "Maria Lopez", (0.99, 0.96))
    sure = _n("B", "b1", "Maria Lopez", (0.97, 0.85))
    unsure = _n("B", "b2", "Maria Lopes", (0.97, 0.79))
    unread = _n("B", "b3", "Maria L", (0.97, None))
    out = proposals([a, sure, unsure, unread])
    assert [(c["a"], c["b"]) for c in out["candidates"]] == [(("A", "a1"), ("B", "b1"))]
    assert out["left_out"] == 2
    assert candidates([a, sure, unsure, unread]) == out["candidates"]


def test_a_hand_with_no_fit_is_not_left_out():
    a = _n("A", "a1", "Maria Lopez", None)
    b = _n("B", "b1", "Maria Lopez", None)
    out = proposals([a, b])
    assert len(out["candidates"]) == 1 and out["left_out"] == 0


def test_unsure_names_seed_no_search_term():
    a = _n("A", "a1", "Maria Lopez", (0.99,))
    b = _n("A", "a2", "Maria Lopes", (0.5,))
    c = _n("A", "a3", "Juan Diaz", None)
    assert search_terms([a, b, c]) == ["Juan Diaz", "Maria Lopez"]
