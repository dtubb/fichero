"""#4831 batch 3: `claim.embed`, `entity.embed`,
`kg.set_external_authority_enabled`, `pykeen.create_review`,
`pykeen.decide_review`.

`audit.every-mutating-route-uses-the-registry`
(docs/contributor_manual/specs/harness/audited-action-layer.md): these five
routes used to bypass the registry entirely -- no `registry.invoke(` call in
their own body, confirmed by the AST guardrail
(`scripts/check_routes_use_action_layer.py`). None of the five carries a
client-supplied actor-like field (checked each request model: `_EmbedClaimRequest`,
`_EmbedEntityRequest`, `ExternalAuthoritySettings`, `KnowledgePredictionReview`,
`PredictionReviewDecision` -- none has a `created_by`/author field), so there
is no forged-actor case to test for this batch; the actor-forgery fix
(`audit.actor-attribution-is-real-not-hardcoded`) is proven separately on
`entity.unmerge`/`entity.split`/`entity.link_authority` in
`test_routes_entity_curation.py` and `test_action_registry.py`.
"""

from __future__ import annotations

import os

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import ActionAudit
from fichero_server.models.knowledge import (
    KnowledgeClaim,
    KnowledgeEntity,
    KnowledgePredictionReview,
    PredictionReviewState,
)

# Importing the route modules registers their @action decorators.
import fichero_server.api.routes.kg.claim_search  # noqa: F401,E402
import fichero_server.api.routes.kg.entity_curation  # noqa: F401,E402
import fichero_server.api.routes.kg.pykeen  # noqa: F401,E402


def _ctx(actor: str = "alice") -> ActionContext:
    return ActionContext(actor=actor, library_path="/lib/test.fichero", is_bootstrap=True)


class TestClaimEmbedAction:
    def test_effect_and_audit_with_real_actor(self, db, monkeypatch):
        claim = KnowledgeClaim(text="c", source_document_id="d", entity_ids=[])
        db.save(claim)
        monkeypatch.setattr(
            "fichero_server.api.routes.kg.claim_search._embed_claims_sync",
            lambda db, claims: len(claims),
        )

        result = registry.invoke(db, "claim.embed", {}, _ctx(actor="alice"))

        assert result.result["embedded"] == 1
        audit = db.get(ActionAudit, result.audit_id)
        assert audit.action_name == "claim.embed"
        assert audit.actor == "alice"

    def test_non_undoable_declared_honestly(self, db):
        assert registry.get("claim.embed").undoable is False

    def test_empty_short_circuits_without_calling_the_embedder(self, db, monkeypatch):
        """#4831 batch 3 (8e06dc31d): the "nothing to embed -> embedded=0"
        short-circuit moved from the route into THIS action body. Prove it
        lives here now: no claims in the library, the sync embedder is
        never called, and the action still returns embedded=0 with a real
        audit row (not a route-level early return that skips the registry
        entirely)."""
        monkeypatch.setattr(
            "fichero_server.api.routes.kg.claim_search._embed_claims_sync",
            lambda db, claims: (_ for _ in ()).throw(
                AssertionError("the embedder must not be called with nothing to embed")
            ),
        )

        result = registry.invoke(db, "claim.embed", {}, _ctx(actor="alice"))

        assert result.result["embedded"] == 0
        audit = db.get(ActionAudit, result.audit_id)
        assert audit.action_name == "claim.embed"
        assert audit.actor == "alice"


