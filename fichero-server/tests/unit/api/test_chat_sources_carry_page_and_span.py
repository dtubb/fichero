"""kg.render.answer-cites-pages: a page source names its page number and span; a statement source has no page number."""

from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import KnowledgeClaim

from tests.unit.api.test_chat_context_is_the_matched_passage import _FakeLLM, _hit


def _ask(client, monkeypatch):
    monkeypatch.setattr(
        "fichero_server.api.routes.system.chat._get_langchain_llm", lambda *_a, **_k: _FakeLLM()
    )
    r = client.post("/api/chat", json={"message": "Which hotel?", "provider": "openai", "model": "gpt-4o-mini"})
    assert r.status_code == 200
    return r.json()["sources"]


def test_a_page_source_carries_its_page_number_and_span(client, db, monkeypatch):
    page = Document(
        id="doc-p3", name="Diary - Page 3", doc_type=DocType.page, sequence=3,
        page_content="x" * 300 + "Gran Hotel Colon" + "y" * 300,
    )
    db.save(page)
    db.save(KnowledgeClaim(id="claim-p3", text="They stayed at the Gran Hotel Colon.",
                           source_document_id=page.id, entity_ids=[]))
    monkeypatch.setattr(type(db), "search", lambda _self, **_kw: ([_hit(page.id, 300, 16)], 1, {}))

    sources = _ask(client, monkeypatch)

    page_source = next(s for s in sources if s["kind"] == "page")
    statement = next(s for s in sources if s["kind"] == "statement")
    assert page_source["page_number"] == 3
    assert page_source["char_start"] <= 300 < page_source["char_end"]
    assert statement["page_number"] is None and statement["claim_id"] == "claim-p3"


def test_a_source_that_is_not_a_page_has_no_page_number(client, db, monkeypatch):
    doc = Document(id="doc-file", name="Letter", page_content="x" * 300 + "Gran Hotel Colon" + "y" * 300)
    db.save(doc)
    monkeypatch.setattr(type(db), "search", lambda _self, **_kw: ([_hit(doc.id, 300, 16)], 1, {}))

    sources = _ask(client, monkeypatch)

    assert sources[0]["page_number"] is None
