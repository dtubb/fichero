"""`search.graph.scope-with-words-means-both` (#6788): a name prefix narrows, the words rank.

`people:Asprilla contrato` is "pages where Asprilla is written", ordered by the words; a page
that has the word but not the name is not an answer. Through POST /api/search.
"""

from __future__ import annotations

from fichero_server.models import Document
from fichero_server.models.knowledge import EntityType, KnowledgeEntity, SourceSupport


def _doc(db, doc_id: str, text: str) -> None:
    db.save(Document(id=doc_id, name=f"{doc_id}.txt", page_content=text))


def _person(db, name: str, doc_id: str) -> None:
    db.save(KnowledgeEntity(
        canonical_name=name, entity_type=EntityType.person, source_document_ids=[doc_id],
        source_supports=[SourceSupport(source_document_id=doc_id, source_excerpt=name)],
    ))


def _ids(client, query: str) -> list[str]:
    response = client.post("/api/search", json={"query": query, "min_score": 0.0,
                                                "search_type": "fulltext"})
    assert response.status_code == 200, response.text
    return [hit["document_id"] for hit in response.json()["results"]]


def test_a_page_with_the_words_but_not_the_name_is_not_returned(client, db):
    _doc(db, "doc-named", "contrato de venta firmado por Asprilla")
    _doc(db, "doc-named-no-word", "Asprilla compareció ante el alcalde")
    _doc(db, "doc-other", "contrato de venta firmado por otro vezino")
    _person(db, "Asprilla", "doc-named")
    _person(db, "Asprilla", "doc-named-no-word")

    ids = _ids(client, "people:Asprilla contrato")

    assert "doc-other" not in ids
    assert ids[0] == "doc-named"          # the words rank inside the scope
    assert "doc-named-no-word" in ids     # the scope alone still answers
