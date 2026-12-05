"""research.chat.a-citation-opens-its-passage: each "Document N" the model is given is a source carrying that N."""

import re

from fichero_server.models import Document
from fichero_server.models.knowledge import KnowledgeClaim

from tests.unit.api.test_chat_context_is_the_matched_passage import _FakeLLM, _hit


def test_chat_citations_map_to_sources(client, db, monkeypatch):
    page = Document(id="doc-cite", name="Diary day three", page_content="x" * 300 + "Gran Hotel Colon" + "y" * 300)
    db.save(page)
    db.save(
        KnowledgeClaim(
            id="claim-1",
            text="The party stayed at the Gran Hotel Colon.",
            source_document_id=page.id,
            entity_ids=[],
        )
    )
    monkeypatch.setattr(type(db), "search", lambda _self, **_kw: ([_hit(page.id, 300, 16)], 1, {}))
    fake_llm = _FakeLLM()
    monkeypatch.setattr(
        "fichero_server.api.routes.system.chat._get_langchain_llm", lambda *_a, **_k: fake_llm
    )

    r = client.post("/api/chat", json={"message": "Which hotel?", "provider": "openai", "model": "gpt-4o-mini"})

    assert r.status_code == 200
    prompt = fake_llm.messages[-1].content
    given = {int(n): name for n, name in re.findall(r"\[Document (\d+): ([^\]]*)\]", prompt)}
    sources = r.json()["sources"]
    assert len(given) == 2  # the page and its statement, in one numbering
    assert {s["label"] for s in sources} == set(given)
    page_source = next(s for s in sources if s["kind"] == "page")
    statement = next(s for s in sources if s["kind"] == "statement")
    assert given[page_source["label"]] == "Diary day three"
    assert page_source["document_id"] == page.id and page_source["char_start"] <= 300 < page_source["char_end"]
    assert statement["claim_id"] == "claim-1" and statement["document_id"] == page.id
    assert statement["label"] == 2
