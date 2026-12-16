"""The audit record an entity curation action writes: its id, its `after["record"]` and the response built from it (#7819)."""
from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from fichero_server.models.knowledge import EntityMergeOperationType


def new_audit_id() -> str:
    return uuid4().hex


def audit_record(
    operation_type: EntityMergeOperationType,
    source_entity_ids: list[str],
    target_entity_id: str,
    alias_changes: dict[str, Any],
    actor: str,
    when: datetime,
) -> dict[str, Any]:
    """What one merge, split, link or undo changed: the `after["record"]` of its `ActionAudit` row."""
    return {
        "operation_type": operation_type.value,
        "source_entity_ids": source_entity_ids,
        "target_entity_id": target_entity_id,
        "alias_changes": alias_changes,
        "created_by": actor,
        "created_at": when.isoformat(),
    }


def audit_record_response(
    audit_id: str, record: dict[str, Any], *, reversal_id: str | None
) -> dict[str, Any]:
    """The `EntityAuditResponse` of a record the action has just written under `audit_id`."""
    return {"id": audit_id, **record, "reversal_id": reversal_id}
