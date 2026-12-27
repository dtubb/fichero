"""Unit tests for the GENERALIZED, registry-driven undo/redo (EPIC #1848 / #2015).

The undo endpoint (``POST /api/actions/audit/{id}/undo``) is fully
registry-driven: for ANY undoable registered action it loads the ActionAudit
row, asks the action's ``invert(before, after, ctx)`` for an inverse, invokes
that inverse through the SAME audited choke point, and marks the original
``undone``. The inverse invocation is tagged ``inverse_of=<original audit id>``
so that undoing IT (undo-of-undo / **redo**) replays the original forward action
— correct for any action regardless of how its inverse was written, with no
per-action redo code and no need for inverse actions (restore/unmerge) to be
independently ``undoable``.

Per the project test bar ([[would-more-tests-catch-more-issues]]) these assert
MORE than the happy path, across 3+ domains:

  * claim.delete   — delete → undo (restore) → redo (re-delete)
  * document.update — update → undo (restore old) → redo (RE-APPLIES the update,
    proving the shared ``document.restore`` inverse does NOT delete on redo)
  * entity.merge   — merge → undo (unmerge) → redo (re-merge)

plus the endpoint contract: 404 (unknown audit), 409 (already undone), 409
(non-undoable forward action), the inverse writing its OWN audit row tagged
``inverse_of``, and the ``GET /api/actions/audit`` log (newest-first, limit,
undoable/undone flags). ``emit_change`` is monkeypatched at its SOURCE module.

The MANAGER runs the full suite; this worker only writes the tests.
"""

from __future__ import annotations

import asyncio
from datetime import datetime

import pytest
from fastapi import HTTPException
from starlette.requests import Request

# Importing the route modules registers the relevant @action decorators AND the
# generic undo / audit-log endpoint handlers under test.
import fichero_server.api.routes.claim.claims  # noqa: F401
import fichero_server.api.routes.document.documents  # noqa: F401
import fichero_server.api.routes.entity.entities  # noqa: F401
import fichero_server.api.routes.kg.entity_curation  # noqa: F401
from fichero_server.api.routes.system.actions_registry import list_audit_log, undo_action
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity
from fichero_server.models import ActionAudit, DocType, Document, Segment

LIB = "/lib/test.fichero"


def _ctx() -> ActionContext:
    return ActionContext(actor="ui", library_path=LIB)


@pytest.fixture
def spy_emit(monkeypatch):
    """Capture emit_change calls at the SOURCE module the registry imports."""
    calls: list[tuple] = []
    monkeypatch.setattr(
        "fichero_server.api.change_stream.emit_change",
        lambda *a, **k: calls.append((a, k)),
    )
    return calls


# --- thin wrappers that drive the real async route handlers directly ---------
# FastAPI's Depends/Header defaults are bypassed when the coroutine is called
# directly, so db + headers are passed explicitly. This exercises the actual
# endpoint logic (the two undo/redo branches + all the 404/409 guards).


def _undo(db, audit_id: str):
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
            x_fichero_library_path=LIB,
            x_fichero_origin_window=None,
        )
    )


def _audit_log(db, limit: int = 50, ids: list[str] | None = None):
    return asyncio.run(
        list_audit_log(limit=limit, ids=ids, db=db, x_fichero_library_path=LIB)
    )


def _save_claim(db, text="A claim", **kwargs) -> KnowledgeClaim:
    kwargs.setdefault("source_document_id", "doc-claim-src")
    claim = KnowledgeClaim(text=text, **kwargs)
    db.save(claim)
    return claim


def _audit(db, audit_id: str) -> ActionAudit:
    row = db.get(ActionAudit, audit_id)
    assert row is not None
    return row


# ===========================================================================
# Domain 1 — claim.delete : delete -> undo(restore) -> redo(re-delete)
# ===========================================================================


