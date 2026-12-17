"""Taking back an authority link: the audited `entity.unlink_authority` action, the inverse of `entity.link_authority` (#7819)."""
from __future__ import annotations

from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.core.timeutil import utc_now
from fichero_server.db import Database
from fichero_server.knowledge.audit_record import audit_record, audit_record_response, new_audit_id
from fichero_server.knowledge.authorities import DIFFERENT_FROM, SAME_AS
from fichero_server.models.knowledge import EntityMergeOperationType, KnowledgeEntity


#: One link step makes one `same_as` link and withdraws or rejects a few more; this is far above that.
MAX_LINKS = 50


class UnlinkAuthorityParams(BaseModel):
    """Params for entity.unlink_authority: the typed links one link step made and the ones it withdrew."""

    entity_id: str = Field(min_length=1)
    created_link_ids: list[str] = Field(default_factory=list, max_length=MAX_LINKS)
    withdrawn_link_ids: list[str] = Field(default_factory=list, max_length=MAX_LINKS)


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
    # Only the entity's own authority links can be touched: a `same_as` or a namesake's
    # `different_from` this step made, a `different_from` it withdrew. Any other link type or entity's link is left as it is.
    own = {link.id: link for link in db.query(TypedLink, from_id=params.entity_id)}
    for link_id in params.created_link_ids:
        link = own.get(link_id)
        if link is not None and link.link_type in (SAME_AS, DIFFERENT_FROM) and link.deleted_at is None:
            link.deleted_at = now
            db.save(link)
    for link_id in params.withdrawn_link_ids:
        link = own.get(link_id)
        if link is not None and link.link_type == DIFFERENT_FROM:
            link.deleted_at = None
            db.save(link)
    entity = db.get(KnowledgeEntity, params.entity_id)
    if entity is not None:
        entity.updated_at = now
        db.save(entity)
    audit_id = new_audit_id()
    record = audit_record(EntityMergeOperationType.authority_link, [], params.entity_id,
                          {"authority_unlink": params.model_dump(mode="json")}, ctx.actor, now)
    spec = ChangeSpec(
        domains=["entity"],
        target_ids=[params.entity_id],
        after={"audit_id": audit_id, "record": record},
        audit_id=audit_id,
        emit_type="entity.updated",
        entity_ids=[params.entity_id],
    )
    return audit_record_response(audit_id, record, reversal_id=None), spec
