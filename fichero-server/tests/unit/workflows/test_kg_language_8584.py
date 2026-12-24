"""`kg.statement.source-language` (#8584): a statement is in the page's language, never a translation stored as the source."""

from __future__ import annotations

import asyncio

import pytest

from tests.integration._seedlib import seed

from fichero_server.db import db_manager
from fichero_server.llm import LLMConfig
from fichero_server.models import DocType, Document, FileType
from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity
from fichero_server.workflows.runtime import build_initial_state
from fichero_server.workflows.tools import extract_svo_only as svo
from fichero_server.workflows.tools.extract_all import _build_page_claim_instructions

LATIN = "Ego Marcus Tullius testamentum scripsi et filio meo Lucio domum reliqui in Roma."
ITALIAN = "Io Marco Tullio ho scritto il testamento e ho lasciato la casa a mio figlio Lucio."


def test_the_prompt_carries_the_pages_language_and_script():
    text = _build_page_claim_instructions("Latin", {}, None, source_language="Latin", source_script="Latin script")
    assert "The page is written in Latin (script: Latin script)." in text
    assert "never in another language" in text
    assert "written in" not in _build_page_claim_instructions("Latin", {}, None)


@pytest.mark.parametrize("page,language", [(LATIN, "Latin"), (ITALIAN, "Italian")])
def test_a_translated_statement_is_flagged_not_stored(tmp_path, monkeypatch, page, language):
    monkeypatch.setenv("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
    path = tmp_path / "lang.fichero"
    seed(path)
    db = db_manager.get_database(path)
    db.save(Document(id="pg-8584", name="p.txt", doc_type=DocType.file, file_type=FileType.text, page_content=page,
                     metadata={"language": language}))
    db.save(KnowledgeEntity(id="e-8584", canonical_name="Marcus Tullius" if page is LATIN else "Marco Tullio",
                            entity_type=EntityType.person, source_document_ids=["pg-8584"]))
    seen: list[str] = []

    async def stub_model(page_text, llm_config, instructions, extraction_sem):
        seen.append(instructions)
        subject = "Marcus Tullius" if page is LATIN else "Marco Tullio"
        return [{"subject": subject, "verb": "firmó", "object": "la escritura", "source_text": page}]

    monkeypatch.setattr(svo, "_extract_page_claims", stub_model)
    state = build_initial_state({"selected_doc_ids": ["pg-8584"]}, library_path=str(path))
    result = asyncio.run(svo.extract_svo_only(
        {"documents": [{"id": "pg-8584"}], "entity_types": "people"}, state, LLMConfig(provider="mock", model="mock")))
    assert language in seen[0]
    assert db.query(KnowledgeClaim, source_document_id="pg-8584") == []
    flagged = result["summary"]["dropped_subjects"]
    assert len(flagged) == 1 and "not on the page" in flagged[0]["reason"]