class TestEntityEmbedAction:
    def test_effect_and_audit_with_real_actor(self, db, monkeypatch):
        entity = KnowledgeEntity(canonical_name="Alice")
        db.save(entity)
        monkeypatch.setattr(
            "fichero_server.api.routes.kg.entity_curation._embed_entities_sync",
            lambda db, entities: len(entities),
        )

        result = registry.invoke(db, "entity.embed", {}, _ctx(actor="bob"))

        assert result.result["embedded"] == 1
        audit = db.get(ActionAudit, result.audit_id)
        assert audit.action_name == "entity.embed"
        assert audit.actor == "bob"

    def test_unknown_entity_id_404(self, db):
        with pytest.raises(HTTPException) as exc:
            registry.invoke(db, "entity.embed", {"entity_ids": ["ghost"]}, _ctx())
        assert exc.value.status_code == 404

    def test_non_undoable_declared_honestly(self, db):
        assert registry.get("entity.embed").undoable is False

    def test_empty_short_circuits_without_calling_the_embedder(self, db, monkeypatch):
        """See TestClaimEmbedAction's sibling test -- same correction,
        entity.embed side."""
        monkeypatch.setattr(
            "fichero_server.api.routes.kg.entity_curation._embed_entities_sync",
            lambda db, entities: (_ for _ in ()).throw(
                AssertionError("the embedder must not be called with nothing to embed")
            ),
        )

        result = registry.invoke(db, "entity.embed", {}, _ctx(actor="bob"))

        assert result.result["embedded"] == 0
        audit = db.get(ActionAudit, result.audit_id)
        assert audit.action_name == "entity.embed"
        assert audit.actor == "bob"


class TestSetExternalAuthorityEnabledAction:
    def test_effect_audit_and_undo(self, db):
        result = registry.invoke(
            db, "kg.set_external_authority_enabled",
            {"external_authority_enabled": True}, _ctx(actor="alice"),
        )
        audit = db.get(ActionAudit, result.audit_id)
        assert audit.action_name == "kg.set_external_authority_enabled"
        assert audit.actor == "alice"
        assert audit.before is None  # first-ever toggle, nothing to restore
        assert audit.after == {"external_authority_enabled": True}

        # Toggle again -- now `before` is populated and undo can replay it.
        result2 = registry.invoke(
            db, "kg.set_external_authority_enabled",
            {"external_authority_enabled": False}, _ctx(actor="bob"),
        )
        audit2 = db.get(ActionAudit, result2.audit_id)
        reg = registry.get("kg.set_external_authority_enabled")
        inverse = reg.invert(audit2.before, audit2.after, _ctx())
        assert inverse is not None
        registry.invoke(db, inverse[0], inverse[1], _ctx(actor="carol"))

        # After undo the setting is back to True (what it was before the
        # second toggle); prove it by reading straight from the DB.
        from fichero_server.models.knowledge import LibrarySetting
        setting = db.get(LibrarySetting, "external_authority_enabled")
        assert setting.value == "true"


class TestPykeenCreateReviewAction:
    def test_effect_and_audit(self, db):
        review = KnowledgePredictionReview(
            source_entity_id="e1", relation="r", target_entity_id="e2", score=0.9,
        )
        result = registry.invoke(
            db, "pykeen.create_review", review.model_dump(mode="json"), _ctx(actor="alice"),
        )
        stored = db.get(KnowledgePredictionReview, result.result["id"])
        assert stored is not None
        audit = db.get(ActionAudit, result.audit_id)
        assert audit.action_name == "pykeen.create_review"
        assert audit.actor == "alice"

    def test_non_undoable_declared_honestly(self, db):
        assert registry.get("pykeen.create_review").undoable is False


class TestPykeenDecideReviewAction:
    def _review(self, db) -> KnowledgePredictionReview:
        review = KnowledgePredictionReview(
            source_entity_id="e1", relation="r", target_entity_id="e2", score=0.9,
        )
        db.save(review)
        return review

    def test_effect_audit_and_undo(self, db):
        review = self._review(db)

        result = registry.invoke(
            db, "pykeen.decide_review",
            {"review_id": review.id, "state": "accepted"},
            _ctx(actor="alice"),
        )
        updated = db.get(KnowledgePredictionReview, review.id)
        assert updated.state == PredictionReviewState.accepted

        audit = db.get(ActionAudit, result.audit_id)
        assert audit.action_name == "pykeen.decide_review"
        assert audit.actor == "alice"
        assert audit.before["state"] == "pending"

        reg = registry.get("pykeen.decide_review")
        inverse = reg.invert(audit.before, audit.after, _ctx())
        assert inverse == ("pykeen.restore_review", {"snapshot": audit.before})
        registry.invoke(db, inverse[0], inverse[1], _ctx(actor="bob"))

        restored = db.get(KnowledgePredictionReview, review.id)
        assert restored.state == PredictionReviewState.pending

    def test_unknown_review_404(self, db):
        with pytest.raises(HTTPException) as exc:
            registry.invoke(
                db, "pykeen.decide_review",
                {"review_id": "ghost", "state": "accepted"}, _ctx(),
            )
        assert exc.value.status_code == 404


