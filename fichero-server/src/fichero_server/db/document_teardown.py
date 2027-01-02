"""What hangs off one document row, removed with it (#9508).

Every teardown that deletes a document row calls this first, so none leaves artifacts or a vector behind.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fichero_server.db import Database


def delete_document_artifacts(db: "Database", doc_id: str) -> list[dict[str, Any]]:
    """Remove a document's artifacts, its embedding and its edited pictures.
    Returns the artifact rows as they were, for an undo snapshot."""
    from fichero_server.db.storage import drop_edited_pictures
    from fichero_server.models import Artifact

    snapshots: list[dict[str, Any]] = []
    for artifact in db.query(Artifact, document_id=doc_id):
        snapshots.append(artifact.model_dump(mode="json"))
        db.delete(artifact)
    db.delete_embedding(doc_id)
    drop_edited_pictures(db.path.parent, doc_id)
    return snapshots


def delete_document_annotations_and_jobs(db: "Database", doc_ids: list[str]) -> None:
    """Remove the annotations of ``doc_ids`` and the job rows they subject, one batch for the whole list (#9508).

    The job rows go through Activity's delete (``jobs.delete_jobs``): a finished row is marked cleared, so the tree and
    Undo keep their record; a running row is skipped, as Activity skips it. A job is matched by its subject only.
    """
    from fichero_server.execution import jobs
    from fichero_server.models.knowledge import Annotation

    if not doc_ids:
        return
    for annotation in db.query_in(Annotation, "document_id", doc_ids):
        db.delete(annotation)
    jobs._ensure(db)
    rows = db.execute_fetchall(
        "SELECT id FROM jobs WHERE subject IN (SELECT unnest(?)) AND cleared_at IS NULL",
        [list(doc_ids)],
    )
    if rows:
        jobs.delete_jobs(db, [job_id for (job_id,) in rows])


def descendant_document_ids(db: "Database", root_id: str) -> list[str]:
    """The root and every document under it, deleted ones included; the root comes first (#9508)."""
    from fichero_server.models import Document

    stack = [root_id]
    descendants: list[str] = []
    while stack:
        current_id = stack.pop()
        descendants.append(current_id)
        stack.extend(child.id for child in db.query_committed(Document, parent_id=current_id))
    return descendants


def cascade_delete_kg_rows(db: "Database", doc_ids: set[str]) -> tuple[int, int]:
    """Delete KG claims sourced from any of ``doc_ids`` and prune entities
    left with no remaining claims.

    Without this, deleting a source document leaves orphaned
    ``KnowledgeClaim`` rows pointing at a ``source_document_id`` that
    404s, and ``KnowledgeEntity`` rows with nothing behind them (#1021).

    Writes no log of its own: the registered ``document.purge`` /
    ``document.delete`` action that calls it records the one ``ActionAudit`` row.

    Returns ``(claims_deleted, entities_pruned)``.
    """
    from fichero_server.models.knowledge import (
        KnowledgeClaim,
        KnowledgeEntity,
    )

    all_claims = db.query(KnowledgeClaim)
    orphaned = [
        c
        for c in all_claims
        if c.source_document_id in doc_ids
        or any(sid in doc_ids for sid in (c.source_ids or []))
    ]
    if not orphaned:
        return (0, 0)

    orphaned_ids = {c.id for c in orphaned}
    touched_entity_ids: set[str] = set()
    for claim in orphaned:
        touched_entity_ids.update(claim.entity_ids or [])
        db.delete(claim)

    # Prune entities whose only claims were the ones we just deleted.
    # An entity referenced by a claim sourced from a *different* document
    # survives — we only drop the genuinely-orphaned ones.
    remaining_entity_ids: set[str] = set()
    for claim in all_claims:
        if claim.id in orphaned_ids:
            continue
        remaining_entity_ids.update(claim.entity_ids or [])

    entities_pruned = 0
    for entity_id in touched_entity_ids - remaining_entity_ids:
        entity = db.get(KnowledgeEntity, entity_id)
        if entity is None:
            continue
        db.delete(entity)
        entities_pruned += 1

    return (len(orphaned), entities_pruned)


def remove_document_subtree(db: "Database", doc_ids: list[str]) -> tuple[list[dict[str, Any]], int, int]:
    """Remove the documents in ``doc_ids`` (root first) with everything hanging off them, children first (#9508).

    Returns ``(artifact_snapshots, claims_deleted, entities_pruned)``.
    """
    from fichero_server.models import Document

    artifact_snapshots: list[dict[str, Any]] = []
    for doc_id in doc_ids:
        artifact_snapshots.extend(delete_document_artifacts(db, doc_id))
    delete_document_annotations_and_jobs(db, doc_ids)
    claims_deleted, entities_pruned = cascade_delete_kg_rows(db, set(doc_ids))
    for doc_id in reversed(doc_ids):
        doc = db.get_committed(Document, doc_id)
        if doc is not None:
            db.delete(doc)
    return artifact_snapshots, claims_deleted, entities_pruned
