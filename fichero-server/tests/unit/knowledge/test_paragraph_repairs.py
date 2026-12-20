"""The paragraph's own repairs on statements that are already right (#7822 points 7, 8, 11, 12, 14, 15, 16).

spec: entities-things-and-places-1-picture-and-statements (`etp.para.the-renderers-own-repairs`)
"""
from __future__ import annotations

from fichero_server.knowledge.readable import render_entry_with_mentions
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

PAGE = "ent-page"


class _Db:
    def __init__(self, claims, name, aliases=(), metadata=None):
        self.claims = claims
        self.entity = KnowledgeEntity(id=PAGE, canonical_name=name, aliases=list(aliases), metadata=metadata or {})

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


def _claim(cid, subject, verb, obj, lang="es", start=None, end=None, precision="year", **extra) -> KnowledgeClaim:
    dated = {"time_start": start, "time_end": end or start, "time_precision": precision} if start else {}
    return KnowledgeClaim(
        id=cid, text=f"{subject} {verb} {obj}", svo_subject=subject, svo_verb=verb, svo_object=obj,
        subject_entity_id=PAGE, entity_ids=[PAGE], source_languages=[lang], source_document_id=cid, **dated, **extra)


def _texts(claims, name, **kw):
    return [s["text"] for s in render_entry_with_mentions(_Db(claims, name, **kw), PAGE)[0]]


NAME = "Inés Valcárcel"


def test_years_before_1000_are_kept():
    texts = _texts([
        _claim("c1", NAME, "compró", "una mina", start="875-01-01", end="875-12-31"),
        _claim("c2", NAME, "vendió", "una casa", lang="en", start="33-01-01", end="33-12-31"),
    ], NAME)
    assert texts[0].startswith("En 33,") or texts[0].startswith("In 33,")
    assert any(t.startswith("En 875,") for t in texts)


def test_years_before_1000_sort_before_later_years():
    texts = _texts([
        _claim("c1", NAME, "compró", "una mina", start="1200-01-01", end="1200-12-31"),
        _claim("c2", NAME, "vendió", "una casa", start="875-01-01", end="875-12-31"),
    ], NAME)
    assert [t[:8] for t in texts] == ["En 875, ", "En 1200,"]


def test_a_common_noun_name_opens_with_its_article_and_a_capital_when_gender_is_held():
    held = {"gender": {"value": "f", "basis": "set"}}
    texts = _texts([_claim("c1", "imagen del milagro", "sanó", "a un niño")], "imagen del milagro", metadata=held)
    assert texts == ["La imagen del milagro sanó a un niño."]
    texts = _texts([_claim("c1", "image of the miracle", "healed", "a child", lang="en")], "image of the miracle")
    assert texts == ["The image of the miracle healed a child."]


def test_a_common_noun_name_with_no_gender_held_gets_a_capital_and_no_guessed_article():
    texts = _texts([_claim("c1", "imagen del milagro", "sanó", "a un niño")], "imagen del milagro")
    assert texts == ["Imagen del milagro sanó a un niño."]


def test_a_common_noun_name_after_a_date_keeps_its_article_in_lower_case():
    texts = _texts([_claim("c1", "image of the miracle", "healed", "a child", lang="en", start="1736-01-01")],
                   "image of the miracle")
    assert texts == ["In 1736, the image of the miracle healed a child."]


def test_a_long_disambiguating_label_is_said_once():
    full = "Inés Valcárcel (la de Quito)"
    texts = _texts([_claim("c1", full, "witnessed", "a will", lang="en"), _claim("c2", full, "bought", "a mine", lang="en")], full)
    assert texts == [f"{full} witnessed a will.", "Inés Valcárcel bought a mine."]


def test_the_same_object_said_twice_is_joined_with_its_dates():
    texts = _texts([
        _claim("c1", NAME, "compró", "una mina", start="1724-01-01", end="1724-12-31"),
        _claim("c2", NAME, "compró", "una mina", start="1726-01-01", end="1726-12-31"),
    ], NAME)
    assert texts == [f"{NAME} compró una mina en 1724 y en 1726 (dos fuentes)."]
    texts = _texts([
        _claim("c1", "Ines", "bought", "a mine", lang="en", start="1724-01-01", end="1724-12-31"),
        _claim("c2", "Ines", "bought", "a mine", lang="en", start="1726-01-01", end="1726-12-31"),
    ], "Ines")
    assert texts == ["Ines bought a mine in 1724 and in 1726 (two sources)."]


def test_a_documents_date_is_said_as_of_never_as_the_date_of_the_event():
    texts = _texts([_claim("c1", "Ines", "owns", "a mine", lang="en", claim_recorded_at="1900-05-01")], "Ines")
    assert texts == ["As of 1900, Ines owns a mine."]


def test_a_statement_that_dates_the_thing_shows_the_dates_after_its_object():
    texts = _texts([_claim("c1", "The codex", "dated to", "the 9th century", lang="en", start="800-01-01", end="899-12-31")],
                   "The codex")
    assert texts == ["The codex dated to the 9th century (from 800 to 899)."]


def test_a_year_before_year_one_is_printed_with_its_era_and_sorts_first():
    texts = _texts([
        _claim("c1", NAME, "compró", "una mina", start="33-01-01", end="33-12-31"),
        _claim("c2", NAME, "vendió", "una casa", start="-43-01-01", end="-43-12-31"),
        _claim("c3", NAME, "heredó", "un campo", start="-500-01-01", end="-500-12-31"),
    ], NAME)
    assert [t.split(",")[0] for t in texts] == ["En 500 a. C.", "En 43 a. C.", "En 33"]
    english = _texts([_claim("c1", "Ines", "bought", "a mine", lang="en", start="-43-01-01", end="-43-12-31")], "Ines")
    assert english == ["In 43 BC, Ines bought a mine."]


def test_the_same_object_twice_keeps_the_source_script_in_arabic_and_greek():
    for name, verb, obj in (("إينيس", "اشترت", "منجما"), ("Ινές", "αγόρασε", "ένα ορυχείο")):
        texts = _texts([
            _claim("c1", name, verb, obj, lang="en", start="875-01-01", end="875-12-31"),
            _claim("c2", name, verb, obj, lang="en", start="1726-01-01", end="1726-12-31"),
        ], name)
        assert texts[0].startswith(f"{name} {verb} {obj} in 875 and in 1726")
