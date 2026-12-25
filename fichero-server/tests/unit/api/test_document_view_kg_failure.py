"""The Reader's Content view shows the reading even when the knowledge graph cannot be read (#8393)."""

from __future__ import annotations

import json
import re

import fichero_server.api.main  # noqa: F401  (registers every route)
import fichero_server.api.routes.system.views as views
from fichero_server.models import DocType, Document, FileType, Status


def _page(db) -> str:
    doc = Document(name="latin", doc_type=DocType.file, file_type=FileType.image,
                   path="/p/latin.jpg", status=Status.completed, page_content="Gallia est omnis divisa")
    db.save(doc)
    return doc.id


def _data(html: str) -> dict:
    return json.loads(re.search(r"const documentData = (\{.*?\});\n", html, re.S).group(1))


def test_a_page_with_a_reading_and_no_graph_shows_the_text(db, client):
    html = client.get(f"/view/document/{_page(db)}").text
    assert _data(html)["page_content"] == "Gallia est omnis divisa"
    assert 'id="kg-error"' not in html


def test_a_graph_failure_is_shown_below_the_text_not_instead_of_it(db, client, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("entity table unreadable")

    monkeypatch.setattr(views, "_document_scoped_entities", boom)
    response = client.get(f"/view/document/{_page(db)}")
    assert response.status_code == 200
    data = _data(response.text)
    assert data["page_content"] == "Gallia est omnis divisa"
    assert "entity table unreadable" in data["kg_error"]
    assert 'id="kg-error"' in response.text
