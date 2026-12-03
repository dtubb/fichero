"""The page name once, then an attested short name or a left-out subject (#6843).

spec: kg-paragraph-realisation (`kg.para.name-once`, `kg.para.short-name-is-attested`)
"""
from __future__ import annotations

from fichero_server.knowledge import readable
from fichero_server.knowledge.readable import render_entry_with_mentions
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

PAGE = "ent-ines"
FULL = "Inés Valcárcel Soto"


class _Db:
    def __init__(self, claims, aliases=(), taken=None):
        self.claims = claims
        self.entity = KnowledgeEntity(id=PAGE, canonical_name=FULL, aliases=list(aliases))
        self.taken = taken or {}

    def get(self, model, key):
        return self.entity

    def query_json_list_intersects(self, model, field, values):
        return list(self.claims)

    def query(self, model, **kw):
        return []

    def query_in(self, model, column, values):
        return []

    def entity_ids_by_canonical_name(self, names):
        return {n: self.taken[n] for n in names if n in self.taken}


def _claim(cid, verb, obj, lang="es", subject=FULL, subject_id=PAGE, year=None) -> KnowledgeClaim:
    dated = {"time_start": f"{year}-01-01", "time_end": f"{year}-12-31", "time_precision": "year"} if year else {}
    return KnowledgeClaim(
        id=cid, text=f"{subject} {verb} {obj}", svo_subject=subject, svo_verb=verb, svo_object=obj,
        subject_entity_id=subject_id, entity_ids=[PAGE, subject_id], source_languages=[lang],
        source_document_id=cid, **dated)


def _texts(claims, **kw):
    return [s["text"] for s in render_entry_with_mentions(_Db(claims, **kw), PAGE)[0]]


def test_the_full_name_is_given_once():
    texts = _texts([
        _claim("c1", "presenció", "un testamento"),
        _claim("c2", "compró", "una mina"),
        _claim("c3", "vendió", "una casa"),
    ])
    assert texts == [f"{FULL} presenció un testamento.", "Compró una mina.", "Vendió una casa."]


def test_a_language_that_keeps_its_subject_uses_the_short_name():
    texts = _texts([
        _claim("c1", "witnessed", "a will", lang="en"),
        _claim("c2", "bought", "a mine", lang="en"),
    ], aliases=["Inés Valcárcel"])
    assert texts == [f"{FULL} witnessed a will.", "Inés Valcárcel bought a mine."]


def test_the_next_sentence_after_another_subject_uses_the_short_name_never_a_dropped_subject():
    texts = _texts([
        _claim("c1", "presenció", "un testamento", year=1741),
        _claim("c2", "nombró", f"a {FULL}", subject="Pedro", subject_id="ent-pedro", year=1742),
        _claim("c3", "compró", "una mina", year=1743),
    ], aliases=["Inés Valcárcel"])
    assert texts == [
        f"En 1741, {FULL} presenció un testamento.",
        f"En 1742, Pedro nombró a {FULL}.",
        "En 1743, Inés Valcárcel compró una mina.",
    ]


def test_a_dropped_subject_is_not_said_when_the_sentence_holds_a_hedge():
    texts = _texts([
        _claim("c1", "presenció", "un testamento"),
        _claim("c2", "compró", "una mina"),
    ], aliases=["Inés Valcárcel"])
    assert texts[1] == "Compró una mina."
    # a statement of one source and little confidence keeps a name for the hedge to follow
    hedged = _claim("c3", "vendió", "una casa", year=1750)
    hedged.confidence, hedged.confidence_source = 0.2, "measured"
    texts = _texts([_claim("c1", "presenció", "un testamento", year=1741), hedged], aliases=["Inés Valcárcel"])
    assert texts[1].startswith("En 1750, Inés Valcárcel, al parecer, vendió")


def test_a_short_name_is_always_a_recorded_name():
    claims = [_claim("c1", "witnessed", "a will", lang="en"), _claim("c2", "bought", "a mine", lang="en")]
    # no recorded name: the full name, never a token of it
    assert _texts(claims)[1] == f"{FULL} bought a mine."
    # a one-word name, or one with a word that is not the name's, is not a short name
    assert _texts(claims, aliases=["Valcárcel", "Ines V."])[1] == f"{FULL} bought a mine."
    # the shortest recorded name made of the name's words
    assert _texts(claims, aliases=["Inés Soto Valcárcel", "Valcárcel Soto"])[1] == (
        "Valcárcel Soto bought a mine."
    )
    # a recorded name another entity holds is skipped
    assert _texts(claims, aliases=["Inés Valcárcel", "Valcárcel Soto"], taken={"Valcárcel Soto": ["ent-other"]})[1] == (
        "Inés Valcárcel bought a mine."
    )


def test_the_last_word_rule_is_gone():
    assert not hasattr(readable, "referring_expression")


def test_the_name_is_given_once_on_the_route(client, db):
    with db.defer_embeddings():
        entity = KnowledgeEntity(canonical_name=FULL, aliases=["Inés Valcárcel"])
        db.save(entity)
        for verb, obj in (("presenció", "un testamento"), ("compró", "una mina")):
            db.save(KnowledgeClaim(
                text=f"{FULL} {verb} {obj}", svo_subject=FULL, svo_verb=verb, svo_object=obj,
                subject_entity_id=entity.id, entity_ids=[entity.id], source_languages=["es"], source_document_id="doc-1"))
    body = client.get(f"/api/kg/entities/{entity.id}/readable").json()
    assert [s["text"] for s in body["sentences"]] == [f"{FULL} presenció un testamento.", "Compró una mina."]
