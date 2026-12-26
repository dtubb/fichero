"""`kg.statement.relation-and-object-are-not-span-fragments` (#8579): a relation from a closed vocabulary, not a copied line."""

from __future__ import annotations

import asyncio

import pytest

from tests.integration._seedlib import seed

from fichero_server.db import db_manager
from fichero_server.knowledge.relations import relation_of, relation_rejection, relation_vocabulary
from fichero_server.llm import LLMConfig
from fichero_server.models import DocType, Document, FileType
from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity
from fichero_server.workflows.runtime import build_initial_state
from fichero_server.workflows.tools import extract_svo_only as svo

PAGE = "Matheo Roman pagó diez pesos a Lucio Perez por la casa de la calle real."


def test_the_vocabulary_is_data_and_holds_the_account_book_relations():
    vocabulary = relation_vocabulary()
    assert {"paid", "delivered", "signed", "owns"} <= set(vocabulary)
    assert relation_of("pagó", "paid") == "paid"
    assert relation_of("ſaiuo doctor et-eptimo colonella", "") is None
    assert relation_of("ſaiuo doctor", "not_in_the_list") is None


@pytest.mark.parametrize("verb,obj,fragment", [
    ("pagó diez", "diez pesos", "repeats"),
    ("recibió a la", "pesos", "function word"),
    ("dio y entregó por orden de", "pesos de plata", "relation"),
])
def test_a_span_that_is_not_a_relation_is_rejected_not_welded_into_the_object(verb, obj, fragment):
    reason = relation_rejection(verb, obj)
    assert reason and fragment in reason


def test_a_short_clean_relation_passes():
    assert relation_rejection("pagó", "diez pesos") is None


def _run(tmp_path, monkeypatch, claim):
    monkeypatch.setenv("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
    path = tmp_path / "relation.fichero"
    seed(path)
    db = db_manager.get_database(path)
    db.save(Document(id="pg-8579", name="p.txt", doc_type=DocType.file, file_type=FileType.text, page_content=PAGE))
    db.save(KnowledgeEntity(id="e-8579", canonical_name="Matheo Roman", entity_type=EntityType.person,
                            source_document_ids=["pg-8579"]))

    async def stub_model(page_text, llm_config, instructions, extraction_sem):
        return [{"subject": "Matheo Roman", "source_text": PAGE, **claim}]

    monkeypatch.setattr(svo, "_extract_page_claims", stub_model)
    state = build_initial_state({"selected_doc_ids": ["pg-8579"]}, library_path=str(path))
    result = asyncio.run(svo.extract_svo_only(
        {"documents": [{"id": "pg-8579"}], "entity_types": "people"}, state, LLMConfig(provider="mock", model="mock")))
    return db.query(KnowledgeClaim, source_document_id="pg-8579"), result["summary"]


def test_a_statement_with_a_vocabulary_relation_is_written_with_it(tmp_path, monkeypatch):
    claims, _ = _run(tmp_path, monkeypatch, {"verb": "pagó", "object": "diez pesos", "relation": "paid"})
    assert [c.predicate_canonical for c in claims] == ["paid"]
    assert claims[0].predicate_verb == "pagó"          # the page's words stay next to it


def test_a_verb_that_is_a_text_fragment_is_not_a_statement(tmp_path, monkeypatch):
    claims, summary = _run(tmp_path, monkeypatch, {"verb": "ſaiuo doctor et-eptimo colonella", "object": "diez pesos"})
    assert claims == []
    assert "relation" in summary["dropped_subjects"][0]["reason"]


def test_the_page_claim_schema_carries_the_relation_the_model_chose():
    """The model's `relation` label survives the structured answer: the field is on the page-claim schema."""
    from fichero_server.workflows.tools.extract_all import _PageClaimItem

    assert _PageClaimItem(subject="Matheo Roman", verb="pagó", relation="paid").model_dump()["relation"] == "paid"
