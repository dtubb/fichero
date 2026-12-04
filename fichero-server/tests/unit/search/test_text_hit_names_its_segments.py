"""A text hit names the segments whose reading holds the match (#7203, `search.open.hit-segments-typed`).

Through POST /api/search: the page's text carries the word; two of its three lines read it, one does not."""

from __future__ import annotations

from tests.unit.api.test_where_the_readers_disagree_5665 import _lines, _page, _read


def _search(client, query: str, **extra) -> list[dict]:
    response = client.post("/api/search", json={"query": query, "min_score": 0.0, "search_type": "fulltext", **extra})
    assert response.status_code == 200, response.text
    return response.json()["results"]


def _page_with_lines(db):
    page, pass_row = _page(db)
    lines = _lines(db, page, pass_row, 3)
    texts = ["Yten dixo el testigo", "que no sabe nada", "otro testigo juro"]
    for line, text in zip(lines, texts, strict=True):
        _read(db, page, line, text)
    page.page_content = "\n".join(texts)
    db.save(page)
    return page, lines


def test_a_text_hit_lists_the_segments_that_read_the_match(client, db):
    page, lines = _page_with_lines(db)
    [hit] = [r for r in _search(client, "testigo") if r["document_id"] == page.id]
    assert hit["segment_ids"] == [lines[0].id, lines[2].id]


def test_a_text_hit_with_no_reading_has_an_empty_list(client, db):
    from fichero_server.models import Document

    db.save(Document(id="plain", name="plain.txt", page_content="el testigo"))
    [hit] = [r for r in _search(client, "testigo") if r["document_id"] == "plain"]
    assert hit["segment_ids"] == []
