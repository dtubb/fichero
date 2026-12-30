"""A document can be created with its language and script (#8460), to the spec line `docs.set-language-script`:
settable per document from the API, CLI and MCP, so `docs create` can take them as well.

WHY: `POST /api/documents` refused language and script, so a document made from the CLI or MCP could only get
them afterwards, in a second call. The create request now takes both, and stores them through the same resolver
the PATCH uses.
"""

from __future__ import annotations

from fichero_server.models import Document


def test_create_stores_the_language_and_script_it_is_given(client, db):
    r = client.post(
        "/api/documents",
        json={"name": "letter.pdf", "doc_type": "file", "language": "Italian", "script": "Latn"},
    )

    assert r.status_code == 200, r.text
    stored = db.get(Document, r.json()["id"])
    assert stored.language == "Italian"
    assert stored.script == "Latn"


def test_create_without_them_leaves_the_document_untagged(client, db):
    r = client.post("/api/documents", json={"name": "plain.pdf", "doc_type": "file"})

    assert r.status_code == 200, r.text
    stored = db.get(Document, r.json()["id"])
    assert stored.language in (None, "")
    assert stored.script in (None, "")
