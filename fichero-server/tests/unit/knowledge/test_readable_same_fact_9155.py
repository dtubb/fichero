"""The readable paragraph says a fact once: claims stating the same fact, and a relation with its inverse, are one
sentence citing every claim; a raw predicate never leaks its underscore (#9155)."""
from __future__ import annotations

from fichero_server.knowledge.readable import render_entry_with_mentions
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

PAGE = "ent-ines"
OTHER = "ent-pedro"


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


def _claim(cid, subject, verb, obj, subject_id=PAGE, doc="d1", **kw):
    return KnowledgeClaim(
        id=cid, text=f"{subject} {verb} {obj}", svo_subject=subject, svo_verb=verb, svo_object=obj,
        subject_entity_id=subject_id, entity_ids=[PAGE], source_languages=["en"], source_document_id=doc, **kw)


def _read(claims):
    return render_entry_with_mentions(_Db(claims), PAGE)[0]


def _ids(sentences):
    return sorted(i for s in sentences for i in s["claim_ids"])


def test_two_claims_for_one_fact_from_two_sources_are_one_sentence_citing_both():
    sentences = _read([
        _claim("c1", "Inés Valcárcel", "awarded", "the silver medal", doc="d1"),
        _claim("c2", "Inés Valcárcel", "awarded", "the silver medal", doc="d2"),
    ])
    assert len(sentences) == 1 and _ids(sentences) == ["c1", "c2"]
    assert sentences[0]["text"].count("silver medal") == 1
    assert all(set(c["claim_ids"]) <= {"c1", "c2"} for c in sentences[0]["clauses"])
    assert {i for c in sentences[0]["clauses"] for i in c["claim_ids"]} == {"c1", "c2"}


def test_a_relation_and_its_inverse_are_one_statement_citing_both():
    sentences = _read([
        _claim("c1", "Inés Valcárcel", "child_of", "Pedro Valcárcel"),
        _claim("c2", "Pedro Valcárcel", "parent_of", "Inés Valcárcel", subject_id=OTHER),
    ])
    assert len(sentences) == 1 and _ids(sentences) == ["c1", "c2"]


def test_a_predicate_with_an_underscore_is_said_with_a_space():
    [sentence] = _read([_claim("c1", "Inés Valcárcel", "child_of", "Pedro Valcárcel")])
    assert "_" not in sentence["text"] and "child of" in sentence["text"]


def test_different_facts_stay_separate():
    sentences = _read([
        _claim("c1", "Inés Valcárcel", "awarded", "the silver medal"),
        _claim("c2", "Inés Valcárcel", "awarded", "the gold medal"),
    ])
    assert _ids(sentences) == ["c1", "c2"]
    assert "silver" in " ".join(s["text"] for s in sentences) and "gold" in " ".join(s["text"] for s in sentences)
