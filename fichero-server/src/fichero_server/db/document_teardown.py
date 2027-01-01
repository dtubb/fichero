"""What hangs off one document row, removed with it (#9508).

Every teardown that deletes a document row calls this first, so none leaves artifacts or a vector behind.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fichero_server.db import Database


def delete_document_artifacts(db: "Database", doc_id: str) -> list[dict[str, Any]]:
    """Remove a document's artifacts, its annotations, its embedding, its edited pictures and the job rows it left.
    Returns the artifact rows as they were, for an undo snapshot."""
    from fichero_server.db.storage import drop_edited_pictures
    from fichero_server.execution import jobs
    from fichero_server.models import Artifact
    from fichero_server.models.knowledge import Annotation

    snapshots: list[dict[str, Any]] = []
    for artifact in db.query(Artifact, document_id=doc_id):
        snapshots.append(artifact.model_dump(mode="json"))
        db.delete(artifact)
    for annotation in db.query(Annotation, document_id=doc_id):
        db.delete(annotation)
    # The job rows a removed document left: its own, and its children's (parent_id) (#9508).
    jobs._ensure(db)
    db.execute("DELETE FROM jobs WHERE subject = ? OR parent_id = ?", [doc_id, doc_id])
    db.delete_embedding(doc_id)
    drop_edited_pictures(db.path.parent, doc_id)
    return snapshots
