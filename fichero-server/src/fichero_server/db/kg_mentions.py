"""The rows an entity owes the `kg_mentions` index (`etp.statement.mention-index-is-not-the-evidence`, #8183).

Ruled 2026-12-24 (kg-build-11, option A): one row per page an entity's name forms and evidential dates name,
with `claim_id` NULL and role `name` or `date`. A name's page is its `when` date's `source_page_label`; a name
or date with no page gets no row. A statement owes one row per name on it (`claim_mention_rows`).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def claim_mention_rows(claim: Any) -> list[tuple[str, str, str | None, str]]:
    """The rows one statement owes: its subject id as `subject`, its object id as `object`, every other id in `entity_ids` as `named`."""
    subject = getattr(claim, "subject_entity_id", None)
    obj = getattr(claim, "object_entity_id", None)
    ids = dict.fromkeys(str(e) for e in (claim.entity_ids or []))
    for end in (subject, obj):
        if end:
            ids.setdefault(str(end))
    page = getattr(claim, "source_page_label", None)
    return [(e, claim.id, page, "subject" if e == subject else "object" if e == obj else "named") for e in ids]


def entity_mention_rows(entity: Any) -> list[tuple[str, None, str, str]]:
    """The distinct `(entity_id, None, page, role)` rows of this entity's name forms and dates."""
    names = [(n.when.source_page_label if n.when else None, "name") for n in entity.names]
    dates = [(d.source_page_label, "date") for d in entity.date_values]
    return list(dict.fromkeys((entity.id, None, page, role) for page, role in names + dates if page))


def delete_entity_mentions(conn: Any, entity_ids: Sequence[str]) -> None:
    """Drop these entities' own rows (those with no statement); the caller holds the lock."""
    conn.execute(
        "DELETE FROM kg_mentions WHERE claim_id IS NULL AND list_contains(?, entity_id)", [list(entity_ids)]
    )


def write_entity_mentions(conn: Any, entities: Sequence[Any]) -> None:
    """Replace these entities' own rows; the caller holds the lock."""
    if not entities:
        return
    delete_entity_mentions(conn, [e.id for e in entities])
    rows = [row for e in entities for row in entity_mention_rows(e)]
    if rows:
        conn.executemany("INSERT INTO kg_mentions VALUES (?, ?, ?, ?)", rows)
