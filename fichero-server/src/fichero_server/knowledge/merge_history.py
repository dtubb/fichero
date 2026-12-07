"""The entity merge/split/authority-link history, read from the action record.

`audit.merge-history-reads-the-action-record`: a merge, split, authority link or undo of one is
one `ActionAudit` row; its `after["record"]` holds what the old `EntityMergeAudit` row held. This is
the one reader of that history (the history route, the check set, the authority-link makers).
Rows written before the table's writes stopped name an `EntityMergeAudit` row in
`after["entity_merge_audit_id"]` and are read from it; table rows no action row names are listed as
they are.
"""

from __future__ import annotations

from typing import Any

from fichero_server.db import Database
from fichero_server.models import ActionAudit
from fichero_server.models.knowledge import EntityMergeAudit

HISTORY_ACTIONS = ("entity.merge", "entity.split", "entity.link_authority", "entity.unmerge", "review.accept")
UNDO_OPERATIONS = ("undo_merge", "undo_split")
REVERSIBLE_OPERATIONS = ("merge", "split")


def _from_table(row: EntityMergeAudit, *, row_id: str, reversed_: bool) -> dict[str, Any]:
    return {
        "id": row_id,
        "operation_type": row.operation_type.value,
        "source_entity_ids": list(row.source_entity_ids),
        "target_entity_id": row.target_entity_id,
        "alias_changes": row.alias_changes,
        "reversal_id": row.reversal_id,
        "created_by": row.created_by,
        "created_at": row.created_at,
        "undone": reversed_ and row.operation_type.value in REVERSIBLE_OPERATIONS,
    }


def _reversed(row: EntityMergeAudit) -> bool:
    return row.reversal_id is not None and row.reversal_id != row.id


def merge_records(db: Database, entity_id: str | None = None) -> list[dict[str, Any]]:
    """Every merge, split, authority link and undo of one, newest first, as the history route lists them.

    Each dict holds `id` (the `ActionAudit` id, which `POST /api/actions/audit/{id}/undo` takes),
    `operation_type`, `source_entity_ids`, `target_entity_id`, `alias_changes`, `reversal_id`,
    `created_by` (the action's actor), `created_at` and `undone` (a forward row taken back).
    """
    rows = [row for name in HISTORY_ACTIONS for row in db.query(ActionAudit, action_name=name)]
    # An unmerge row that is still in effect takes back the row it names.
    taken_back_by: dict[str, str] = {}
    for row in rows:
        if row.action_name == "entity.unmerge" and not row.undone:
            taken_back_by[(row.params or {}).get("audit_id", "")] = row.id
    legacy = {row.id: row for row in db.all(EntityMergeAudit)}
    named: set[str] = set()
    records: list[dict[str, Any]] = []
    for row in rows:
        after = row.after or {}
        legacy_id = after.get("entity_merge_audit_id")
        keys = {row.id, legacy_id}
        taken = next((taken_back_by[key] for key in keys if key in taken_back_by), None)
        if after.get("record"):
            record = after["record"]
            op = record["operation_type"]
            reversible = op in REVERSIBLE_OPERATIONS
            if op in UNDO_OPERATIONS:
                reversal = (row.params or {}).get("audit_id")
            elif reversible:
                reversal = taken or (None if row.undone else row.id)
            else:
                reversal = None
            records.append({
                "id": row.id,
                "operation_type": op,
                "source_entity_ids": list(record["source_entity_ids"]),
                "target_entity_id": record["target_entity_id"],
                "alias_changes": record.get("alias_changes") or {},
                "reversal_id": reversal,
                "created_by": row.actor,
                "created_at": row.created_at,
                "undone": reversible and (row.undone or taken is not None),
            })
        elif legacy_id in legacy:
            named.add(legacy_id)
            old = legacy[legacy_id]
            records.append(_from_table(old, row_id=row.id, reversed_=_reversed(old) or row.undone or taken is not None))
    for old in legacy.values():
        if old.id not in named:
            records.append(_from_table(old, row_id=old.id, reversed_=_reversed(old)))
    if entity_id:
        records = [r for r in records if r["target_entity_id"] == entity_id or entity_id in r["source_entity_ids"]]
    records.sort(key=lambda r: r["created_at"], reverse=True)
    return records