class TestClaimDeleteUndoRedo:
    def test_delete_undo_restores_and_writes_inverse_audit(self, db, spy_emit):
        claim = _save_claim(db, text="condemned")
        forward = registry.invoke(db, "claim.delete", {"claim_id": claim.id}, _ctx())
        assert db.get(KnowledgeClaim, claim.id) is None

        resp = _undo(db, forward.audit_id)

        # (effect) the claim is back
        assert db.get(KnowledgeClaim, claim.id) is not None
        # (state) the original forward audit is marked undone
        assert _audit(db, forward.audit_id).undone is True
        # (inverse-as-action) the inverse wrote its OWN audit row, tagged with a
        # back-pointer to the original — this is what makes redo possible.
        inverse_audit = _audit(db, resp.audit_id)
        assert resp.audit_id != forward.audit_id
        assert inverse_audit.action_name == "claim.restore"
        assert inverse_audit.inverse_of == forward.audit_id
        assert inverse_audit.undone is False

    def test_undo_of_undo_redo_re_deletes(self, db, spy_emit):
        claim = _save_claim(db, text="condemned")
        forward = registry.invoke(db, "claim.delete", {"claim_id": claim.id}, _ctx())
        inverse = _undo(db, forward.audit_id)
        assert db.get(KnowledgeClaim, claim.id) is not None  # restored

        # Redo = undo the inverse (restore) audit. Generic path replays the
        # ORIGINAL forward (claim.delete) — the claim is removed again.
        redo = _undo(db, inverse.audit_id)
        assert db.get(KnowledgeClaim, claim.id) is None
        assert _audit(db, inverse.audit_id).undone is True
        redo_audit = _audit(db, redo.audit_id)
        assert redo_audit.action_name == "claim.delete"      # replayed forward
        assert redo_audit.inverse_of == inverse.audit_id

    def test_redo_chain_is_unbounded(self, db, spy_emit):
        """A 4th step (undo the redo) restores again — the chain never dead-ends."""
        claim = _save_claim(db, text="yo-yo")
        a = registry.invoke(db, "claim.delete", {"claim_id": claim.id}, _ctx())
        b = _undo(db, a.audit_id)   # restore
        c = _undo(db, b.audit_id)   # re-delete (redo)
        d = _undo(db, c.audit_id)   # restore again (undo of redo)
        assert db.get(KnowledgeClaim, claim.id) is not None
        assert _audit(db, c.audit_id).undone is True
        assert _audit(db, d.audit_id).inverse_of == c.audit_id


# ===========================================================================
# Domain 2 — document.update : update -> undo(restore old) -> redo(RE-APPLY)
# ===========================================================================


class TestDocumentUpdateUndoRedo:
    def _doc(self, db, name="old name") -> Document:
        doc = Document(name=name, doc_type=DocType.file)
        db.save(doc)
        return doc

    def test_update_undo_restores_old_value(self, db, spy_emit):
        doc = self._doc(db, name="old name")
        forward = registry.invoke(
            db, "document.update", {"doc_id": doc.id, "update": {"name": "new name"}}, _ctx()
        )
        assert db.get(Document, doc.id).name == "new name"

        inverse = _undo(db, forward.audit_id)
        assert db.get(Document, doc.id).name == "old name"  # reverted
        inv_audit = _audit(db, inverse.audit_id)
        assert inv_audit.action_name == "document.restore"
        assert inv_audit.inverse_of == forward.audit_id

    def test_redo_reapplies_update_does_not_delete(self, db, spy_emit):
        """Critical: document.update and document.delete BOTH invert to
        document.restore. A naive 'make restore undoable -> delete' redo would
        DELETE the document here. The generic replay re-applies the UPDATE."""
        doc = self._doc(db, name="old name")
        forward = registry.invoke(
            db, "document.update", {"doc_id": doc.id, "update": {"name": "new name"}}, _ctx()
        )
        inverse = _undo(db, forward.audit_id)   # name -> "old name"

        redo = _undo(db, inverse.audit_id)      # redo
        survivor = db.get(Document, doc.id)
        assert survivor is not None             # NOT deleted
        assert survivor.name == "new name"      # update re-applied
        redo_audit = _audit(db, redo.audit_id)
        assert redo_audit.action_name == "document.update"  # replayed forward
        assert redo_audit.inverse_of == inverse.audit_id


# ===========================================================================
# Domain 3 — entity.merge : merge -> undo(unmerge) -> redo(re-merge)
# ===========================================================================


