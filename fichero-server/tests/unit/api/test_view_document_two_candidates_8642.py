"""#8642: the document view answers 200 when a page has two candidate rows of one kind.

Seen in the engine log: `GET /view/document/{id}` returned 500 with
`ValueError: too many values to unpack (expected 1)` right after an import batch. The brief's
case is a page with two renditions or two matching rows. Two transcription artifacts on one page
are such rows: the view must show the page, never fail.
"""

from __future__ import annotations

from fichero_server.models import Artifact, DocType, Document, FileType, Status


def _page_with_two_transcriptions(db) -> str:
    db.save(Document(id="folio8642", name="folio", doc_type=DocType.file, file_type=FileType.image,
                     status=Status.completed))
    db.save(Document(id="page8642", name="p1", doc_type=DocType.page, parent_id="folio8642", sequence=1,
                     status=Status.completed))
    db.save(Artifact(document_id="page8642", artifact_type="transcription", provider="a", model="m1",
                     content="Alfa signed the first copy."))
    db.save(Artifact(document_id="page8642", artifact_type="transcription", provider="b", model="m2",
                     content="Alfa signed the second copy."))
    return "folio8642"


def test_view_of_a_page_with_two_transcriptions_is_200_and_shows_the_page(client, db):
    doc_id = _page_with_two_transcriptions(db)
    response = client.get(f"/view/document/{doc_id}")
    assert response.status_code == 200, response.text
    assert "Alfa signed" in response.text


def test_view_of_a_page_with_two_transcriptions_on_the_representation_is_200(client, db):
    doc_id = _page_with_two_transcriptions(db)
    response = client.get(f"/view/document/{doc_id}", params={"representation": "transcription"})
    assert response.status_code == 200, response.text
    assert "Alfa signed" in response.text
