"""What hangs off one document row, removed with it (#9508).

Every teardown that deletes a document row calls this first, so none leaves artifacts or a vector behind.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fichero_server.db import Database


def delete_document_artifacts(db: "Database", doc_id: str) -> list[dict[str, Any]]:
    """Remove a document's artifacts, its embedding and its edited pictures. Returns the artifact rows as they were,
    for an undo snapshot."""
    from fichero_server.db.storage import drop_edited_pictures
    from fichero_server.models import Artifact

    snapshots: list[dict[str, Any]] = []
    for artifact in db.query(Artifact, document_id=doc_id):
        snapshots.append(artifact.model_dump(mode="json"))
        db.delete(artifact)
    db.delete_embedding(doc_id)
    drop_edited_pictures(db.path.parent, doc_id)
    return snapshots
