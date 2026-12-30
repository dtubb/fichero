"""A document's language and script are settable from the API (#8460), tested to the spec line
`docs.set-language-script` (language and script per document, and in bulk, from the API, CLI and MCP).

WHY: each document carries `language` and `script`, but no route the CLI or MCP calls could set them, and
`--metadata` replaces the whole metadata object without reaching them. This test covers the one PATCH route
the app and the CLI will both call.
"""

from __future__ import annotations

from fichero_server.models import DocType, Document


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


def test_a_name_prefix_selects_the_documents_whose_file_name_starts_with_it(client, db):
    match = _doc(db, "letter-2026.pdf")
    other = _doc(db, "diary.pdf")

    r = client.patch(
        "/api/documents/language-script",
        json={"name_prefix": "letter", "language": "Italian"},
    )

    assert r.status_code == 200, r.text
    assert r.json()["document_ids"] == [match.id]
    assert db.get(Document, match.id).language == "Italian"
    assert db.get(Document, other.id).language is None


def test_the_name_prefix_is_case_sensitive(client, db):
    doc = _doc(db, "Letter.pdf")

    r = client.patch(
        "/api/documents/language-script",
        json={"name_prefix": "letter", "language": "Italian"},
    )

    assert r.status_code == 200, r.text
    assert r.json()["document_ids"] == []
    assert db.get(Document, doc.id).language is None


def test_a_prefix_that_matches_nothing_updates_nothing_and_is_not_an_error(client, db):
    doc = _doc(db, "diary.pdf")

    r = client.patch(
        "/api/documents/language-script",
        json={"name_prefix": "zzz", "language": "Italian"},
    )

    assert r.status_code == 200, r.text
    assert r.json() == {"updated": 0, "document_ids": []}
    assert db.get(Document, doc.id).language is None


def test_a_prefix_combined_with_a_folder_stays_inside_that_folder(client, db):
    folder = Document(name="Box 1", doc_type=DocType.folder)
    db.save(folder)
    inside = Document(name="letter-in-box.pdf", parent_id=folder.id)
    db.save(inside)
    outside = _doc(db, "letter-outside.pdf")

    r = client.patch(
        "/api/documents/language-script",
        json={"folder_id": folder.id, "name_prefix": "letter", "language": "Italian"},
    )

    assert r.status_code == 200, r.text
    assert r.json()["document_ids"] == [inside.id]
    assert db.get(Document, outside.id).language is None


def test_a_request_with_no_selector_is_refused(client, db):
    r = client.patch("/api/documents/language-script", json={"language": "Italian"})

    assert r.status_code == 422, r.text