# --- #3707: a drop of an artifact, an annotation or a page calls an audited action and is taken back by the undo route ---


def _invoke(client, name, params, expect=200):
    response = client.post("/api/actions/invoke", json={"name": name, "params": params})
    assert response.status_code == expect, response.text
    return response.json()


def _docs(db, *names):
    from fichero_server.models import DocType, Document

    out = [Document(name=n, doc_type=DocType.folder) for n in names]
    for d in out:
        db.save(d)
    return out


class TestDropMovesAreAuditedAndUndoable:
    @pytest.fixture(autouse=True)
    def _library_folder_is_allowed(self, monkeypatch, tmp_path):
        # the routes answer only for a project in a folder the engine may open; the test's own folder is named as one
        roots = [os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", ""), str(tmp_path), str(tmp_path.resolve())]
        monkeypatch.setenv("FICHERO_LIBRARY_ALLOWED_ROOTS", os.pathsep.join(r for r in roots if r))

    def test_an_artifact_is_moved_to_another_document_and_the_undo_route_takes_it_back(self, db, client):
        from fichero_server.models import Artifact

        a, b = _docs(db, "a", "b")
        art = Artifact(document_id=a.id, artifact_type="transcription", content="text")
        db.save(art)

        moved = _invoke(client, "artifact.move", {"artifact_id": art.id, "document_id": b.id})

        assert db.get(Artifact, art.id).document_id == b.id
        audit = db.get(ActionAudit, moved["audit_id"])
        assert audit.action_name == "artifact.move" and audit.actor
        assert registry.get("artifact.move").undoable is True
        assert client.post(f"/api/actions/audit/{moved['audit_id']}/undo").status_code == 200
        assert db.get(Artifact, art.id).document_id == a.id
        assert db.get(Artifact, art.id).content == "text"

    def test_moving_an_artifact_to_a_document_that_is_not_there_is_refused_and_writes_no_row(self, db, client):
        from fichero_server.models import Artifact

        (a,) = _docs(db, "a")
        art = Artifact(document_id=a.id, artifact_type="transcription")
        db.save(art)
        rows = len(list(db.all(ActionAudit)))

        _invoke(client, "artifact.move", {"artifact_id": art.id, "document_id": "no-such-document"}, expect=404)

        assert db.get(Artifact, art.id).document_id == a.id
        assert len(list(db.all(ActionAudit))) == rows

    def test_an_annotation_is_moved_to_another_document_by_its_action_and_taken_back(self, db, client):
        from fichero_server.models.knowledge import Annotation

        a, b = _docs(db, "a", "b")
        ann = Annotation(document_id=a.id, kind="highlight")
        db.save(ann)

        moved = _invoke(client, "annotation.relink", {"annotation_id": ann.id, "document_id": b.id})

        assert db.get(Annotation, ann.id).document_id == b.id
        assert registry.get("annotation.relink").undoable is True
        assert client.post(f"/api/actions/audit/{moved['audit_id']}/undo").status_code == 200
        assert db.get(Annotation, ann.id).document_id == a.id

    def test_a_page_is_a_document_and_document_move_takes_it_under_another_parent_and_back(self, db, client):
        from fichero_server.models import Document

        a, b = _docs(db, "a", "b")
        page = Document(name="page 1", parent_id=a.id)
        db.save(page)

        moved = _invoke(client, "document.move", {"doc_id": page.id, "parent_id": b.id})

        assert db.get(Document, page.id).parent_id == b.id
        assert client.post(f"/api/actions/audit/{moved['audit_id']}/undo").status_code == 200
        assert db.get(Document, page.id).parent_id == a.id
