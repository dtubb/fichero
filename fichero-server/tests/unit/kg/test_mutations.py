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


def _undo_through_the_route(db, audit_id: str):
    """POST /api/actions/audit/{id}/undo, the one undo route, called as its handler."""
    import asyncio

    from fastapi import Request
    from fichero_server.api.routes.system.actions_registry import undo_action

    request = Request(
        {
            "type": "http",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "scheme": "https",
            "server": ("testserver", 443),
            "path": f"/api/actions/audit/{audit_id}/undo",
            "query_string": b"",
        }
    )
    return asyncio.run(
        undo_action(
            audit_id,
            request=request,
            db=db,
            x_fichero_library_path="/lib/test.fichero",
            x_fichero_origin_window=None,
        )
    )


class TestUndoThroughTheActionLayer:
    """The undo tests of the retired /api/kg/mutations route, against the one undo route (#7228)."""

    def _delete(self, db, action, params):
        import fichero_server.api.routes.claim.claims  # noqa: F401
        import fichero_server.api.routes.entity.entities  # noqa: F401
        from fichero_server.actions.registry import ActionContext, registry

        return registry.invoke(db, action, params, ActionContext(actor="ui", library_path="/lib/test.fichero"))

    def test_undo_restores_a_deleted_entity(self, db):
        from fichero_server.models import ActionAudit

        entity = KnowledgeEntity(canonical_name="Test", entity_type=EntityType.person)
        db.save(entity)
        forward = self._delete(db, "entity.delete", {"entity_id": entity.id})
        assert db.get(KnowledgeEntity, entity.id) is None

        _undo_through_the_route(db, forward.audit_id)

        restored = db.get(KnowledgeEntity, entity.id)
        assert restored is not None
        assert restored.canonical_name == "Test"
        assert db.get(ActionAudit, forward.audit_id).undone is True
        assert db.all(MutationLog) == []

    def test_undo_restores_a_deleted_claim(self, db):
        claim = KnowledgeClaim(text="Original text.", source_document_id="doc-1")
        db.save(claim)
        forward = self._delete(db, "claim.delete", {"claim_id": claim.id})
        assert db.get(KnowledgeClaim, claim.id) is None

        _undo_through_the_route(db, forward.audit_id)

        restored = db.get(KnowledgeClaim, claim.id)
        assert restored is not None
        assert restored.text == "Original text."

    def test_a_second_undo_is_refused_and_changes_nothing(self, db):
        from fastapi import HTTPException
        from fichero_server.models import ActionAudit

        entity = KnowledgeEntity(canonical_name="X", entity_type=EntityType.person)
        db.save(entity)
        forward = self._delete(db, "entity.delete", {"entity_id": entity.id})
        _undo_through_the_route(db, forward.audit_id)
        audits_after_first = len(db.all(ActionAudit))

        with pytest.raises(HTTPException) as exc:
            _undo_through_the_route(db, forward.audit_id)

        assert exc.value.status_code == 409
        assert len(db.all(ActionAudit)) == audits_after_first
        assert db.get(KnowledgeEntity, entity.id) is not None


class TestEveryMutationNamesItsActor:
    """What `test_no_mutation_log_is_written_without_created_by` and the curation-helper actor tests guarded (#4415), against the action layer."""

    def test_the_audit_row_carries_the_actor_the_caller_named(self, db):
        from fichero_server.actions.registry import ActionContext, registry
        from fichero_server.models import ActionAudit

        entity = KnowledgeEntity(canonical_name="Named", entity_type=EntityType.person)
        db.save(entity)

        result = registry.invoke(
            db,
            "entity.delete",
            {"entity_id": entity.id, "cascade_claims": False},
            ActionContext(actor="ui", library_path="/lib/test.fichero"),
        )

        assert db.get(ActionAudit, result.audit_id).actor == "ui"


def test_the_mutation_log_has_no_undo_route():
    """No route under the KG routers undoes a mutation-log row; the audit undo is the one door."""
    from fichero_server.api.routes.kg import sparql
    from fichero_server.api.routes.system import actions_registry

    kg_paths = [getattr(r, "path", "") for r in sparql.router.routes]
    assert not [p for p in kg_paths if "mutations" in p and p.endswith("/undo")]
    assert "/actions/audit/undo" in [getattr(r, "path", "") for r in actions_registry.router.routes]
