"""Tests that entity, claim and document deletes keep one trail, the action row (#901)."""

from __future__ import annotations

import pytest

from fichero_server.models.knowledge import (
    EntityType,
    KnowledgeClaim,
    KnowledgeEntity,
    MutationLog,
)


class TestOneOperationHasOneUndo:
    """audit.one-operation-has-one-undo (#4864): `undo_mutation` never
    performs a PARTIAL restore of an operation the action layer owns and
    can invert in full. Temp `db` fixture only (test_package), never a
    real library."""

    def test_owned_operation_still_undoes_fully_through_the_action_layer_path(self, db):
        """The narrowing changes nothing about the REAL undo: the action
        layer's own inverse still restores the entity AND the claim's
        cleared link, in one operation."""
        from fichero_server.actions.registry import ActionContext, registry
        from fichero_server.models import ActionAudit

        entity = KnowledgeEntity(canonical_name="Owned2", entity_type=EntityType.person)
        db.save(entity)
        claim = KnowledgeClaim(
            text="Owned2 witnessed a sale.",
            source_document_id="doc-1",
            subject_entity_id=entity.id,
            entity_ids=[entity.id],
        )
        db.save(claim)

        ctx = ActionContext(actor="ui", library_path="/lib/test.fichero")
        delete_result = registry.invoke(
            db, "entity.delete", {"entity_id": entity.id, "cascade_claims": False}, ctx
        )
        assert db.get(KnowledgeEntity, entity.id) is None
        assert db.get(KnowledgeClaim, claim.id).subject_entity_id is None

        # Drive undo the way the generic undo endpoint does (matches
        # test_action_registry.py::TestEntityMergeAction::test_undo_reverses_merge):
        # read the audit, ask the action for its inverse, invoke it.
        audit = db.get(ActionAudit, delete_result.audit_id)
        reg = registry.get(audit.action_name)
        assert reg.undoable and reg.invert is not None
        inverse = reg.invert(audit.before, audit.after, ctx)
        assert inverse is not None
        inv_name, inv_params = inverse
        assert inv_name == "entity.restore"
        registry.invoke(db, inv_name, inv_params, ctx)

        restored_entity = db.get(KnowledgeEntity, entity.id)
        assert restored_entity is not None
        assert restored_entity.canonical_name == "Owned2"
        restored_claim = db.get(KnowledgeClaim, claim.id)
        assert restored_claim.subject_entity_id == entity.id
        assert entity.id in (restored_claim.entity_ids or [])

    @pytest.mark.parametrize("action", ["entity.delete", "claim.delete", "document.batch_exclude"])
    def test_an_owned_operation_writes_one_trail_not_two(self, db, action):
        """#4864: each operation the action layer owns writes its
        ActionAudit and NO second MutationLog row -- one trail, one undo."""
        from fichero_server.actions.registry import ActionContext, registry
        from fichero_server.models import ActionAudit, Document

        if action == "entity.delete":
            row = KnowledgeEntity(canonical_name="One Trail", entity_type=EntityType.person)
            params = {"entity_id": row.id}
        elif action == "claim.delete":
            row = KnowledgeClaim(text="One trail.", source_document_id="doc-1")
            params = {"claim_id": row.id}
        else:
            row = Document(name="One trail")
            params = {"document_ids": [row.id], "excluded": True}
        db.save(row)
        before_logs = len(db.all(MutationLog))

        ctx = ActionContext(actor="ui", library_path="/lib/test.fichero")
        result = registry.invoke(db, action, params, ctx)

        assert db.get(ActionAudit, result.audit_id) is not None
        assert len(db.all(MutationLog)) == before_logs
