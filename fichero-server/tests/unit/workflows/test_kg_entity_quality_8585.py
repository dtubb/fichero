"""`kg.entity.names-are-names-not-sentences-or-bare-abbreviations` (#8585): a sentence or a bare abbreviation is flagged, not stored;
the names prompt handles ledger layouts."""

from __future__ import annotations

import asyncio

import pytest

from tests.integration._seedlib import seed

from fichero_server.db import db_manager
from fichero_server.knowledge.svo_quality import entity_name_rejection
from fichero_server.llm import LLMConfig
from fichero_server.models import DocType, Document, FileType
from fichero_server.models.knowledge import KnowledgeEntity
from fichero_server.workflows.runtime import build_initial_state
from fichero_server.workflows.tools import extract_entities_only as eo
from fichero_server.workflows.tools._entity_only_schema import _EntityOnly
from fichero_server.workflows.tools.extract_all import _EntitiesOnly, _build_entity_only_instructions

LEDGER = "Matheo Roman    75 pesos\nLucio Perez    12 pesos\nDn. Pedro Alva    3 pesos\nSr.\n"
SENTENCE = "Matheo Roman entregó los pesos a Lucio Perez en la villa de Valdoro"


@pytest.mark.parametrize("name,why", [
    (SENTENCE, "sentence"),
    ("Sr.", "abbreviation"),
    ("D.", "abbreviation"),
    ("Dn", "abbreviation"),
])
def test_a_sentence_or_a_bare_abbreviation_is_not_an_entity_name(name, why):
    reason = entity_name_rejection(name, "person")
    assert reason and why in reason


@pytest.mark.parametrize("name", ["Matheo Roman", "Dn. Pedro Alva", "Santa Maria de Valdoro", "李明", "Ana", "S. M. Real"])
def test_a_real_name_passes(name):
    assert entity_name_rejection(name, "person") is None


def test_the_names_prompt_handles_ledger_and_list_layouts():
    prompt = _build_entity_only_instructions("Spanish").lower()
    assert "one entry per line" in prompt and "amount" in prompt


def _run(tmp_path, monkeypatch, people):
    monkeypatch.setenv("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
    path = tmp_path / "names.fichero"
    seed(path)
    db = db_manager.get_database(path)
    db.save(Document(id="pg-8585", name="p.txt", doc_type=DocType.file, file_type=FileType.text, page_content=LEDGER))

    async def stub(**kwargs):
        return _EntitiesOnly(people=[_EntityOnly(name=n) for n in people], places=[], organizations=[], dates=[], events=[])

    monkeypatch.setattr(eo, "chat_structured_with_fallback", stub)
    state = build_initial_state({"selected_doc_ids": ["pg-8585"]}, library_path=str(path))
    result = asyncio.run(eo.extract_entities_only(
        {"documents": [{"id": "pg-8585"}]}, state, LLMConfig(provider="mock", model="mock")))
    return {e.canonical_name for e in db.query(KnowledgeEntity)}, result["summary"]


def test_ledger_names_are_stored_and_a_sentence_and_an_abbreviation_are_flagged_with_their_reason(tmp_path, monkeypatch):
    stored, summary = _run(tmp_path, monkeypatch, ["Matheo Roman", "Lucio Perez", "Dn. Pedro Alva", SENTENCE, "Sr."])
    assert {"Matheo Roman", "Lucio Perez", "Dn. Pedro Alva"} <= stored
    assert SENTENCE not in stored and "Sr." not in stored
    flagged = {f["name"]: f["reason"] for f in summary["flagged_names"]}
    assert "sentence" in flagged[SENTENCE] and "abbreviation" in flagged["Sr."]
