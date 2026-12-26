"""#8620: a dates-pass statement rests on the line its words are on."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from fichero_server.llm import LLMConfig
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.workflows.tools.extractors import _SECTION_SCHEMAS, _SECTIONS, _run_extractor
from tests.unit.check.test_tie_text_to_lines import _lines, _run, reader  # noqa: F401  (fixture)
from tests.unit.workflows.test_names_as_mentions import _ok, page  # noqa: F401  (fixture)


@pytest.mark.asyncio
async def test_a_dates_statement_rests_on_its_line(client, db, test_package, page, reader):  # noqa: F811
    """#8620: a dates-pass statement has its segment anchor set; "exact" is only reported with one."""
    _run(client, db, page)
    line = [row.id for row in _lines(db, page["kraken"].id)]
    section = next(s for s in _SECTIONS if s["name"] == "dates_extract")
    said = "firmó ante Juan de Mena."
    answer = _SECTION_SCHEMAS[section["schema_key"]](items=[{
        "date": "que el río", "date_normalized": "1560-04-10", "verb": "firmó", "object": "ante Juan de Mena",
        "source_text": said}])
    with patch("fichero_server.workflows.tools.extractors.chat_structured_with_fallback",
               new=AsyncMock(return_value=answer)):
        await _run_extractor(
            section,
            {"text": page["text"], "records": [{"doc_id": page["doc"].id, "text": page["text"]}]},
            {"library_path": str(test_package), "selected_doc_ids": [page["doc"].id], "task_id": "run-dates"},
            LLMConfig(provider="openai", model="gpt-4o-mini"),
        )

    (row,) = list(db.query(KnowledgeClaim, source_document_id=page["doc"].id))
    claim = _ok(client.get(f"/api/claims/{row.id}"))
    assert row.metadata.get("anchor_state") == "exact"
    assert claim["source_anchor"]["segment_id"] == line[2]
    assert row.source_char_start is not None and page["text"][row.source_char_start:row.source_char_end] == said

