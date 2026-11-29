"""Runs of the paragraph: only neighbouring units join, four at most, each with its date and place (#6841).

spec: kg-paragraph-realisation (`kg.para.run-is-neighbours`, `kg.para.run-keeps-each-date`)
"""
from __future__ import annotations

from fichero_server.knowledge.readable import render_entry_with_mentions
from fichero_server.models.knowledge import EpistemicStatus, KnowledgeClaim, KnowledgeEntity

PAGE = "ent-ines"


class _Db:
    def __init__(self, claims):
        self.claims = claims
        self.entity = KnowledgeEntity(id=PAGE, canonical_name="Inés Valcárcel")

    def get(self, model, key):
        return self.entity

    def query_json_list_intersects(self, model, field, values):
        return list(self.claims)

    def query(self, model, **kw):
        return []

    def query_in(self, model, column, values):
        return []

    def entity_ids_by_canonical_name(self, names):
        return {}


def _claim(cid, verb, obj, year=None, doc="d1", **kw) -> KnowledgeClaim:
    dated = {"time_start": f"{year}-01-01", "time_end": f"{year}-12-31", "time_precision": "year"} if year else {}
    return KnowledgeClaim(
        id=cid, text=f"Inés Valcárcel {verb} {obj}", svo_subject="Inés Valcárcel", svo_verb=verb,
        svo_object=obj, subject_entity_id=PAGE, entity_ids=[PAGE], source_languages=["es"],
        source_document_id=doc, **{**dated, **kw})


def _read(claims):
    return render_entry_with_mentions(_Db(claims), PAGE)[0]


def test_only_neighbours_in_order_join():
    sentences = _read([
        _claim("c1", "presenció", "un testamento", 1741),
        _claim("c4", "presenció", "una boda", 1745),
        _claim("c2", "compró", "una mina", 1744),
        _claim("c3", "presenció", "una venta", 1744),
        _claim("c5", "presenció", "un bautizo", 1746),
    ])
    # the act of 1741 is not joined to those after the purchase of 1744; the three after it are neighbours
    assert [s["claim_ids"] for s in sentences] == [["c1"], ["c2"], ["c3", "c4", "c5"]]
    assert sentences[0]["text"] == "En 1741, Inés Valcárcel presenció un testamento."
    assert sentences[2]["text"] == (
        "Inés Valcárcel presenció una venta (en 1744), una boda (en 1745) y un bautizo (en 1746).")


def test_a_run_is_four_units_at_most():
    sentences = _read([_claim(f"c{n}", "presenció", f"el acto {n}", 1740 + n) for n in range(1, 7)])
    assert [s["claim_ids"] for s in sentences] == [["c1", "c2", "c3", "c4"], ["c5", "c6"]]
    # a statement two documents make is one unit of the four
    twice = _read([
        *[_claim(f"c{n}", "presenció", f"el acto {n}", 1740 + n) for n in range(1, 5)],
        _claim("c9", "presenció", "el acto 4", 1744, doc="d2"),
        _claim("c5", "presenció", "el acto 5", 1745),
    ])
    assert [sorted(s["claim_ids"]) for s in twice] == [["c1", "c2", "c3", "c4", "c9"], ["c5"]]


def test_one_statement_from_two_documents_is_one_unit_with_another_statement_between():
    sentences = _read([
        _claim("c1", "vendió", "una casa", 1702, time_start="1702-01-01"),
        _claim("c2", "compró", "una mina", 1702, time_start="1702-03-01"),
        _claim("c3", "vendió", "una casa", 1702, doc="d2", time_start="1702-06-01"),
    ])
    assert [s["claim_ids"] for s in sentences] == [["c1", "c3"], ["c2"]]
    assert [c["sources"] for c in sentences[0]["clauses"]] == [2]


def test_neighbours_of_another_doubt_do_not_join():
    unsure = {"epistemic_status": EpistemicStatus.tentative}
    sentences = _read([
        _claim("c1", "presenció", "un testamento", 1741),
        _claim("c2", "presenció", "una venta", 1742, **unsure),
        _claim("c3", "presenció", "una boda", 1743, **unsure),
        _claim("c4", "presenció", "un bautizo", 1744),
    ])
    assert [s["claim_ids"] for s in sentences] == [["c1"], ["c2", "c3"], ["c4"]]
    assert ["al parecer" in s["text"] for s in sentences] == [False, True, False]


def test_each_joined_object_keeps_its_date_and_place():
    sentence = _read([
        _claim("c1", "presenció", "un testamento", 1741, claim_location="Quito"),
        _claim("c2", "presenció", "una venta", 1743, claim_location="Lima",
               time_start="1743-05-09", time_end="1743-05-09", time_precision="day"),
    ])[0]
    text = sentence["text"]
    assert text == "Inés Valcárcel presenció un testamento en Quito (en 1741) y una venta en Lima (el 9 de mayo de 1743)."
    assert [(c["claim_ids"], text[c["start"]:c["end"]], c["date"]["text"], c["place"]["label"]) for c in sentence["clauses"]] == [
        (["c1"], "un testamento en Quito (en 1741)", "en 1741", "Quito"),
        (["c2"], "una venta en Lima (el 9 de mayo de 1743)", "el 9 de mayo de 1743", "Lima"),
    ]


def test_only_neighbours_join_on_the_route(client, db):
    with db.defer_embeddings():
        entity = KnowledgeEntity(canonical_name="Ana")
        db.save(entity)
        ids = []
        for verb, obj, year in (("presenció", "un testamento", 1741), ("compró", "una mina", 1744),
                                ("presenció", "una venta", 1745), ("presenció", "una boda", 1746)):
            row = KnowledgeClaim(
                text=f"Ana {verb} {obj}", svo_subject="Ana", svo_verb=verb, svo_object=obj,
                subject_entity_id=entity.id, entity_ids=[entity.id], source_languages=["es"], source_document_id="doc-1",
                time_start=f"{year}-01-01", time_end=f"{year}-12-31", time_precision="year")
            db.save(row)
            ids.append(row.id)
    body = client.get(f"/api/kg/entities/{entity.id}/readable").json()
    assert [s["claim_ids"] for s in body["sentences"]] == [[ids[0]], [ids[1]], [ids[2], ids[3]]]
    assert body["paragraph"] == (
        "En 1741, Ana presenció un testamento. En 1744, Ana compró una mina. "
        "Ana presenció una venta (en 1745) y una boda (en 1746).")


def test_a_statement_with_no_object_is_not_a_unit_of_its_own():
    sentences = _read([
        _claim("c1", "presenció", "un testamento", 1741),
        _claim("c2", "presenció", "una venta", 1742),
        _claim("c3", "presenció", "una boda", 1743),
        _claim("c4", "presenció", "un bautizo", 1744),
        _claim("c5", "presenció", ""),
    ])
    # four units and a statement folded into the first: one sentence, not a fifth unit
    assert len(sentences) == 1
    assert sorted(sentences[0]["claim_ids"]) == ["c1", "c2", "c3", "c4", "c5"]
