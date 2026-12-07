"""audit.one-log-not-two (#7228): ActionAudit is the one log, the registry undo the one undo.

`MutationLog` rows an older build wrote stay readable; nothing writes one and no route undoes one.
"""

from __future__ import annotations

import re
from pathlib import Path

from fichero_server.models import ActionAudit, Document
from fichero_server.models.knowledge import (
    EntityType,
    KnowledgeClaim,
    KnowledgeEntity,
    MutationLog,
    MutationOperationType,
)

SRC = Path(__file__).parents[3] / "src" / "fichero_server"
CONSTRUCTS_A_LOG = re.compile(r"\bMutationLog\(")


def test_no_source_file_constructs_a_mutation_log():
    offenders = [
        str(path.relative_to(SRC))
        for path in SRC.rglob("*.py")
        if path.relative_to(SRC).as_posix() != "models/knowledge.py"
        and CONSTRUCTS_A_LOG.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_the_kg_mutations_routes_are_gone():
    from fichero_server.api.main import app

    paths = {getattr(route, "path", "") for route in app.routes}
    assert not [p for p in paths if p.startswith("/api/kg/mutations")]


def test_an_older_mutation_log_row_stays_readable(db):
    row = MutationLog(
        entity_type="KnowledgeEntity",
        entity_id="e-old",
        operation=MutationOperationType.delete,
        before_state={"canonical_name": "Old"},
        after_state=None,
    )
    db.save(row)
    assert db.get(MutationLog, row.id).before_state == {"canonical_name": "Old"}


def test_the_document_purge_cascade_writes_one_audit_row_and_no_mutation_log(db):
    from fichero_server.actions.registry import ActionContext, registry

    doc = Document(name="Source doc")
    db.save(doc)
    entity = KnowledgeEntity(canonical_name="Eldorado", entity_type=EntityType.person)
    db.save(entity)
    claim = KnowledgeClaim(
        text="Eldorado is a mine.", source_document_id=doc.id, entity_ids=[entity.id]
    )
    db.save(claim)
    before = len(db.all(ActionAudit))

    ctx = ActionContext(actor="ui", library_path=str(db.path.parent))
    result = registry.invoke(db, "document.purge", {"doc_id": doc.id}, ctx)

    assert result.result["kg_claims_deleted"] == 1
    assert db.get(KnowledgeClaim, claim.id) is None
    assert db.get(KnowledgeEntity, entity.id) is None
    assert len(db.all(ActionAudit)) == before + 1
    assert db.all(MutationLog) == []


def test_the_nlp_draft_purge_writes_one_audit_row_and_no_mutation_log(db):
    import fichero_server.api.routes.kg.nlp_draft_purge  # noqa: F401
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.models import DocType, FileType, Status

    doc = Document(
        name="a.md", doc_type=DocType.file, file_type=FileType.text,
        status=Status.pending, page_content="Alice firmó la escritura.",
    )
    db.save(doc)
    entity = KnowledgeEntity(canonical_name="Alice", entity_type=EntityType.person, source_document_ids=[doc.id])
    db.save(entity)
    db.save(KnowledgeClaim(
        text="Alice firmó la escritura.", source_document_id=doc.id, entity_ids=[entity.id], provider="spacy"
    ))
    assert db.all(KnowledgeClaim)
    before = len(db.all(ActionAudit))

    ctx = ActionContext(actor="ui", library_path="/lib/test.fichero")
    registry.invoke(db, "entity.purge_nlp_draft", {"document_id": doc.id, "dry_run": False}, ctx)

    assert db.all(KnowledgeClaim) == []
    assert len(db.all(ActionAudit)) == before + 1
    assert db.all(MutationLog) == []
