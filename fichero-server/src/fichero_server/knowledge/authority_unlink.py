"""Taking back an authority link: the audited `entity.unlink_authority` action, the inverse of `entity.link_authority` (#7819)."""
from __future__ import annotations

from uuid import uuid4

from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.core.timeutil import utc_now
from fichero_server.db import Database
from fichero_server.models.knowledge import EntityMergeOperationType, KnowledgeEntity


class UnlinkAuthorityParams(BaseModel):
    """Params for entity.unlink_authority: the typed links one link step made and the ones it withdrew."""

    entity_id: str = Field(min_length=1)
    created_link_ids: list[str] = Field(default_factory=list)
    withdrawn_link_ids: list[str] = Field(default_factory=list)


def invert_link_authority(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    link = (((after or {}).get("record") or {}).get("alias_changes") or {}).get("authority_link")
    if not isinstance(link, dict) or "created_link_ids" not in link:
        return None
    return ("entity.unlink_authority", {
        "entity_id": (after["record"] or {}).get("target_entity_id"),
        "created_link_ids": link["created_link_ids"],
        "withdrawn_link_ids": link["withdrawn_link_ids"],
    })


@action(
    "entity.unlink_authority",
    UnlinkAuthorityParams,
    domains=["entity"],
    undoable=False,
)
def action_unlink_authority(
    db: Database, params: UnlinkAuthorityParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.models.typed_links import TypedLink

    now = utc_now()
    for link_id in params.created_link_ids:
        link = db.get(TypedLink, link_id)
        if link is not None and link.from_id == params.entity_id and link.deleted_at is None:
            link.deleted_at = now
            db.save(link)
    for link_id in params.withdrawn_link_ids:
        link = db.get(TypedLink, link_id)
        if link is not None and link.from_id == params.entity_id:
            link.deleted_at = None
            db.save(link)
    entity = db.get(KnowledgeEntity, params.entity_id)
    if entity is not None:
        entity.updated_at = now
        db.save(entity)
    audit_id = uuid4().hex
    record = {
        "operation_type": EntityMergeOperationType.authority_link.value,
        "source_entity_ids": [],
        "target_entity_id": params.entity_id,
        "alias_changes": {"authority_unlink": params.model_dump(mode="json")},
        "created_by": ctx.actor,
        "created_at": now.isoformat(),
    }
    spec = ChangeSpec(
        domains=["entity"],
        target_ids=[params.entity_id],
        after={"audit_id": audit_id, "record": record},
        audit_id=audit_id,
        emit_type="entity.updated",
        entity_ids=[params.entity_id],
    )
    return {"id": audit_id, **record, "reversal_id": None}, spec
