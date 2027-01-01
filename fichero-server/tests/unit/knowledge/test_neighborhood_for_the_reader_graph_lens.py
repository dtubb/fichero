"""What the Reader's Graph lens gets from the neighbourhood route today (#9414, step 1).

Spec: docs/contributor_manual/specs/ui/reader-view.md, "The Reader's Graph lens", causes 1 and 2.
Pressed through the real route the lens reads. Each test records what the engine answers now, so
the next steps (document scope, focus) change a known answer instead of a guessed one.
"""

from __future__ import annotations

from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity


def _seed(db):
    with db.defer_embeddings():
        for eid, name in (("e-ana", "Ana"), ("e-luis", "Luis"), ("e-rosa", "Rosa"), ("e-solo", "Solo")):
            db.save(KnowledgeEntity(id=eid, canonical_name=name, entity_type=EntityType.person))
        # doc-1 joins Ana and Luis; doc-2 joins Ana and Rosa.
        db.save(KnowledgeClaim(
            id="c-1", text="Ana wrote to Luis.", source_document_id="doc-1",
            entity_ids=["e-ana"], object_entity_id="e-luis", metadata={"verb": "wrote to", "object": "Luis"},
        ))
        db.save(KnowledgeClaim(
            id="c-2", text="Ana visited Rosa.", source_document_id="doc-2",
            entity_ids=["e-ana"], object_entity_id="e-rosa", metadata={"verb": "visited", "object": "Rosa"},
        ))
        # doc-3 has only a single-subject statement whose object is not a name.
        db.save(KnowledgeClaim(
            id="c-3", text="Solo sang loudly.", source_document_id="doc-3",
            entity_ids=["e-solo"], metadata={"verb": "sang", "object": "loudly"},
        ))


def _neighbourhood(client, entity_id):
    r = client.get(f"/api/kg/graph/neighborhood/{entity_id}")
    assert r.status_code == 200, r.text
    return r.json()


def test_a_document_with_a_joined_statement_gives_a_name_to_name_edge(client, db):
    _seed(db)
    edges = _neighbourhood(client, "e-ana")["edges"]
    joined = [e for e in edges if e["claim_id"] == "c-1"]
    assert [(e["source_id"], e["target_id"], e["target_is_entity"]) for e in joined] == [("e-ana", "e-luis", True)]


def test_cause_1_the_walk_is_the_librarys_not_the_documents(client, db):
    """Today the route has no document argument: doc-2's edge is drawn beside doc-1's."""
    _seed(db)
    body = _neighbourhood(client, "e-ana")
    assert {e["claim_id"] for e in body["edges"]} == {"c-1", "c-2"}
    assert {n["id"] for n in body["neighbors"]} == {"e-luis", "e-rosa"}


def test_cause_2_a_lone_subject_statement_gives_only_a_literal_edge(client, db):
    """A document of single-subject statements draws no name-to-name edge: the lens shows one node."""
    _seed(db)
    body = _neighbourhood(client, "e-solo")
    assert body["neighbors"] == []
    assert [(e["claim_id"], e["target_is_entity"]) for e in body["edges"]] == [("c-3", False)]
