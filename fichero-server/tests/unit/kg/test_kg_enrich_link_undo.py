"""Choosing an authority record for an entity is one audited step a person can take back (#7819).

WHY: linking a name to a Wikidata item is a claim of identity; a wrong click must be undoable
without a hand edit. Taking the link back removes exactly the links that step made, and restores
a rejection the step had withdrawn. If this regresses, a mistaken link stays on the entity for good.
"""

from __future__ import annotations

from pathlib import Path

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.actions.undo import undo_set as undo_steps_together
from fichero_server.knowledge.authorities import DIFFERENT_FROM, authority_links_of, link_entity, same_as_links
from fichero_server.models.knowledge import AuthoritySnapshot, EntityType, KnowledgeEntity, ProvenanceKind


def _snap(db, authority_id: str) -> None:
    db.save(AuthoritySnapshot(authority="wikidata", authority_id=authority_id, label="Douglas Adams",
                              source_url=f"https://www.wikidata.org/wiki/{authority_id}"))


def _link(db, entity_id: str) -> dict:
    ctx = ActionContext(actor="human", library_path=str(Path(db.path).parent))
    return registry.invoke(db, "entity.link_authority",
                           {"entity_id": entity_id, "authority": "wikidata", "authority_id": "Q42"}, ctx).result


def _undo(db, audit_id: str) -> None:
    ctx = ActionContext(actor="human", library_path=str(Path(db.path).parent))
    undo_steps_together(db, [audit_id], ctx)


def test_undoing_a_link_removes_it_and_restores_a_withdrawn_rejection(db):
    entity = KnowledgeEntity(canonical_name="Douglas Adams", entity_type=EntityType.person)
    db.save(entity)
    _snap(db, "Q42")
    link_entity(db, entity.id, "wikidata", "Q42", provenance_kind=ProvenanceKind.human,
                created_by="earlier", link_type=DIFFERENT_FROM)

    linked = _link(db, entity.id)
    assert [link["authority_id"] for link in authority_links_of(db, entity.id)] == ["Q42"]
    assert same_as_links(db, entity.id, DIFFERENT_FROM) == []

    _undo(db, linked["id"])
    assert authority_links_of(db, entity.id) == []
    assert len(same_as_links(db, entity.id, DIFFERENT_FROM)) == 1


def test_undoing_a_repeat_link_keeps_the_link_the_step_did_not_make(db):
    entity = KnowledgeEntity(canonical_name="Douglas Adams", entity_type=EntityType.person)
    db.save(entity)
    _snap(db, "Q42")
    link_entity(db, entity.id, "wikidata", "Q42", provenance_kind=ProvenanceKind.human, created_by="earlier")
    _undo(db, _link(db, entity.id)["id"])
    assert [link["authority_id"] for link in authority_links_of(db, entity.id)] == ["Q42"]


def test_undoing_a_link_also_lifts_the_rejection_of_the_namesake_it_made(db):
    entity = KnowledgeEntity(canonical_name="Douglas Adams", entity_type=EntityType.person)
    db.save(entity)
    _snap(db, "Q42")
    _snap(db, "Q43")
    linked = _link(db, entity.id)
    assert len(same_as_links(db, entity.id, DIFFERENT_FROM)) == 1

    _undo(db, linked["id"])
    assert authority_links_of(db, entity.id) == []
    assert same_as_links(db, entity.id, DIFFERENT_FROM) == []
