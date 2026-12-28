"""Taking back an authority link touches only authority links of that entity, in bounded numbers (#7819).

WHY: `entity.unlink_authority` is callable directly (it has an AppleScript verb); given any link id it
must not delete a link of another type or restore one that was deleted for another reason.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.core.timeutil import utc_now
from fichero_server.knowledge.authority_unlink import MAX_LINKS, UnlinkAuthorityParams
from fichero_server.models.knowledge import EntityType, KnowledgeEntity, ProvenanceKind
from fichero_server.models.typed_links import TypedLink


def _link(db, entity_id: str, link_type: str, **extra) -> TypedLink:
    row = TypedLink(from_kind="entity", from_id=entity_id, to_kind="uri", to_id="https://x.org/1",
                    link_type=link_type, directed=False, provenance_kind=ProvenanceKind.human,
                    created_by="t", **extra)
    db.save(row)
    return row


def test_unlink_leaves_links_of_other_types_alone(db):
    entity = KnowledgeEntity(canonical_name="Douglas Adams", entity_type=EntityType.person)
    db.save(entity)
    other = _link(db, entity.id, "cites")
    gone = _link(db, entity.id, "cites", deleted_at=utc_now())
    ctx = ActionContext(actor="human", library_path=str(Path(db.path).parent))
    registry.invoke(db, "entity.unlink_authority",
                    {"entity_id": entity.id, "created_link_ids": [other.id], "withdrawn_link_ids": [gone.id]}, ctx)
    assert db.get(TypedLink, other.id).deleted_at is None
    assert db.get(TypedLink, gone.id).deleted_at is not None


def test_unlink_refuses_unbounded_id_lists():
    with pytest.raises(ValidationError):
        UnlinkAuthorityParams(entity_id="e", created_link_ids=["x"] * (MAX_LINKS + 1))
