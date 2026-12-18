"""The mention is the one link between a name and a page (`kg.one.mention-is-the-link`, #5488).

A mention is a `source_supports` entry on the entity with its span in the page text. What other records say about
the tie is read from it: `KnowledgeEntity.source_document_ids` is a cache the engine fills from the mentions, and a
claim's `entity_ids` are the names whose mention lies within the claim's span.
"""
from __future__ import annotations

from typing import Any


def sync_source_documents(entity: Any, removed_document_id: str | None = None) -> None:
    """Fill `entity.source_document_ids` from its mentions: every page a mention lies on, after the pages already
    named. `removed_document_id` (a mention just taken off this entity) leaves the list when no mention remains on it."""
    ids = list(entity.source_document_ids or [])
    for support in entity.source_supports:
        if support.source_document_id not in ids:
            ids.append(support.source_document_id)
    if removed_document_id and not any(s.source_document_id == removed_document_id for s in entity.source_supports):
        ids = [i for i in ids if i != removed_document_id]
    entity.source_document_ids = ids


def page_mentions(db: Any, document_id: str) -> list[tuple[int, int, str]]:
    """Every anchored mention on the page as (start, end, live entity id); a merged-away entity's mention
    belongs to the entity it was merged into."""
    from fichero_server.models.knowledge import KnowledgeEntity
    from fichero_server.workflows.tools._entity_writer import follow_merge_chain

    found: list[tuple[int, int, str]] = []
    for entity in db.query(KnowledgeEntity):
        spans = [(s.source_char_start, s.source_char_end) for s in entity.source_supports
                 if s.source_document_id == document_id and s.source_char_start is not None
                 and s.source_char_end is not None]
        if spans:
            live = follow_merge_chain(db, entity.id) if entity.merged_into_id else entity.id
            found.extend((start, end, live) for start, end in spans)
    return found


def entities_mentioned_in(mentions: list[tuple[int, int, str]], start: int | None, end: int | None) -> list[str]:
    """The entity ids whose mention lies within [start, end], in the order of their mentions on the page.
    A claim with no span has no mention within it."""
    if start is None or end is None:
        return []
    out: list[str] = []
    for m_start, m_end, entity_id in sorted(mentions):
        if start <= m_start and m_end <= end and entity_id not in out:
            out.append(entity_id)
    return out
