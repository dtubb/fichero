"""A recipe step reads a document's language and script (#8460), to the spec line `docs.set-language-script`:
the document's own tag overrides the project's languages.

WHY: a language set per document (by `PATCH /api/documents/language-script`) is only useful if the recipe step
that reads the page's language takes it. With the document tagged Italian and the project set to English, the
transcription step must answer Italian; with no tag it falls back to the project's language.
"""

from __future__ import annotations

from fichero_server.models import Document
from fichero_server.workflows.tools.transcribe import _resolve_transcribe_language


def test_a_document_tag_overrides_the_projects_language_in_a_recipe_step(client, db):
    doc = Document(name="letter.pdf")
    db.save(doc)

    r = client.patch(
        "/api/documents/language-script",
        json={"document_ids": [doc.id], "language": "Italian"},
    )
    assert r.status_code == 200, r.text
    tagged = db.get(Document, doc.id)

    resolution = _resolve_transcribe_language(
        requested=None, documents=[tagged], project_language="English",
    )

    assert resolution.language == "Italian"


def test_a_document_with_no_tag_takes_the_projects_language(client, db):
    doc = Document(name="untagged.pdf")
    db.save(doc)

    resolution = _resolve_transcribe_language(
        requested=None, documents=[db.get(Document, doc.id)], project_language="English",
    )

    assert resolution.language == "English"
