from __future__ import annotations

from fichero_server.knowledge.cross_archive import ArchiveName, candidates


def _n(archive, rid, keys, **ctx):
    return ArchiveName(archive, rid, "Maria Lopez", frozenset(keys), **ctx)


def test_shared_context_pair_outranks_the_same_name_stranger():
    a = _n("A", "a1", ["sp:marialopez"], years={1650: "A p.2"}, places={"Lima": "A p.2"},
           roles={"notary": "A p.2"}, people={"Juan Diaz": "A p.3"})
    b = _n("B", "b1", ["sp:marialopez"], years={1652: "B f.9"}, places={"Lima": "B f.9"},
           roles={"notary": "B f.9"}, people={"Juan Diaz": "B f.9"})
    stranger = _n("B", "b2", ["sp:marialopez"], years={1790: "B f.40"}, places={"Quito": "B f.40"})
    out = candidates([a, b, stranger])
    assert [(c["a"], c["b"]) for c in out][0] == (("A", "a1"), ("B", "b1"))
    assert out[0]["score"] > out[1]["score"]
    kinds = {e["kind"] for e in out[0]["evidence"]}
    assert kinds == {"year", "place", "role", "person"}
    place = [e for e in out[0]["evidence"] if e["kind"] == "place"][0]
    assert (place["stretch_a"], place["stretch_b"]) == ("A p.2", "B f.9")


def test_only_names_sharing_a_block_key_across_archives_are_paired():
    a = _n("A", "a1", ["sp:x", "auth:7"])
    b = _n("B", "b1", ["auth:7"])
    c = _n("B", "b2", ["sp:y"])
    a2 = _n("A", "a2", ["auth:7"])
    out = candidates([a, b, c, a2])
    pairs = {frozenset([x["a"], x["b"]]) for x in out}
    assert pairs == {frozenset([("A", "a1"), ("B", "b1")]), frozenset([("A", "a2"), ("B", "b1")])}


def test_a_pair_in_two_blocks_is_listed_once():
    a = _n("A", "a1", ["sp:x", "auth:7"])
    b = _n("B", "b1", ["sp:x", "auth:7"])
    assert len(candidates([a, b])) == 1
