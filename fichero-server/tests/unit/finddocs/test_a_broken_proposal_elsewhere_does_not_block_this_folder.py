"""`finddocs.proposals-are-kept-beside-the-source`: reading or storing one folder's proposals never validates another's.

Audit 2026-11-27: `store.proposals` validated every proposal in the project before filtering to the folder, so one
unreadable proposal of folder B made every later Find the Documents run on folder A fail, and each store re-read
every proposal of the project.
"""
from __future__ import annotations

from fichero_server.finddocs import store
from fichero_server.models.found_documents import DocumentsProposal


def test_an_unreadable_proposal_of_another_folder_does_not_block_this_one(db):
    from fichero_server.models import Artifact

    db.save(Artifact(document_id="anchor-b", artifact_type=store.ARTIFACT_TYPE, provider=store.PROVIDER,
                     model=store.MODEL, data={"folder_id": "folder-b", "garbage": True}))
    mine = store.store(db, DocumentsProposal(id="", folder_id="folder-a", page_ids=["p1"]), "anchor-a")
    assert [p.id for p in store.proposals(db, "folder-a")] == [mine.id]
