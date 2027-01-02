from __future__ import annotations

import pytest

from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.llm import LLMConfig
from fichero_server.models import DocType, Document
from fichero_server.workflows.tools import citations_extract as citations_module


@pytest.mark.asyncio
async def test_citations_prompt_override_replaces_the_default_instruction(monkeypatch):
    # A user-supplied `prompt` config value is what actually reaches the
    # model as the `system` instruction; an empty one falls back to
    # `_DEFAULT_PARSE_PROMPT` — same override-or-default contract as the
    # sibling extraction tools.
    seen_systems: list[str] = []

    class _Parsed:
        authors: list[str] = []
        year = ""
        title = ""
        journal_or_publisher = ""
        doi = ""
        url = ""

    async def _fake_parse(*, system, **kwargs):
        del kwargs
        seen_systems.append(system)
        return _Parsed()

    monkeypatch.setattr(
        citations_module, "chat_structured_with_fallback", _fake_parse
    )

    await citations_module.parse_bibliography_entry(
        "Doe, Jane. 1999. The Cited Work.", 1, LLMConfig(provider="openai", model="gpt-4o-mini")
    )
    await citations_module.parse_bibliography_entry(
        "Doe, Jane. 1999. The Cited Work.",
        1,
        LLMConfig(provider="openai", model="gpt-4o-mini"),
        prompt="Custom parse instruction",
    )

    assert seen_systems[0] == citations_module._DEFAULT_PARSE_PROMPT
    assert seen_systems[1] == "Custom parse instruction"


@pytest.mark.asyncio
async def test_citations_extract_dedupes_numeric_and_footnote_hits(db, monkeypatch):
    source = Document(name="Essay", doc_type=DocType.file)
    page = Document(
        name="Essay p1",
        doc_type=DocType.page,
        parent_id=source.id,
        sequence=1,
        page_content=(
            "This argument is discussed [1].\n"
            "1 Doe, Jane. 1999. The Cited Work.\n\n"
            "References\n"
            "[1] Doe, Jane. 1999. The Cited Work."
        ),
    )
    db.save(source)
    db.save(page)

    class _Parsed:
        def __init__(self):
            self.authors = ["Doe, Jane"]
            self.year = "1999"
            self.title = "The Cited Work"
            self.journal_or_publisher = ""
            self.doi = ""
            self.url = ""

    async def _fake_parse(*args, **kwargs):
        return _Parsed()

    monkeypatch.setattr(
        citations_module,
        "chat_structured_with_fallback",
        _fake_parse,
    )

    result = await citations_module.extract_citations_for_document(
        db,
        source,
        LLMConfig(provider="openai", model="gpt-4o-mini"),
    )

    assert len(result["claims"]) == 1
    claims = db.query(KnowledgeClaim, source_document_id=page.id)
    assert len(claims) == 1


@pytest.mark.asyncio
async def test_each_citation_link_keeps_its_citing_sentence_page_and_target(db, monkeypatch):
    """Behaviour: cite.graph.in-text-citation-keeps-its-sentence."""
    # #9390: a fixture article with three citation markers gives three links; each
    # link carries the sentence that holds its marker, the page it sits on, and
    # the resolved bibliography record of the work it names.
    source = Document(name="Essay", doc_type=DocType.file)
    page = Document(
        name="Essay p3",
        doc_type=DocType.page,
        parent_id=source.id,
        sequence=3,
        page_content=(
            "The rate rose to 3.5 per cent [1]. The data come from a survey [2]. "
            "Results disagree with the older view [3].\n\n"
            "References\n"
            "[1] Doe, Jane. 1999. Alpha Work. Journal One.\n"
            "[2] Roe, Sam. 2000. Beta Work. Journal Two.\n"
            "[3] Poe, Ann. 2001. Gamma Work. Journal Three."
        ),
    )
    db.save(source)
    db.save(page)

    titles = iter(["Alpha Work", "Beta Work", "Gamma Work"])
    authors = iter([["Doe, Jane"], ["Roe, Sam"], ["Poe, Ann"]])
    years = iter(["1999", "2000", "2001"])

    class _Parsed:
        def __init__(self):
            self.authors = next(authors)
            self.year = next(years)
            self.title = next(titles)
            self.journal_or_publisher = ""
            self.doi = ""
            self.url = ""

    async def _fake_parse(*args, **kwargs):
        return _Parsed()

    monkeypatch.setattr(citations_module, "chat_structured_with_fallback", _fake_parse)

    result = await citations_module.extract_citations_for_document(
        db,
        source,
        LLMConfig(provider="openai", model="gpt-4o-mini"),
    )

    assert len(result["claims"]) == 3
    claims = db.query(KnowledgeClaim, source_document_id=page.id)
    assert len(claims) == 3
    by_title = {c.metadata["citation_entry"]["title"]: c for c in claims}
    assert set(by_title) == {"Alpha Work", "Beta Work", "Gamma Work"}
    expected = {
        "Alpha Work": ("The rate rose to 3.5 per cent [1].", "1999"),
        "Beta Work": ("The data come from a survey [2].", "2000"),
        "Gamma Work": ("Results disagree with the older view [3].", "2001"),
    }
    for title, (sentence, year) in expected.items():
        claim = by_title[title]
        assert claim.source_page_label == "3"
        assert claim.metadata["inline_citation"]["sentence"] == sentence
        assert claim.metadata["citation_entry"]["year"] == year
