"""A document's language and script are settable from the API (#8460), tested to the spec line
`docs.set-language-script` (language and script per document, and in bulk, from the API, CLI and MCP).

WHY: each document carries `language` and `script`, but no route the CLI or MCP calls could set them, and
`--metadata` replaces the whole metadata object without reaching them. This test covers the one PATCH route
the app and the CLI will both call.
"""

from __future__ import annotations

from fichero_server.models import Document


def _doc(db, name: str) -> Document:
    doc = Document(name=name)
    db.save(doc)
    return doc


def test_patch_sets_language_and_script_on_each_document(client, db):
    a = _doc(db, "letter-a.pdf")
    b = _doc(db, "letter-b.pdf")

    r = client.patch(
        "/api/documents/language-script",
        json={"document_ids": [a.id, b.id], "language": "Italian", "script": "Latn"},
    )

    assert r.status_code == 200, r.text
    for doc in (a, b):
        stored = db.get(Document, doc.id)
        assert stored.language == "Italian"
        assert stored.script == "Latn"


def test_patch_with_only_script_leaves_the_language_alone(client, db):
    doc = _doc(db, "letter.pdf")
    client.patch(
        "/api/documents/language-script",
        json={"document_ids": [doc.id], "language": "Italian"},
    )

    r = client.patch(
        "/api/documents/language-script",
        json={"document_ids": [doc.id], "script": "Latn"},
    )

    assert r.status_code == 200, r.text
    stored = db.get(Document, doc.id)
    assert stored.language == "Italian"
    assert stored.script == "Latn"
