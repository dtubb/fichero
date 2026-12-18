"""`kg.teach.teacher-names-must-stand-on-the-page` (#5545): a fake teacher returns names, two respelled: the
others are mentions, the two are unanchored, and "2 of 5 not on the page" is on the run."""
from __future__ import annotations

import pytest

from fichero_server.llm import LLMConfig
from fichero_server.models.knowledge import KnowledgeEntity
from fichero_server.workflows.tools.extract_all import _EntitiesOnly, _EntityOnly
from tests.unit.check.test_tie_text_to_lines import reader  # noqa: F401  (fixture)
from tests.unit.workflows.test_names_as_mentions import _entities, page  # noqa: F401  (fixture and helper)


@pytest.mark.asyncio
async def test_the_share_of_names_not_on_the_page_is_on_the_run(db, test_package, page, reader):  # noqa: F811
    people = [_EntityOnly(name=n, aliases=[]) for n in ("Pedro Ruiz", "Juan de Mena", "Pedro Rruiz", "Joan de Mena")]
    places = [_EntityOnly(name="Quibdó", aliases=[])]
    result = await _entities(test_package, page, LLMConfig(provider="openai", model="gpt-4o-mini"),
                             _EntitiesOnly(people=people, places=places))
    summary = result["summary"]
    assert summary["names_not_on_page"] == 2
    assert summary["names_not_on_page_said"] == "2 of 5 not on the page"
    unanchored = [e.canonical_name for e in db.query(KnowledgeEntity)
                  if all(s.source_char_start is None for s in e.source_supports)]
    assert sorted(unanchored) == ["Joan de Mena", "Pedro Rruiz"]
