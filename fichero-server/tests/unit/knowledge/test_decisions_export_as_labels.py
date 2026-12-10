"""kg.confidence.decisions-are-labels (#6763): a person's decision on a pair, a name, a statement or an authority link is
a labelled example, read through `GET /api/kg/review/labels?kind=`; the system's own rows are never labels."""
from __future__ import annotations

import fichero_server.api.routes.claim.curation  # noqa: F401  (registers claim.*)
import fichero_server.api.routes.kg.entity_curation  # noqa: F401  (registers entity.*)
import fichero_server.api.routes.kg.review  # noqa: F401  (registers review.*)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.knowledge.authorities import DIFFERENT_FROM, link_entity
from fichero_server.models.knowledge import (
    AttributionRole,
    AttributionStep,
    EntityType,
    KnowledgeClaim,
    KnowledgeEntity,
    ProvenanceKind,
)

PERSON = ActionContext(actor="human")
MACHINE = ActionContext(actor="workflow")


def _entity(db, name):
    e = KnowledgeEntity(canonical_name=name, entity_type=EntityType.person, attribution_chain=[
        AttributionStep(role=AttributionRole.extractor, name="spacy", label="es_core_news_sm")])
    db.save(e)
    return e.id


def _labels(client, kind):
    r = client.get("/api/kg/review/labels", params={"kind": kind})
    assert r.status_code == 200, r.text
    return r.json()["items"]


def test_a_persons_decisions_are_labels_of_four_kinds(client, db):
    a, b, c, d = (_entity(db, n) for n in ("Ana", "Anna", "Beto", "Bet"))
    pair = registry.invoke(db, "review.queue", {"survivor_entity_id": a, "candidate_entity_id": b, "score": 0.8},
                           PERSON).result["id"]
    registry.invoke(db, "review.accept", {"pair_id": pair}, PERSON)
    registry.invoke(db, "entity.batch_curation", {"entity_ids": [c], "curation_state": "verified"}, PERSON)
    registry.invoke(db, "entity.batch_curation", {"entity_ids": [d], "curation_state": "rejected"}, PERSON)
    kept = KnowledgeClaim(text="t", source_document_id="doc", provider="anthropic", model="m1", confidence=0.4)
    dropped = KnowledgeClaim(text="t", source_document_id="doc", provider="anthropic", model="m1")
    db.save(kept)
    db.save(dropped)
    registry.invoke(db, "claim.batch_curation", {"claim_ids": [kept.id], "curation_state": "curated"}, PERSON)
    registry.invoke(db, "claim.batch_curation", {"claim_ids": [dropped.id], "curation_state": "rejected"}, PERSON)
    link_entity(db, a, "wikidata", "Q42", provenance_kind=ProvenanceKind.human, created_by="human", certainty=0.9)
    link_entity(db, a, "wikidata", "Q43", provenance_kind=ProvenanceKind.human, created_by="human",
                link_type=DIFFERENT_FROM)

    names = {x["subject_id"]: x for x in _labels(client, "name")}
    assert (names[c]["label"], names[d]["label"]) == ("positive", "negative")
    assert names[c]["maker"] == "spacy/es_core_news_sm" and names[c]["category"] == "person"
    statements = {x["subject_id"]: x for x in _labels(client, "statement")}
    assert (statements[kept.id]["label"], statements[dropped.id]["label"]) == ("positive", "negative")
    assert statements[kept.id]["maker"] == "anthropic/m1" and statements[kept.id]["score"] == 0.4
    links = sorted((x["label"], x["maker"], x["score"]) for x in _labels(client, "link"))
    assert links == [("negative", "wikidata", None), ("positive", "wikidata", 0.9)]
    everything = _labels(client, "all")
    assert {x["kind"] for x in everything} == {"pair", "name", "statement", "link"}
    assert [x["label"] for x in everything if x["kind"] == "pair"] == ["positive"]


def test_a_machines_decisions_are_not_labels(client, db):
    a, b, c = (_entity(db, n) for n in ("Ana", "Anna", "Beto"))
    pair = registry.invoke(db, "review.queue", {"survivor_entity_id": a, "candidate_entity_id": b}, PERSON).result["id"]
    registry.invoke(db, "review.accept", {"pair_id": pair}, MACHINE)
    registry.invoke(db, "entity.batch_curation", {"entity_ids": [c], "curation_state": "verified"}, MACHINE)
    claim = KnowledgeClaim(text="t", source_document_id="doc")
    db.save(claim)
    registry.invoke(db, "claim.batch_curation", {"claim_ids": [claim.id], "curation_state": "curated"}, MACHINE)
    link_entity(db, a, "wikidata", "Q42", provenance_kind=ProvenanceKind.workflow, created_by="workflow")
    assert _labels(client, "all") == []


def test_an_unknown_kind_is_refused(client):
    assert client.get("/api/kg/review/labels", params={"kind": "event"}).status_code == 422
