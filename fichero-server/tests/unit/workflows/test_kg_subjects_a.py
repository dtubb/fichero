"""`kg.statement.every-statement-has-a-subject-or-says-why` (#8578): a date is a field, never the content."""

from __future__ import annotations

from tests.integration._seedlib import seed

from fichero_server.db import db_manager
from fichero_server.models import DocType, Document, FileType
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.workflows.tools import extractors

PAGE = "Se entregaron setenta y cinco pesos a Matheo Roman el tres de abril de 1769."


def _library(tmp_path):
    path = tmp_path / "subjects.fichero"
    seed(path)
    db = db_manager.get_database(path)
    db.save(Document(id="pg-8578", name="p.txt", doc_type=DocType.file, file_type=FileType.text, page_content=PAGE))
    return db


def _section(name):
    return next(s for s in extractors._SECTIONS if s["name"] == name)


def test_a_dated_line_with_no_actor_is_a_dated_row_not_a_statement(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
    db = _library(tmp_path)
    extractors._write_kg_rows(
        db, _section("dates_extract"),
        [{"date": "el tres de abril de 1769", "date_normalized": "1769-04-03",
          "verb": "se entregaron", "object": "setenta y cinco pesos",
          "source_text": "Se entregaron setenta y cinco pesos a Matheo Roman el tres de abril de 1769"}],
        "pg-8578", page_label="1", source_excerpt=PAGE, grounding_text=PAGE,
    )
    rows = db.query(KnowledgeClaim, source_document_id="pg-8578")
    assert len(rows) == 1
    row = rows[0]
    assert row.time_start == "1769-04-03"
    assert not row.text.startswith("1769-04-03")
    assert row.svo_verb is None and row.svo_object is None and row.predicate_verb is None
    assert row.text == "el tres de abril de 1769"


def test_no_statement_is_written_without_a_subject(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
    db = _library(tmp_path)
    extractors._write_kg_rows(
        db, _section("people_extract"),
        [{"name": "", "verb": "recibió", "object": "setenta y cinco pesos", "source_text": PAGE[:40]}],
        "pg-8578", page_label="1", source_excerpt=PAGE, grounding_text=PAGE,
    )
    claims = db.query(KnowledgeClaim, source_document_id="pg-8578")
    assert [c for c in claims if not (c.svo_subject or "").strip() and c.svo_verb] == []


def test_a_statement_whose_subject_is_not_a_page_entity_is_counted_not_silent(tmp_path, monkeypatch):
    import asyncio

    from fichero_server.llm import LLMConfig
    from fichero_server.models.knowledge import EntityType, KnowledgeEntity
    from fichero_server.workflows.runtime import build_initial_state
    from fichero_server.workflows.tools import extract_svo_only as svo

    monkeypatch.setenv("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
    path = tmp_path / "dropped.fichero"
    seed(path)
    db = db_manager.get_database(path)
    db.save(Document(id="pg-8578", name="p.txt", doc_type=DocType.file, file_type=FileType.text, page_content=PAGE))
    db.save(KnowledgeEntity(id="e-8578", canonical_name="Matheo Roman", entity_type=EntityType.person,
                            source_document_ids=["pg-8578"]))

    async def fake_page_claims(page_text, llm_config, instructions, extraction_sem):
        return [{"subject": "Persona Inventada", "verb": "recibió", "object": "pesos", "source_text": PAGE}]

    monkeypatch.setattr(svo, "_extract_page_claims", fake_page_claims)
    state = build_initial_state({"selected_doc_ids": ["pg-8578"]}, library_path=str(path))
    result = asyncio.run(svo.extract_svo_only(
        {"documents": [{"id": "pg-8578"}], "entity_types": "people"}, state, LLMConfig(provider="mock", model="mock")))
    dropped = result["summary"]["dropped_subjects"]
    assert [d["subject"] for d in dropped] == ["Persona Inventada"]
    assert dropped[0]["reason"]
    assert sum(result["summary"]["dropped_subjects_per_page"].values()) == 1
