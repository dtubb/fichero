"""A name-only statement is a mention, never a sentence (#8183).

spec: kg-paragraph-realisation
"""
from __future__ import annotations

from fichero_server.knowledge.readable import render_entry_with_mentions
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

PAGE = "ent-ines"


class _Db:
    def __init__(self, claims):
        self.claims = claims

    def get(self, model, key):
        return KnowledgeEntity(id=PAGE, canonical_name="Inés Valcárcel")

    def query_json_list_intersects(self, model, field, values):
        return list(self.claims)

    def query(self, model, **kw):
        return []

    def query_in(self, model, column, values):
        return []


def _bare(cid, doc):
    return KnowledgeClaim(
        id=cid, text="Inés Valcárcel", svo_subject="Inés Valcárcel", subject_entity_id=PAGE,
        entity_ids=[PAGE], source_languages=["es"], source_document_id=doc)


def test_name_only_claims_are_mentions_and_the_statement_stays_a_sentence():
    full = KnowledgeClaim(
        id="s1", text="Inés Valcárcel vendió un caballo", svo_subject="Inés Valcárcel", svo_verb="vendió",
        svo_object="un caballo", subject_entity_id=PAGE, entity_ids=[PAGE], source_languages=["es"])
    sentences, mentions = render_entry_with_mentions(_Db([_bare("n1", "d1"), full, _bare("n2", "d2")]), PAGE)
    assert [s["text"] for s in sentences] == ["Inés Valcárcel vendió un caballo."]
    assert {m["claim_id"] for m in mentions} == {"n1", "n2"}


def test_only_name_only_claims_give_no_sentence():
    sentences, mentions = render_entry_with_mentions(_Db([_bare("n1", "d1")]), PAGE)
    assert sentences == [] and len(mentions) == 1