class TestEntityMergeUndoRedo:
    def _entity(self, db, name) -> KnowledgeEntity:
        ent = KnowledgeEntity(
            canonical_name=name,
            aliases=[name.lower()],
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        db.save(ent)
        return ent

    def test_merge_undo_unmerges_then_redo_remerges(self, db, spy_emit):
        absorber = self._entity(db, "Alexander")
        absorbed = self._entity(db, "Alex")

        forward = registry.invoke(
            db,
            "entity.merge",
            {"absorbing_entity_id": absorber.id, "absorbed_entity_ids": [absorbed.id]},
            _ctx(),
        )
        assert db.get(KnowledgeEntity, absorbed.id).merged_into_id == absorber.id

        # undo -> entity.unmerge clears the merge
        inverse = _undo(db, forward.audit_id)
        assert db.get(KnowledgeEntity, absorbed.id).merged_into_id is None
        inv_audit = _audit(db, inverse.audit_id)
        assert inv_audit.action_name == "entity.unmerge"
        assert inv_audit.inverse_of == forward.audit_id

        # redo -> replays entity.merge, absorbed is tombstoned again
        redo = _undo(db, inverse.audit_id)
        assert db.get(KnowledgeEntity, absorbed.id).merged_into_id == absorber.id
        assert _audit(db, redo.audit_id).action_name == "entity.merge"
        assert _audit(db, inverse.audit_id).undone is True


# ===========================================================================
# Domain 4 — entity.create : create -> undo(delete) -> redo(re-create)
# ===========================================================================


class TestEntityCreateUndoRedo:
    def test_create_undo_deletes_and_writes_inverse_audit(self, db, spy_emit):
        forward = registry.invoke(
            db,
            "entity.create",
            {"canonical_name": "Created Entity"},
            _ctx(),
        )
        entity_id = forward.result["id"]
        assert db.get(KnowledgeEntity, entity_id) is not None

        inverse = _undo(db, forward.audit_id)

        assert db.get(KnowledgeEntity, entity_id) is None
        assert _audit(db, forward.audit_id).undone is True
        inverse_audit = _audit(db, inverse.audit_id)
        assert inverse_audit.action_name == "entity.delete"
        assert inverse_audit.inverse_of == forward.audit_id

    def test_redo_recreates_entity(self, db, spy_emit):
        forward = registry.invoke(
            db,
            "entity.create",
            {"canonical_name": "Yo Yo Entity"},
            _ctx(),
        )
        entity_id = forward.result["id"]
        inverse = _undo(db, forward.audit_id)
        assert db.get(KnowledgeEntity, entity_id) is None

        redo = _undo(db, inverse.audit_id)

        restored = [row for row in db.all(KnowledgeEntity) if row.canonical_name == "Yo Yo Entity"]
        assert len(restored) == 1
        assert restored[0].id != entity_id
        redo_audit = _audit(db, redo.audit_id)
        assert redo_audit.action_name == "entity.create"
        assert redo_audit.inverse_of == inverse.audit_id


# ===========================================================================
# Domain 5 — entity.update : update -> undo(restore old) -> redo(re-apply)
# ===========================================================================


class TestEntityUpdateUndoRedo:
    def test_update_undo_restores_old_value(self, db, spy_emit):
        entity = KnowledgeEntity(canonical_name="Old Entity")
        db.save(entity)

        forward = registry.invoke(
            db,
            "entity.update",
            {"entity_id": entity.id, "canonical_name": "New Entity"},
            _ctx(),
        )
        assert db.get(KnowledgeEntity, entity.id).canonical_name == "New Entity"

        inverse = _undo(db, forward.audit_id)

        restored = db.get(KnowledgeEntity, entity.id)
        assert restored is not None
        assert restored.canonical_name == "Old Entity"
        inverse_audit = _audit(db, inverse.audit_id)
        assert inverse_audit.action_name == "entity.restore"
        assert inverse_audit.inverse_of == forward.audit_id

    def test_redo_reapplies_entity_update(self, db, spy_emit):
        entity = KnowledgeEntity(canonical_name="Old Entity")
        db.save(entity)

        forward = registry.invoke(
            db,
            "entity.update",
            {"entity_id": entity.id, "canonical_name": "New Entity"},
            _ctx(),
        )
        inverse = _undo(db, forward.audit_id)
        assert db.get(KnowledgeEntity, entity.id).canonical_name == "Old Entity"

        redo = _undo(db, inverse.audit_id)

        updated = db.get(KnowledgeEntity, entity.id)
        assert updated is not None
        assert updated.canonical_name == "New Entity"
        redo_audit = _audit(db, redo.audit_id)
        assert redo_audit.action_name == "entity.update"
        assert redo_audit.inverse_of == inverse.audit_id

    def test_update_undo_restores_snapshot_after_later_mutation(self, db, spy_emit):
        """Undo restores the captured pre-update snapshot even if the row was
        edited again before the undo runs."""
        entity = KnowledgeEntity(canonical_name="Old Entity")
        db.save(entity)

        forward = registry.invoke(
            db,
            "entity.update",
            {"entity_id": entity.id, "canonical_name": "Intermediate Entity"},
            _ctx(),
        )
        later = db.get(KnowledgeEntity, entity.id)
        assert later is not None
        later.canonical_name = "Later Entity"
        db.save(later)

        inverse = _undo(db, forward.audit_id)

        restored = db.get(KnowledgeEntity, entity.id)
        assert restored is not None
        assert restored.canonical_name == "Old Entity"
        assert _audit(db, inverse.audit_id).action_name == "entity.restore"


# ===========================================================================
# Domain 6 — entity.delete : delete -> undo(restore entity+claims) -> redo
# ===========================================================================


class TestEntityDeleteUndoRedo:
    def test_delete_undo_restores_entity_and_claim_links(self, db, spy_emit):
        entity = KnowledgeEntity(canonical_name="Delete Entity")
        db.save(entity)
        claim = _save_claim(db, text="linked", entity_ids=[entity.id])

        forward = registry.invoke(
            db,
            "entity.delete",
            {"entity_id": entity.id, "cascade_claims": False},
            _ctx(),
        )
        assert db.get(KnowledgeEntity, entity.id) is None
        assert db.get(KnowledgeClaim, claim.id) is not None
        assert entity.id not in (db.get(KnowledgeClaim, claim.id).entity_ids or [])

        inverse = _undo(db, forward.audit_id)

        restored_entity = db.get(KnowledgeEntity, entity.id)
        restored_claim = db.get(KnowledgeClaim, claim.id)
        assert restored_entity is not None
        assert restored_claim is not None
        assert entity.id in (restored_claim.entity_ids or [])
        inverse_audit = _audit(db, inverse.audit_id)
        assert inverse_audit.action_name == "entity.restore"
        assert inverse_audit.inverse_of == forward.audit_id

    def test_redo_redeletes_entity(self, db, spy_emit):
        entity = KnowledgeEntity(canonical_name="Delete Entity")
        db.save(entity)
        claim = _save_claim(db, text="linked", entity_ids=[entity.id])

        forward = registry.invoke(
            db,
            "entity.delete",
            {"entity_id": entity.id, "cascade_claims": False},
            _ctx(),
        )
        inverse = _undo(db, forward.audit_id)
        assert db.get(KnowledgeEntity, entity.id) is not None

        redo = _undo(db, inverse.audit_id)

        assert db.get(KnowledgeEntity, entity.id) is None
        persisted_claim = db.get(KnowledgeClaim, claim.id)
        assert persisted_claim is not None
        assert entity.id not in (persisted_claim.entity_ids or [])
        redo_audit = _audit(db, redo.audit_id)
        assert redo_audit.action_name == "entity.delete"
        assert redo_audit.inverse_of == inverse.audit_id

    def test_delete_undo_restores_all_touched_claim_snapshots(self, db, spy_emit):
        entity = KnowledgeEntity(canonical_name="Delete Entity")
        db.save(entity)
        claim_a = _save_claim(db, text="linked-a", entity_ids=[entity.id])
        claim_b = _save_claim(db, text="linked-b", entity_ids=[entity.id, "other-entity"])

        forward = registry.invoke(
            db,
            "entity.delete",
            {"entity_id": entity.id, "cascade_claims": False},
            _ctx(),
        )
        stripped_b = db.get(KnowledgeClaim, claim_b.id)
        assert stripped_b is not None
        assert entity.id not in (stripped_b.entity_ids or [])

        inverse = _undo(db, forward.audit_id)

        restored_a = db.get(KnowledgeClaim, claim_a.id)
        restored_b = db.get(KnowledgeClaim, claim_b.id)
        assert restored_a is not None
        assert restored_b is not None
        assert restored_a.entity_ids == [entity.id]
        assert restored_b.entity_ids == [entity.id, "other-entity"]
        assert _audit(db, inverse.audit_id).action_name == "entity.restore"

    def test_delete_undo_overwrites_later_claim_mutation_with_snapshot(self, db, spy_emit):
        entity = KnowledgeEntity(canonical_name="Delete Entity")
        db.save(entity)
        claim = _save_claim(db, text="linked", entity_ids=[entity.id])

        forward = registry.invoke(
            db,
            "entity.delete",
            {"entity_id": entity.id, "cascade_claims": False},
            _ctx(),
        )
        mutated = db.get(KnowledgeClaim, claim.id)
        assert mutated is not None
        mutated.text = "later edit"
        db.save(mutated)

        inverse = _undo(db, forward.audit_id)

        restored = db.get(KnowledgeClaim, claim.id)
        assert restored is not None
        assert restored.text == "linked"
        assert restored.entity_ids == [entity.id]
        assert _audit(db, inverse.audit_id).action_name == "entity.restore"


# ===========================================================================
# Endpoint contract — 404 / 409 guards
# ===========================================================================
# Domain 7 — segment.update : redo must be the inverse of the inverse (#4957)
# ===========================================================================
#
# `segment.update`'s own invert is `segment.restore_version`, which shares
# ONE invert function (`_invert_via_previous_version`) with `segment.update`
# itself -- both read ONLY the acting audit row's own `after`. Before #4957,
# redo replayed `segment.update`'s ORIGINAL recorded params verbatim,
# including its now long-stale `expected_version`: "versions only go up", so
# by redo time the row has bumped past it at least twice (the edit, then its
# undo) and the compare-and-set always 409s, even with no other writer.


import fichero_server.api.routes.document.segments  # noqa: F401,E402


def _make_source_doc(db, name: str = "page.jpg"):
    from fichero_server.models import DocType, FileType, Status

    doc = Document(
        name=name, doc_type=DocType.file, file_type=FileType.image,
        path=f"/path/{name}", status=Status.completed,
    )
    db.save(doc)
    return doc


class TestSegmentUpdateUndoRedo:
    """source.editor.redo-works."""

    def _segment(self, client, doc_id: str) -> dict:
        pass_body = client.post(
            "/api/segments/passes", json={"document_id": doc_id, "name": "test-pass"}
        ).json()
        r = client.post(
            "/api/segments",
            json={
                "document_id": doc_id,
                "pass_id": pass_body["id"],
                "kind": "word",
                "anchor": {"document_id": doc_id, "rect": [0.1, 0.1, 0.2, 0.1]},
            },
        )
        assert r.status_code == 200, r.text
        return r.json()

    def test_redo_reapplies_update_without_a_stale_expected_version(self, client, db, spy_emit):
        doc = _make_source_doc(db)
        segment = self._segment(client, doc.id)

        r = client.request(
            "PUT", f"/api/segments/{segment['id']}",
            json={
                "segment_id": segment["id"], "expected_version": 1,
                "kind_raw": "edited-once",
            },
        )
        assert r.status_code == 200, r.text
        forward = [a for a in db.query(ActionAudit) if a.action_name == "segment.update"][-1]

        inverse = _undo(db, forward.id)  # undo -> segment.restore_version
        assert db.get(Segment, segment["id"]).kind_raw != "edited-once"

        # Redo would 409 as stale here before #4957 (it would replay
        # expected_version=1, but the undo already bumped the row past it).
        redo = _undo(db, inverse.audit_id)
        row = db.get(Segment, segment["id"])
        assert row.kind_raw == "edited-once"          # the edit is back
        redo_audit = _audit(db, redo.audit_id)
        assert redo_audit.action_name == "segment.update"  # replayed forward, fresh version
        assert redo_audit.inverse_of == inverse.audit_id

    def test_undo_redo_undo_round_trips(self, client, db, spy_emit):
        doc = _make_source_doc(db)
        segment = self._segment(client, doc.id)
        client.request(
            "PUT", f"/api/segments/{segment['id']}",
            json={"segment_id": segment["id"], "expected_version": 1, "kind_raw": "v2"},
        )
        forward = [a for a in db.query(ActionAudit) if a.action_name == "segment.update"][-1]

        first_undo = _undo(db, forward.id)
        assert db.get(Segment, segment["id"]).kind_raw != "v2"

        redo = _undo(db, first_undo.audit_id)
        assert db.get(Segment, segment["id"]).kind_raw == "v2"

        second_undo = _undo(db, redo.audit_id)
        assert db.get(Segment, segment["id"]).kind_raw != "v2"
        assert _audit(db, second_undo.audit_id).inverse_of == redo.audit_id

    def test_redo_still_refused_when_another_writer_bumped_the_version_since(
        self, client, db, spy_emit
    ):
        """The compare-and-set must still catch a GENUINELY stale redo: a
        third writer touches the row in between the undo and the redo."""
        doc = _make_source_doc(db)
        segment = self._segment(client, doc.id)
        client.request(
            "PUT", f"/api/segments/{segment['id']}",
            json={"segment_id": segment["id"], "expected_version": 1, "kind_raw": "v2"},
        )
        forward = [a for a in db.query(ActionAudit) if a.action_name == "segment.update"][-1]
        inverse = _undo(db, forward.id)

        # Another writer edits the segment after the undo, bumping the
        # version again independently of the undo/redo chain.
        current = db.get(Segment, segment["id"])
        other_writer = client.request(
            "PUT", f"/api/segments/{segment['id']}",
            json={
                "segment_id": segment["id"], "expected_version": current.version,
                "kind_raw": "someone-else-edited-this",
            },
        )
        assert other_writer.status_code == 200, other_writer.text

        with pytest.raises(HTTPException) as exc:
            _undo(db, inverse.audit_id)  # redo: genuinely stale now
        assert exc.value.status_code == 409


class TestRedoViaOwnInvertIsSegmentOnlyOptIn:
    """#4957 addendum: `ActionRegistration.redo_via_own_invert` is a
    per-action opt-in, default False, declared explicitly on the segment
    actions that need it -- never a name-prefix test, never a global
    switch. Every shipped (non-segment) action stays False and keeps
    replaying its redo byte-for-byte as before; `TestClaimDeleteUndoRedo`,
    `TestDocumentUpdateUndoRedo` and `TestEntityMergeUndoRedo` above
    already pin that behaviour end to end -- this pins the DECLARATION
    itself, so a future edit that flips the default cannot silently change
    what redo means for claims/documents/entities without breaking a test
    that says so directly."""

    @pytest.mark.parametrize("action_name", [
        "claim.delete", "claim.restore",
        "document.update", "document.restore",
        "entity.create", "entity.update", "entity.delete", "entity.restore",
        "entity.merge", "entity.unmerge",
    ])
    def test_shipped_action_does_not_opt_in(self, action_name):
        assert registry.get(action_name).redo_via_own_invert is False

    @pytest.mark.parametrize("action_name", [
        "document.delete", "artifact.delete", "annotation.delete", "note.delete",
        "representation.retract", "research.note.delete", "canvas.item.delete",
    ])
    def test_the_inverse_of_a_create_that_audits_a_digest_opts_in(self, action_name):
        """#5057: these creates audit a digest in place of their content (`audit_params`), so a
        redo that REPLAYED the create would run without the words: a 422, or a new, empty row.
        Their inverse redoes by its own invert instead: restore the deleted snapshot, the same id.
        Only the redo of an undone create changes; a person's own delete still redoes by replay
        (its undo row is a restore, which does not opt in)."""
        assert registry.get(action_name).redo_via_own_invert is True

    def test_document_update_redo_still_replays_the_original_action_name(self, db, spy_emit):
        """Re-affirms `TestDocumentUpdateUndoRedo.test_redo_reapplies_update_
        does_not_delete` under the new branch in `undo_action`: with the
        opt-in False, redo takes the SAME replay-with-refresh path as
        before this addendum."""
        doc = Document(name="old name", doc_type=DocType.file)
        db.save(doc)
        forward = registry.invoke(
            db, "document.update", {"doc_id": doc.id, "update": {"name": "new name"}}, _ctx()
        )
        inverse = _undo(db, forward.audit_id)
        redo = _undo(db, inverse.audit_id)
        assert db.get(Document, doc.id).name == "new name"
        assert _audit(db, redo.audit_id).action_name == "document.update"


# ===========================================================================


class TestUndoEndpointGuards:
    def test_unknown_audit_id_404(self, db):
        with pytest.raises(HTTPException) as exc:
            _undo(db, "no-such-audit")
        assert exc.value.status_code == 404

    def test_already_undone_409(self, db, spy_emit):
        claim = _save_claim(db, text="x")
        forward = registry.invoke(db, "claim.delete", {"claim_id": claim.id}, _ctx())
        _undo(db, forward.audit_id)  # first undo succeeds
        with pytest.raises(HTTPException) as exc:
            _undo(db, forward.audit_id)  # second undo of the SAME row
        assert exc.value.status_code == 409

    def test_non_undoable_forward_action_409(self, db, spy_emit):
        """A forward action that is undoable=False (claim.restore invoked
        DIRECTLY, not as an inverse) cannot be undone -> 409. This is the
        by-design boundary: restore/unmerge are inverse-only."""
        claim = _save_claim(db, text="seed")
        snapshot = claim.model_dump(mode="json")
        # Invoke restore as a standalone forward action (inverse_of is None).
        restored = registry.invoke(db, "claim.restore", {"snapshot": snapshot}, _ctx())
        assert registry.get("claim.restore").undoable is False
        with pytest.raises(HTTPException) as exc:
            _undo(db, restored.audit_id)
        assert exc.value.status_code == 409
        assert exc.value.reason == "not-undoable"
        assert exc.value.detail == "This step cannot be taken back."


# ===========================================================================
# GET /api/actions/audit — the undo-stack history feed
# ===========================================================================


class TestAuditLogEndpoint:
    def test_log_is_newest_first_and_limited(self, db, spy_emit):
        ids = []
        for i in range(3):
            c = _save_claim(db, text=f"c{i}")
            r = registry.invoke(db, "claim.delete", {"claim_id": c.id}, _ctx())
            ids.append(r.audit_id)

        resp = _audit_log(db, limit=2)
        assert resp.count == 2                       # limit honoured
        # newest first: the last-created delete audit leads
        assert resp.items[0].id == ids[-1]
        assert resp.items[0].action_name == "claim.delete"
        assert resp.items[0].undone is False
        assert resp.items[0].undoable is True        # a fresh forward delete is reversible

    def test_log_reflects_undone_and_inverse_rows(self, db, spy_emit):
        claim = _save_claim(db, text="trace")
        forward = registry.invoke(db, "claim.delete", {"claim_id": claim.id}, _ctx())
        inverse = _undo(db, forward.audit_id)

        by_id = {e.id: e for e in _audit_log(db, limit=50).items}
        # the forward row now reads as undone (and therefore not re-undoable)
        assert by_id[forward.audit_id].undone is True
        assert by_id[forward.audit_id].undoable is False
        # the inverse row carries the back-pointer and is itself redoable
        assert by_id[inverse.audit_id].inverse_of == forward.audit_id
        assert by_id[inverse.audit_id].undoable is True

    def test_ids_answer_only_the_named_rows(self, db, spy_emit):
        """#7238: an undo changes two rows (the step, now undone, and the new inverse row); the app reads those two."""
        kept = _save_claim(db, text="other")
        other = registry.invoke(db, "claim.delete", {"claim_id": kept.id}, _ctx())
        claim = _save_claim(db, text="trace")
        forward = registry.invoke(db, "claim.delete", {"claim_id": claim.id}, _ctx())
        inverse = _undo(db, forward.audit_id)

        resp = _audit_log(db, ids=[forward.audit_id, inverse.audit_id, "no-such-row"])
        assert {e.id for e in resp.items} == {forward.audit_id, inverse.audit_id}
        assert other.audit_id not in {e.id for e in resp.items}
        assert resp.count == 2
        by_id = {e.id: e for e in resp.items}
        assert by_id[forward.audit_id].undone is True
        assert by_id[inverse.audit_id].inverse_of == forward.audit_id

    def test_ids_read_the_named_rows_not_the_whole_table(self, db, spy_emit, monkeypatch):
        """#7238: the audit table only grows; with `ids` each named row is read by its id, a repeated id once."""
        claim = _save_claim(db, text="trace")
        forward = registry.invoke(db, "claim.delete", {"claim_id": claim.id}, _ctx())

        def no_full_read(model, *a, **k):
            raise AssertionError(f"db.all({model.__name__}) read the whole table")

        monkeypatch.setattr(db, "all", no_full_read)
        resp = _audit_log(db, ids=[forward.audit_id, forward.audit_id, "no-such-row"])
        assert [e.id for e in resp.items] == [forward.audit_id]

    def test_more_than_fifty_ids_are_refused(self, db):
        """#7238: the `ids` list is bounded; a longer one is refused (422) before anything is read."""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from fichero_server.api.library_header import require_library_path
        # The function the router holds: api.main's own name is rebound by any earlier reload of it (#8436).
        from fichero_server.api.routes.system.actions_registry import get_library_database, router

        app = FastAPI()
        app.include_router(router, prefix="/api")
        app.dependency_overrides[get_library_database] = lambda: db
        app.dependency_overrides[require_library_path] = lambda: LIB
        http = TestClient(app)
        assert http.get("/api/actions/audit", params={"ids": [f"a{i}" for i in range(50)]}).status_code == 200
        assert http.get("/api/actions/audit", params={"ids": [f"a{i}" for i in range(51)]}).status_code == 422

    def test_limit_is_clamped(self, db, spy_emit):
        c = _save_claim(db, text="one")
        registry.invoke(db, "claim.delete", {"claim_id": c.id}, _ctx())
        # absurd limits are clamped, not rejected
        assert _audit_log(db, limit=0).count >= 0
        assert _audit_log(db, limit=99999).count >= 1


# ===========================================================================
# Refusals with a reason, the record's lock, and a set undone whole
# (`safety.undo.refuses-when-changed`, `safety.undo.refusal-loses-nothing`,
#  `safety.undo.a-set-is-undone-whole`, `safety.undo.marked-inside-the-transaction`; #5242, #5658)
# ===========================================================================


def _rename(db, doc, name):
    return registry.invoke(db, "document.update", {"doc_id": doc.id, "update": {"name": name}}, _ctx())


class TestUndoRefusals:
    def test_a_later_edit_refuses_the_earlier_undo_with_reason_changed(self, db, spy_emit):
        doc = Document(name="v0", doc_type=DocType.file)
        db.save(doc)
        first = _rename(db, doc, "v1")
        second = _rename(db, doc, "v2")

        with pytest.raises(HTTPException) as refused:
            _undo(db, first.audit_id)

        assert refused.value.status_code == 409
        assert refused.value.reason == "changed"
        assert db.get(Document, doc.id).name == "v2"  # the later work is untouched
        assert _audit(db, first.audit_id).undone is False  # the step stays where it was
        _undo(db, second.audit_id)
        _undo(db, first.audit_id)  # the later step taken back: now the earlier one goes
        assert db.get(Document, doc.id).name == "v0"

    def test_only_an_inverse_that_keeps_later_work_skips_the_lock(self, db, spy_emit):
        """#5597 vs `safety.undo.refuses-when-changed`: an action whose inverse keeps work done since declares
        it (`undo_keeps_later_work`) and is not refused; every other action still is. The declaration is read
        from each inverse, not assumed: only Work Out Dates' write passes what it left as `expected`."""
        keeps = {reg.name for reg in registry.all() if reg.undo_keeps_later_work}
        assert keeps == {"document.write_extracted_date"}

        doc = Document(name="v0", doc_type=DocType.file)
        db.save(doc)
        first = _rename(db, doc, "v1")
        _rename(db, doc, "v2")
        with pytest.raises(HTTPException) as refused:
            _undo(db, first.audit_id)
        assert refused.value.reason == "changed", "an ordinary action is still refused"

        dated = Document(name="dated", doc_type=DocType.file)
        db.save(dated)
        run_write = registry.invoke(db, "document.write_extracted_date", {
            "doc_id": dated.id, "date_original": "1931", "date_jdn": 2426343, "date_jdn_end": 2426707,
            "date_meta": {"source": "extracted"}, "expected": {}}, _ctx())
        registry.invoke(db, "document.set_date", {"doc_id": dated.id, "date_original": "3 September 1931"}, _ctx())
        taken_back = _undo(db, run_write.audit_id)
        assert taken_back.result["kept"] == "the page's date changed since; it is kept"
        assert db.get(Document, dated.id).date_original == "3 September 1931"

    def test_an_already_undone_step_says_so(self, db, spy_emit):
        doc = Document(name="v0", doc_type=DocType.file)
        db.save(doc)
        step = _rename(db, doc, "v1")
        _undo(db, step.audit_id)
        with pytest.raises(HTTPException) as refused:
            _undo(db, step.audit_id)
        assert (refused.value.status_code, refused.value.reason) == (409, "already-undone")

    def test_over_http_an_unknown_step_is_404_gone_in_a_sentence(self, client):
        response = client.post("/api/actions/audit/no-such-step/undo")
        assert response.status_code == 404
        body = response.json()
        assert body["reason"] == "gone"
        assert body["audit_id"] == "no-such-step"
        assert "no-such-step" not in body["detail"] and "404" not in body["detail"]

    def test_over_http_a_changed_step_is_409_with_its_reason(self, client, db):
        doc = Document(name="v0", doc_type=DocType.file)
        db.save(doc)
        first = client.post("/api/actions/invoke", json={
            "name": "document.update", "params": {"doc_id": doc.id, "update": {"name": "v1"}}}).json()
        client.post("/api/actions/invoke", json={
            "name": "document.update", "params": {"doc_id": doc.id, "update": {"name": "v2"}}})

        response = client.post(f"/api/actions/audit/{first['audit_id']}/undo")

        assert response.status_code == 409
        body = response.json()
        assert body["reason"] == "changed"
        assert first["audit_id"] not in body["detail"]

    def test_the_contract_declares_404_and_409_on_both_undo_routes(self, client):
        paths = client.get("/openapi.json").json()["paths"]
        for path in ("/api/actions/audit/{audit_id}/undo", "/api/actions/audit/undo"):
            responses = paths[path]["post"]["responses"]
            assert {"404", "409"} <= set(responses), path


class TestASetIsUndoneWhole:
    def _three(self, db):
        docs = [Document(name=f"d{i}", doc_type=DocType.file) for i in range(3)]
        for doc in docs:
            db.save(doc)
        steps = [_rename(db, doc, f"renamed-{i}") for i, doc in enumerate(docs)]
        return docs, steps

    def test_one_stale_step_refuses_the_whole_set_and_changes_nothing(self, db, spy_emit):
        from fichero_server.actions.undo import UndoRefused, undo_set

        docs, steps = self._three(db)
        _rename(db, docs[1], "later")  # the second step is now stale

        with pytest.raises(UndoRefused) as refused:
            undo_set(db, [s.audit_id for s in steps], _ctx())

        assert (refused.value.reason, refused.value.audit_id) == ("changed", steps[1].audit_id)
        assert [db.get(Document, d.id).name for d in docs] == ["renamed-0", "later", "renamed-2"]
        assert not any(_audit(db, s.audit_id).undone for s in steps)

    def test_a_set_undone_then_redone_as_a_set(self, db, spy_emit):
        from fichero_server.actions.undo import undo_set

        docs, steps = self._three(db)

        undone = undo_set(db, [s.audit_id for s in steps], _ctx())
        assert [db.get(Document, d.id).name for d in docs] == ["d0", "d1", "d2"]
        assert all(_audit(db, s.audit_id).undone for s in steps)

        undo_set(db, undone.audit_ids, _ctx())  # the redo
        assert [db.get(Document, d.id).name for d in docs] == ["renamed-0", "renamed-1", "renamed-2"]

    def test_a_failure_after_the_inverse_leaves_neither_inverse_nor_mark(self, db, spy_emit, monkeypatch):
        from fichero_server.actions import undo as undo_module

        doc = Document(name="v0", doc_type=DocType.file)
        db.save(doc)
        step = _rename(db, doc, "v1")
        real_save = db.save

        def fail_on_the_mark(obj, *a, **k):
            if isinstance(obj, ActionAudit) and obj.id == step.audit_id and obj.undone:
                raise RuntimeError("disk full")
            return real_save(obj, *a, **k)

        monkeypatch.setattr(db, "save", fail_on_the_mark)
        with pytest.raises(RuntimeError):
            undo_module.undo_set(db, [step.audit_id], _ctx())
        monkeypatch.undo()

        assert db.get(Document, doc.id).name == "v1"
        assert _audit(db, step.audit_id).undone is False


class TestTwoUndosOfOneStep:
    def test_two_concurrent_undos_of_one_row_leave_one_winner_and_one_already_undone(self, db, spy_emit):
        """`safety.undo.marked-inside-the-transaction`: the undone mark is read and written inside the same
        transaction, so of two undos racing for one row exactly one runs the inverse; the other is refused
        `already-undone` (409) and the inverse is not applied twice."""
        import threading

        from fichero_server.actions.undo import UndoRefused, undo_set

        doc = Document(name="v0", doc_type=DocType.file)
        db.save(doc)
        step = _rename(db, doc, "v1")
        start = threading.Barrier(2)
        outcomes: list[object] = []

        def attempt():
            start.wait()
            try:
                outcomes.append(undo_set(db, [step.audit_id], _ctx()))
            except UndoRefused as refused:
                outcomes.append(refused)

        threads = [threading.Thread(target=attempt) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)

        refused = [o for o in outcomes if isinstance(o, UndoRefused)]
        assert len(outcomes) == 2
        assert len(refused) == 1
        assert (refused[0].status_code, refused[0].reason) == (409, "already-undone")
        inverses = [r for r in db.query(ActionAudit) if getattr(r, "inverse_of", None) == step.audit_id]
        assert len(inverses) == 1
        assert db.get(Document, doc.id).name == "v0"
        assert _audit(db, step.audit_id).undone is True
