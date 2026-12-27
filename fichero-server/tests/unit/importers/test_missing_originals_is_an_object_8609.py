"""#8609: Locate Originals always gets its object: an empty list when nothing is missing, never `null`; pages that link to
a IIIF image are listed apart as linked, not a file, and are never missing."""
from __future__ import annotations

from fichero_server.models import DocType, Document, FileType


def test_a_library_with_nothing_linked_answers_an_object_with_empty_lists(client):
    r = client.get("/api/documents/missing-originals")
    assert r.status_code == 200, r.text
    assert r.json() == {"pages": 0, "folders": [], "ids": [], "linked_not_a_file": [],
                        "sentence": "No missing originals"}


def test_iiif_linked_pages_are_listed_as_linked_and_never_missing(client, db):
    page = Document(name="f001", doc_type=DocType.file, file_type=FileType.image,
                    metadata={"iiif_service": "https://iiif.example.org/image/f001"})
    db.save(page)
    body = client.get("/api/documents/missing-originals").json()
    assert body["pages"] == 0 and body["ids"] == []
    assert body["linked_not_a_file"] == [page.id]
