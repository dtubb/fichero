"""research.chat.answers-from-the-passage: the model is given the passage that matched, not the page head."""

from fichero_server.db import SearchAnchor, SearchExcerpt, SearchResult
from fichero_server.models import Document


class _FakeLLM:
    def __init__(self):
        self.messages = []

    async def ainvoke(self, messages):
        self.messages = messages

        class _Response:
            content = "An answer."

        return _Response()


def _long_page() -> tuple[str, int]:
    head = "Opening remarks about the weather. " * 100  # 3,500 characters before the answer
    answer = "The hotel was the Gran Hotel Colon on the third day."
    return head + answer + " Closing words." * 40, len(head)


def _hit(doc_id: str, at: int, length: int) -> SearchResult:
    excerpt = SearchExcerpt(
        text="x",
        char_start=at,
        char_end=at + length,
        match_start=at,
        match_end=at + length,
        anchor=SearchAnchor(document_id=doc_id, char_start=at, char_end=at + length),
    )
    return SearchResult(
        document_id=doc_id, score=0.9, content_preview="x", metadata={}, transcript_excerpts=[excerpt]
    )


def test_chat_context_is_the_matched_passage(client, db, monkeypatch):
    text, at = _long_page()
    doc = Document(id="doc-long", name="Long diary page", page_content=text)
    db.save(doc)
    monkeypatch.setattr(type(db), "search", lambda _self, **_kw: ([_hit(doc.id, at, 20)], 1, {}))
    fake_llm = _FakeLLM()
    monkeypatch.setattr(
        "fichero_server.api.routes.system.chat._get_langchain_llm", lambda *_a, **_k: fake_llm
    )

    r = client.post("/api/chat", json={"message": "Which hotel?", "provider": "openai", "model": "gpt-4o-mini"})

    assert r.status_code == 200
    prompt = fake_llm.messages[-1].content
    assert "Gran Hotel Colon" in prompt
    assert prompt.count("Opening remarks") < 20  # a little either side, not the page head
    source = r.json()["sources"][0]
    assert "Gran Hotel Colon" in source["excerpt"]
    assert source["char_start"] <= at < source["char_end"]
