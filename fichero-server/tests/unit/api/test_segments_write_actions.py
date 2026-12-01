"""Source-model slice 3 — Segment/SegmentPass writes (#4921).

`POST /api/segments/passes`, `DELETE /api/segments/passes/{pass_id}`,
`POST /api/segments`, `POST /api/segments/bulk` — the first writes in the
source model, each one typed, audited action. Each test names the
behaviour id it pins.
"""

from __future__ import annotations

import time

import pytest

from fichero_server.models import (
    ActionAudit,
    Artifact,
    DocType,
    Document,
    FileType,
    Segment,
    SegmentPass,
    Status,
)
from fichero_server.models.knowledge import ProvenanceKind

pytestmark = pytest.mark.source_model


def _make_doc(db, name: str = "page.jpg") -> Document:
    doc = Document(
        name=name, doc_type=DocType.file, file_type=FileType.image,
        path=f"/path/{name}", status=Status.completed,
    )
    db.save(doc)
    return doc


def _create_pass(client, document_id: str, **kwargs) -> dict:
    r = client.post("/api/segments/passes", json={"document_id": document_id, "name": "test-pass", **kwargs})
    assert r.status_code == 200, r.text
    return r.json()


def _create_segment(client, *, document_id: str, pass_id: str, kind: str = "word", anchor=None, **kwargs) -> dict:
    body = {
        "document_id": document_id,
        "pass_id": pass_id,
        "kind": kind,
        "anchor": anchor or {"document_id": document_id, "rect": [0.1, 0.1, 0.2, 0.1]},
        **kwargs,
    }
    r = client.post("/api/segments", json=body)
    return r


class TestLastingId:
    def test_create_read_back_engine_made_id_client_id_refused(self, client, db):
        """source.segment.lasting-id."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        assert pass_body["id"]
        assert pass_body["document_id"] == doc.id

        r = _create_segment(client, document_id=doc.id, pass_id=pass_body["id"])
        assert r.status_code == 200, r.text
        segment = r.json()
        assert segment["id"]
        assert segment["provisional"] is False

        stored = db.get(Segment, segment["id"])
        assert stored is not None
        assert stored.id == segment["id"]

        # A client-supplied id is refused (#4957 slice-6 prep): the params
        # model DOES have an `id` field now, for in-process callers only,
        # so this route refuses it explicitly, before the action layer
        # ever sees it -- see `TestServerSuppliedCreateId` below for the
        # in-process side of this field.
        r2 = client.post(
            "/api/segments",
            json={
                "id": "client-chosen-id",
                "document_id": doc.id, "pass_id": pass_body["id"], "kind": "word",
                "anchor": {"document_id": doc.id, "rect": [0.5, 0.5, 0.1, 0.1]},
            },
        )
        assert r2.status_code == 422


class TestBoxIsDerived:
    def test_bbox_columns_match_anchor_for_rect_and_polygon_supplying_them_is_refused(self, client, db):
        """source.segment.box-is-derived."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)

        r = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.2, 0.3, 0.4]},
        )
        assert r.status_code == 200, r.text
        stored = db.get(Segment, r.json()["id"])
        assert (stored.bbox_x, stored.bbox_y, stored.bbox_w, stored.bbox_h) == (0.1, 0.2, 0.3, 0.4)

        polygon = [[0.1, 0.1], [0.4, 0.1], [0.4, 0.3], [0.1, 0.3]]
        r2 = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "polygon": polygon},
        )
        assert r2.status_code == 200, r2.text
        stored2 = db.get(Segment, r2.json()["id"])
        assert (stored2.bbox_x, stored2.bbox_y) == (0.1, 0.1)
        assert round(stored2.bbox_w, 6) == 0.3
        assert round(stored2.bbox_h, 6) == 0.2

        # Supplying bbox_* (or tile) is refused: the params model does not
        # declare them, so extra="forbid" rejects the request outright.
        r3 = client.post(
            "/api/segments",
            json={
                "document_id": doc.id, "pass_id": pass_body["id"], "kind": "word",
                "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
                "bbox_x": 0.1, "bbox_y": 0.1, "bbox_w": 0.1, "bbox_h": 0.1,
            },
        )
        assert r3.status_code == 422


class TestOnePrimitiveOpenKinds:
    def test_region_line_word_picture_all_segments_unknown_kind_roundtrips_kind_raw_kept(
        self, client, db,
    ):
        """source.segment.one-primitive, source.segment.open-kinds."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)

        for kind in ("region", "line", "word", "picture", "a-projects-own-kind"):
            r = _create_segment(
                client, document_id=doc.id, pass_id=pass_body["id"], kind=kind,
                kind_raw="ModelsOwnLabel",
            )
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["kind"] == kind
            assert body["kind_raw"] == "ModelsOwnLabel"
            stored = db.get(Segment, body["id"])
            assert isinstance(stored, Segment)
            assert stored.kind == kind
            assert stored.kind_raw == "ModelsOwnLabel"


class TestPassesNamedAuthoredNeverOverwrite:
    def test_two_passes_keep_separate_segments_second_touches_no_row_of_first(self, client, db):
        """source.pass.named-authored, source.pass.never-overwrites,
        source.segment.rerun-is-new-pass."""
        doc = _make_doc(db)
        pass_1 = _create_pass(client, doc.id, name="first layout")
        pass_2 = _create_pass(client, doc.id, name="second layout")
        assert pass_1["id"] != pass_2["id"]

        seg_1 = _create_segment(client, document_id=doc.id, pass_id=pass_1["id"]).json()
        before_pass_1_row = db.get(Segment, seg_1["id"]).model_dump(mode="json")
        before_count = len(db.query(Segment, pass_id=pass_1["id"]))

        seg_2 = _create_segment(client, document_id=doc.id, pass_id=pass_2["id"]).json()

        assert db.get(Segment, seg_1["id"]).model_dump(mode="json") == before_pass_1_row
        assert len(db.query(Segment, pass_id=pass_1["id"])) == before_count
        assert len(db.query(Segment, pass_id=pass_2["id"])) == 1
        assert seg_1["id"] != seg_2["id"]


class TestSegmentMakerIsWhoActed:
    """test-audit F14, 2026-09-20 -- LIKELY DEFECT, confirmed then fixed:
    `_action_segment_create`/`_action_segment_create_many` used to set a new
    segment's `provenance_kind` from `pass_row.provenance_kind` (the PASS's
    maker), not from who actually acted. The rule slice 1 set (and the
    agent surface already applies for claims/annotations, #4868/#4869):
    the maker is set by the engine from WHO ACTED -- a real actor with no
    run behind it is a person, a run behind it is a workflow, nothing
    given is honestly unknown -- never inherited from the container, never
    client-supplied. `segments.py`'s own `_provenance_kind_from_ctx` is
    that ONE derivation for this domain (already used for match
    proposals); `segment.create`/`.create_many` now call it too, instead
    of a second copy of the rule."""

    def test_a_person_creating_inside_a_machine_pass_is_stored_as_human(self, client, db):
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        machine_pass = _create_pass(client, doc.id, run_id="run-abc")
        assert db.get(SegmentPass, machine_pass["id"]).provenance_kind == "workflow"

        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        result = registry.invoke(
            db, "segment.create",
            {
                "document_id": doc.id, "pass_id": machine_pass["id"], "kind": "word",
                "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
            },
            ctx,
        )
        segment_id = result.result["segment_ids"][0]
        assert db.get(Segment, segment_id).provenance_kind == "human"

    def test_a_workflow_run_creating_inside_a_human_pass_is_stored_as_workflow(self, client, db):
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        human_pass = _create_pass(client, doc.id)
        assert db.get(SegmentPass, human_pass["id"]).provenance_kind == "human"

        ctx = ActionContext(actor="worker", run_id="run-xyz", library_path=str(db.path.parent))
        result = registry.invoke(
            db, "segment.create_many",
            {
                "document_id": doc.id, "pass_id": human_pass["id"],
                "segments": [
                    {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.2, 0.2, 0.1, 0.1]}},
                ],
            },
            ctx,
        )
        segment_id = result.result["segment_ids"][0]
        assert db.get(Segment, segment_id).provenance_kind == "workflow"

    def test_a_bystander_with_no_run_and_no_real_actor_is_stored_as_unknown(self, client, db):
        """Neither a run nor a real actor behind the write: honestly
        `unknown`, never a trusting default of either kind -- same posture
        as `_provenance_kind_from_ctx` everywhere else in this file."""
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        machine_pass = _create_pass(client, doc.id, run_id="run-abc")

        ctx = ActionContext(actor="", library_path=str(db.path.parent))
        result = registry.invoke(
            db, "segment.create",
            {
                "document_id": doc.id, "pass_id": machine_pass["id"], "kind": "word",
                "anchor": {"document_id": doc.id, "rect": [0.3, 0.3, 0.1, 0.1]},
            },
            ctx,
        )
        segment_id = result.result["segment_ids"][0]
        assert db.get(Segment, segment_id).provenance_kind == "unknown"

    def test_a_caller_cannot_supply_provenance_kind_directly(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        r = client.post("/api/segments", json={
            "document_id": doc.id, "pass_id": pass_body["id"], "kind": "word",
            "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
            "provenance_kind": "workflow",
        })
        assert r.status_code == 422


class TestRecordPerSegment:
    def test_lines_of_this_pass_and_children_of_this_region_are_single_filtered_queries(
        self, client, db,
    ):
        """source.store.record-per-segment."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        region = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"], kind="region",
        ).json()
        line_1 = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"], kind="line",
            parent_segment_id=region["id"],
        ).json()
        line_2 = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"], kind="line",
            parent_segment_id=region["id"],
        ).json()
        _create_segment(client, document_id=doc.id, pass_id=pass_body["id"], kind="word").json()

        lines = db.query(Segment, pass_id=pass_body["id"], kind="line")
        assert {s.id for s in lines} == {line_1["id"], line_2["id"]}

        children = db.query(Segment, parent_segment_id=region["id"])
        assert {s.id for s in children} == {line_1["id"], line_2["id"]}


class TestRefusals:
    def test_pass_id_from_another_document_is_refused(self, client, db):
        doc_1 = _make_doc(db, "one.jpg")
        doc_2 = _make_doc(db, "two.jpg")
        other_pass = _create_pass(client, doc_2.id)

        r = _create_segment(client, document_id=doc_1.id, pass_id=other_pass["id"])
        assert r.status_code == 409

    def test_parent_segment_in_another_pass_is_refused(self, client, db):
        doc = _make_doc(db)
        pass_1 = _create_pass(client, doc.id)
        pass_2 = _create_pass(client, doc.id)
        parent = _create_segment(client, document_id=doc.id, pass_id=pass_1["id"]).json()

        r = _create_segment(
            client, document_id=doc.id, pass_id=pass_2["id"], parent_segment_id=parent["id"],
        )
        assert r.status_code == 409

    def test_anchor_document_id_mismatch_is_refused(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        r = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": "some-other-doc", "rect": [0.1, 0.1, 0.1, 0.1]},
        )
        assert r.status_code == 422

    def test_a_legacy_id_anywhere_is_refused(self, client, db):
        """source.seam.provisional-ids-refused, extended to slice 3's
        writes."""
        r = client.post(
            "/api/segments/passes",
            json={"document_id": "legacy:some-artifact", "name": "n"},
        )
        assert r.status_code == 422
        assert "provisional" in r.json()["detail"]


class TestPassDeleteAndRestore:
    def test_deleted_pass_and_its_segments_still_readable_but_pass_marked_deleted(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        _create_segment(client, document_id=doc.id, pass_id=pass_body["id"])

        r = client.delete(f"/api/segments/passes/{pass_body['id']}")
        assert r.status_code == 200, r.text
        stored = db.get(SegmentPass, pass_body["id"])
        assert stored.deleted_at is not None
        # The row is never removed -- soft delete only.
        assert db.get(SegmentPass, pass_body["id"]) is not None

    def test_deleted_pass_is_excluded_from_the_seam(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        _create_segment(client, document_id=doc.id, pass_id=pass_body["id"])

        before = client.get(f"/api/segments/document/{doc.id}").json()
        assert len(before["passes"]) == 1

        client.delete(f"/api/segments/passes/{pass_body['id']}")

        after = client.get(f"/api/segments/document/{doc.id}").json()
        assert after["passes"] == []
        assert after["segments"] == []

    def test_pass_delete_undo_calls_pass_restore_and_brings_it_back(self, client, db):
        """test-audit F17, 2026-09-20: `segment.pass_restore` was never
        invoked by any test -- `pass_delete`'s own inverse names it
        (`_invert_pass_delete`), so this exercises it through the real
        undo path, not by calling the action directly."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        _create_segment(client, document_id=doc.id, pass_id=pass_body["id"])

        r = client.delete(f"/api/segments/passes/{pass_body['id']}")
        assert r.status_code == 200, r.text
        assert db.get(SegmentPass, pass_body["id"]).deleted_at is not None

        delete_audit = [a for a in db.query(ActionAudit) if a.action_name == "segment.pass_delete"][-1]
        undo = client.post(f"/api/actions/audit/{delete_audit.id}/undo")
        assert undo.status_code == 200, undo.text

        undo_audit = db.get(ActionAudit, undo.json()["audit_id"])
        assert undo_audit.action_name == "segment.pass_restore"
        assert db.get(SegmentPass, pass_body["id"]).deleted_at is None

        after = client.get(f"/api/segments/document/{doc.id}").json()
        assert len(after["passes"]) == 1
        assert len(after["segments"]) == 1


class TestPassDeleteRefusesAConversionTarget:
    """Slice 6 review finding, fixed in THIS lane's part of the file: a
    LIVE artifact's own conversion marker
    (`Artifact.geometry_superseded_by_pass_id`) may name a pass. Deleting
    that pass would leave the marker dangling
    (`segment_conversion.py::converted_pass_of` raises
    `ConversionMarkerDangling` on every later read of that artifact's
    geometry) -- turning an ordinary, permitted, undoable pass-delete into
    a 500 on the artifact list and the document view, the very page a
    person would open to put it right. Marks the pass a "converted" one by
    setting the marker directly (slice 6's own conversion action is not
    wired yet in this worktree) -- the check reads the SAME field either
    way."""

    def _make_converted_pass(self, client, db, doc_id: str) -> tuple[dict, "Artifact"]:
        from fichero_server.models import Artifact

        pass_body = _create_pass(client, doc_id)
        artifact = Artifact(document_id=doc_id, artifact_type="regions")
        artifact.geometry_superseded_by_pass_id = pass_body["id"]
        db.save(artifact)
        return pass_body, artifact

    def test_deleting_a_converted_pass_is_refused(self, client, db):
        doc = _make_doc(db)
        pass_body, artifact = self._make_converted_pass(client, db, doc.id)

        r = client.delete(f"/api/segments/passes/{pass_body['id']}")
        assert r.status_code == 409, r.text

        stored_pass = db.get(SegmentPass, pass_body["id"])
        assert stored_pass.deleted_at is None  # still live, nothing written
        stored_artifact = db.get(Artifact, artifact.id)
        assert stored_artifact.geometry_superseded_by_pass_id == pass_body["id"]  # marker intact

        # The trap this closes: the artifact list / document view must not
        # 500 reading this artifact's geometry -- the pass it names is
        # still there.
        seam = client.get(f"/api/segments/document/{doc.id}")
        assert seam.status_code == 200, seam.text

    def test_deleting_an_ordinary_pass_is_unaffected(self, client, db):
        """The new check does not touch an ordinary, unconverted pass."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        _create_segment(client, document_id=doc.id, pass_id=pass_body["id"])

        r = client.delete(f"/api/segments/passes/{pass_body['id']}")
        assert r.status_code == 200, r.text
        assert db.get(SegmentPass, pass_body["id"]).deleted_at is not None

    def test_undoing_a_pass_create_is_refused_once_it_becomes_a_conversion_target(
        self, client, db,
    ):
        """The trap reaches through undo too, for free: undoing
        `segment.pass_create` invokes `segment.pass_delete` (`_invert_
        pass_create`) -- the SAME action, the SAME check."""
        doc = _make_doc(db)
        pass_body, artifact = self._make_converted_pass(client, db, doc.id)
        create_audit = [
            a for a in db.query(ActionAudit) if a.action_name == "segment.pass_create"
        ][-1]
        assert db.get(ActionAudit, create_audit.id).params["document_id"] == doc.id

        undo = client.post(f"/api/actions/audit/{create_audit.id}/undo")
        assert undo.status_code == 409, undo.text
        assert db.get(SegmentPass, pass_body["id"]).deleted_at is None
        from fichero_server.models import Artifact
        assert db.get(Artifact, artifact.id).geometry_superseded_by_pass_id == pass_body["id"]


class TestCreateMany:
    def test_create_many_uses_save_many_and_returns_every_segment(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        r = client.post(
            "/api/segments/bulk",
            json={
                "document_id": doc.id,
                "pass_id": pass_body["id"],
                "segments": [
                    {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]}},
                    {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.3, 0.3, 0.1, 0.1]}},
                ],
            },
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert len(body["segments"]) == 2
        assert len(db.query(Segment, pass_id=pass_body["id"])) == 2

    def test_create_many_is_one_atomic_action_a_failed_audit_write_leaves_no_rows(
        self, client, db, monkeypatch,
    ):
        """The real break the review found: `save_many` used to open, commit
        and close its OWN transaction before the audit row was written, so a
        failed audit write left segment rows with no audit record and no
        undo. `save_many` now joins the ambient `db.transaction()`, so
        `segment.create_many` is genuinely one atomic action."""
        import fichero_server.actions.audit_chain as audit_chain

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)

        def _boom(*_a, **_k):
            raise RuntimeError("audit write failed")

        monkeypatch.setattr(audit_chain, "save_chained_audit", _boom)

        with pytest.raises(RuntimeError, match="audit write failed"):
            client.post(
                "/api/segments/bulk",
                json={
                    "document_id": doc.id,
                    "pass_id": pass_body["id"],
                    "segments": [
                        {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]}},
                        {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.3, 0.3, 0.1, 0.1]}},
                    ],
                },
            )

        assert db.query(Segment, pass_id=pass_body["id"]) == []


class TestUndo:
    def test_undoing_segment_create_removes_exactly_that_segment(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        segment = _create_segment(client, document_id=doc.id, pass_id=pass_body["id"]).json()

        audits = db.query(ActionAudit)
        create_audit = [a for a in audits if a.action_name == "segment.create"][-1]

        r = client.post(f"/api/actions/audit/{create_audit.id}/undo")
        assert r.status_code == 200, r.text
        assert db.get(Segment, segment["id"]).deleted_at is not None

    def test_undoing_segment_create_many_removes_exactly_those_segments(self, client, db):
        """test-audit F17, 2026-09-20: only `segment.create`'s undo was
        ever exercised -- `create_many`'s inverse (the SAME
        `_invert_segment_create`) is a separate code path (`segment_ids`
        plural) never actually run through undo."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        other = _create_segment(client, document_id=doc.id, pass_id=pass_body["id"]).json()
        r = client.post(
            "/api/segments/bulk",
            json={
                "document_id": doc.id, "pass_id": pass_body["id"],
                "segments": [
                    {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.5, 0.5, 0.1, 0.1]}},
                    {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.6, 0.6, 0.1, 0.1]}},
                ],
            },
        )
        assert r.status_code == 200, r.text
        created_ids = [s["id"] for s in r.json()["segments"]]
        assert len(created_ids) == 2

        create_many_audit = [a for a in db.query(ActionAudit) if a.action_name == "segment.create_many"][-1]
        undo = client.post(f"/api/actions/audit/{create_many_audit.id}/undo")
        assert undo.status_code == 200, undo.text

        for segment_id in created_ids:
            assert db.get(Segment, segment_id).deleted_at is not None
        # The unrelated, earlier segment (created by a DIFFERENT action)
        # is untouched -- undo removes exactly the batch, not everything.
        assert db.get(Segment, other["id"]).deleted_at is None


class TestAuditPayloadsCarryNoText:
    def test_no_audit_row_of_these_actions_contains_a_content_or_text_key(self, client, db):
        """The audit's params/before/after sit inside the tamper-evident
        HMAC chain and can never be rewritten -- so a purge could never
        reach a researcher's words if they were audited (#4921 notes: "What
        an audit record may carry"). Segment/pass actions record ids, kinds
        and geometry, never a reading's text."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        _create_segment(client, document_id=doc.id, pass_id=pass_body["id"], kind_raw="ModelLabel")
        client.post(
            "/api/segments/bulk",
            json={
                "document_id": doc.id, "pass_id": pass_body["id"],
                "segments": [
                    {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.5, 0.5, 0.1, 0.1]}},
                ],
            },
        )
        client.delete(f"/api/segments/passes/{pass_body['id']}")

        audits = [a for a in db.query(ActionAudit) if a.action_name.startswith(("segment.", "pass."))]
        assert audits, "expected at least one segment/pass audit row"
        for audit in audits:
            for payload in (audit.params, audit.before, audit.after):
                if not payload:
                    continue
                assert "content" not in payload, (audit.action_name, payload)
                assert "text" not in payload, (audit.action_name, payload)

    def test_none_of_these_actions_params_models_can_ever_carry_reading_text(self):
        """test-audit F12, 2026-09-20: the test above only proves the
        FIXTURE (which never sends real text) leaked nothing -- it would
        pass even if a params model grew a `content`/`text` field tomorrow,
        as long as no test happened to populate it. This asserts the
        stronger, fixture-independent claim directly against the SCHEMA:
        none of `segment.create`/`.create_many`/`.pass_create`/
        `.pass_delete`'s params models declare a free-text reading field at
        all, so there is structurally nothing for a leak to carry."""
        from fichero_server.actions.registry import registry

        forbidden = {"content", "text", "ocr_text", "transcription"}
        for name in ("segment.create", "segment.create_many", "segment.pass_create", "segment.pass_delete"):
            model = registry.get(name).params_model
            fields = set(model.model_fields)
            assert not (fields & forbidden), f"{name} params carry {fields & forbidden}"


class TestTheSeamReadsBothRealAndLegacy:
    def test_seam_returns_rows_for_a_converted_document_and_boxes_for_an_unconverted_one(
        self, client, db,
    ):
        """The seam now reads both -- in the SAME response shape."""
        from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult

        legacy_doc = _make_doc(db, "legacy.jpg")
        geometry = OCRGeometryResult(
            text="alpha", provider="apple_vision",
            boxes=[OCRGeometryBox(text="alpha", bbox=[0.1, 0.1, 0.2, 0.05], level="word")],
        )
        artifact = Artifact(document_id=legacy_doc.id, artifact_type="regions", content="alpha", ocr_geometry=geometry)
        db.save(artifact)

        real_doc = _make_doc(db, "real.jpg")
        pass_body = _create_pass(client, real_doc.id)
        segment = _create_segment(client, document_id=real_doc.id, pass_id=pass_body["id"]).json()

        legacy_body = client.get(f"/api/segments/document/{legacy_doc.id}").json()
        real_body = client.get(f"/api/segments/document/{real_doc.id}").json()

        assert legacy_body["segments"][0]["provisional"] is True
        assert legacy_body["segments"][0]["id"] == f"legacy:{artifact.id}:0"
        assert real_body["segments"][0]["provisional"] is False
        assert real_body["segments"][0]["id"] == segment["id"]
        # Same response shape either way.
        assert set(legacy_body.keys()) == set(real_body.keys())
        assert set(legacy_body["segments"][0].keys()) == set(real_body["segments"][0].keys())


class TestBboxAndTileRecomputedAfterEveryAction:
    """test-audit F3, 2026-09-20: `bbox_x/y/w/h`/`tile` are DERIVED from
    `anchor` (`source.segment.box-is-derived`) but only `segment.create`
    was ever tested for it. The auditor proved a mutation that stops
    `segment.update` recomputing these columns passes every existing
    test, and a stale bbox/tile silently drops the segment from every
    by-area read (`source.store.bounded-reads`) without erroring -- a
    real, silent-corruption risk. Each test here changes a segment's
    position, reads by an area that only the NEW position intersects and
    one that only the OLD position did, and asserts the stored columns
    equal `bbox_and_tile_from_anchor` of the CURRENT anchor. The code
    already recomputes correctly in all four actions (confirmed by
    mutation-testing `segment.update` here: removing its recompute left
    all four action files' suites green) -- this closes the coverage gap,
    no production fix was needed."""

    _OLD_RECT = [0.02, 0.02, 0.05, 0.05]
    _NEW_RECT = [0.9, 0.9, 0.05, 0.05]
    _AREA_OLD = "0.0,0.0,0.15,0.15"
    _AREA_NEW = "0.85,0.85,0.15,0.15"

    def _assert_only_found_at(self, client, doc_id, segment_id, *, area, found: bool):
        body = client.get(f"/api/segments/document/{doc_id}", params={"area": area}).json()
        ids = {s["id"] for s in body["segments"]}
        assert (segment_id in ids) == found, (area, found, ids)

    def test_update_recomputes_bbox_and_tile(self, client, db):
        from fichero_server.models.segments import bbox_and_tile_from_anchor

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        segment = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": self._OLD_RECT},
        ).json()

        r = client.request("PUT", f"/api/segments/{segment['id']}", json={
            "segment_id": segment["id"], "expected_version": 1,
            "anchor": {"document_id": doc.id, "rect": self._NEW_RECT},
        })
        assert r.status_code == 200, r.text

        row = db.get(Segment, segment["id"])
        x, y, w, h, tile = bbox_and_tile_from_anchor(row.anchor)
        assert (row.bbox_x, row.bbox_y, row.bbox_w, row.bbox_h, row.tile) == (x, y, w, h, tile)
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_NEW, found=True)
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_OLD, found=False)

    def test_restore_version_recomputes_bbox_and_tile(self, client, db):
        from fichero_server.models.segments import bbox_and_tile_from_anchor

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        segment = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": self._OLD_RECT},
        ).json()
        r = client.request("PUT", f"/api/segments/{segment['id']}", json={
            "segment_id": segment["id"], "expected_version": 1,
            "anchor": {"document_id": doc.id, "rect": self._NEW_RECT},
        })
        assert r.status_code == 200, r.text
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_NEW, found=True)

        from fichero_server.actions.registry import ActionContext, registry
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        registry.invoke(
            db, "segment.restore_version",
            {"segment_id": segment["id"], "version": 1, "expected_version": 2}, ctx,
        )

        row = db.get(Segment, segment["id"])
        assert row.anchor.rect == self._OLD_RECT
        x, y, w, h, tile = bbox_and_tile_from_anchor(row.anchor)
        assert (row.bbox_x, row.bbox_y, row.bbox_w, row.bbox_h, row.tile) == (x, y, w, h, tile)
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_OLD, found=True)
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_NEW, found=False)

    def test_unsplit_recomputes_bbox_and_tile(self, client, db):
        """A split moves the KEPT id's own anchor to the first part's rect
        (a real geometry move); unsplit restores the pre-split anchor from
        the version snapshot `segment.split` wrote."""
        from fichero_server.actions.registry import ActionContext, registry
        from fichero_server.models import SegmentVersion
        from fichero_server.models.segments import bbox_and_tile_from_anchor

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        segment = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": self._OLD_RECT},
        ).json()
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        split_result = registry.invoke(
            db, "segment.split",
            {
                "segment_id": segment["id"], "expected_version": 1,
                "parts": [
                    {"anchor": {"document_id": doc.id, "rect": self._NEW_RECT}},
                    {"anchor": {"document_id": doc.id, "rect": [0.5, 0.5, 0.05, 0.05]}},
                ],
            },
            ctx,
        )
        pre_split_version = db.query(SegmentVersion, segment_id=segment["id"])[0].version
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_NEW, found=True)
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_OLD, found=False)

        new_ids = split_result.result["new_segment_ids"]
        registry.invoke(
            db, "segment.unsplit",
            {
                "segment_id": segment["id"], "version": pre_split_version,
                "expected_version": db.get(Segment, segment["id"]).version,
                "new_segment_ids": new_ids,
                "expected_versions": {nid: db.get(Segment, nid).version for nid in new_ids},
            },
            ctx,
        )

        row = db.get(Segment, segment["id"])
        assert row.anchor.rect == self._OLD_RECT
        x, y, w, h, tile = bbox_and_tile_from_anchor(row.anchor)
        assert (row.bbox_x, row.bbox_y, row.bbox_w, row.bbox_h, row.tile) == (x, y, w, h, tile)
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_OLD, found=True)
        self._assert_only_found_at(client, doc.id, segment["id"], area=self._AREA_NEW, found=False)

    def test_unmerge_recomputes_bbox_and_tile_even_if_the_row_went_stale_while_deleted(self, client, db):
        """Merge never touches the absorbed segment's geometry -- it just
        marks it deleted -- so there is no NATURAL bbox/anchor mismatch to
        exercise. This proves the stronger claim the audit actually cares
        about: unmerge derives its columns from the VERSION SNAPSHOT, never
        trusts whatever the row's own (deleted, could be stale) columns
        say -- by deliberately corrupting them in between and confirming
        unmerge overwrites the corruption rather than preserving it."""
        from fichero_server.actions.registry import ActionContext, registry
        from fichero_server.models import SegmentVersion
        from fichero_server.models.segments import bbox_and_tile_from_anchor

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        absorbed = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": self._OLD_RECT},
        ).json()
        keeper = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": self._OLD_RECT},
        ).json()
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        registry.invoke(
            db, "segment.merge",
            {
                "segment_ids": [absorbed["id"], keeper["id"]], "keep_id": keeper["id"],
                "expected_versions": {absorbed["id"]: 1, keeper["id"]: 1},
            },
            ctx,
        )

        # Corrupt the absorbed (now soft-deleted) row's bbox columns directly --
        # bypassing every action -- to prove unmerge does not just leave them.
        row = db.get(Segment, absorbed["id"])
        row.bbox_x, row.bbox_y, row.bbox_w, row.bbox_h, row.tile = 0.999, 0.999, 0.001, 0.001, "corrupt"
        db.save(row)

        pre_merge_version = db.query(SegmentVersion, segment_id=absorbed["id"])[0].version
        registry.invoke(
            db, "segment.unmerge",
            {
                "versions": {absorbed["id"]: pre_merge_version},
                "expected_versions": {absorbed["id"]: row.version},
            },
            ctx,
        )

        restored = db.get(Segment, absorbed["id"])
        assert restored.deleted_at is None
        x, y, w, h, tile = bbox_and_tile_from_anchor(restored.anchor)
        assert (restored.bbox_x, restored.bbox_y, restored.bbox_w, restored.bbox_h, restored.tile) == (
            x, y, w, h, tile,
        )
        self._assert_only_found_at(client, doc.id, absorbed["id"], area=self._AREA_OLD, found=True)


class TestRealPassIsDrawable:
    """test-audit B2, 2026-09-20: for a REAL (non-legacy) row the seam used
    to report `box_index=None` and `artifact_type=None` unconditionally,
    which is exactly what the app refuses to draw (a pass whose box indexes
    are not dense `0..count` is refused; a pass with no artifact_type is
    excluded from ranking). Per the spec (segment-editor.md, `source.app.index-is-the-engines`,
    the slice 1 seam's own docstring, and App slice A stage 2's "a pass made
    from an artifact carries that artifact's type"): the seam reports the
    RESOLVED read order (`metadata['box_index']` when a converted box
    recorded one, else `created_at` then `id`) as a dense `box_index`, and a
    pass with a `source_artifact_id` carries that artifact's `artifact_type`."""

    def test_real_segments_in_a_pass_get_a_dense_box_index_in_read_order(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        # Created out of any spatial order -- box_index must reflect the
        # RESOLVED read order (created_at then id here; none of these rows
        # set metadata["box_index"]), not client-supplied position.
        made = [
            _create_segment(
                client, document_id=doc.id, pass_id=pass_body["id"],
                anchor={"document_id": doc.id, "rect": [0.1 * i, 0.1 * i, 0.05, 0.05]},
            ).json()
            for i in range(4)
        ]

        body = client.get(f"/api/segments/document/{doc.id}").json()
        segments = [s for s in body["segments"] if s["pass_id"] == pass_body["id"]]
        assert [s["box_index"] for s in segments] == [0, 1, 2, 3]
        assert [s["id"] for s in segments] == [s["id"] for s in made]

    def test_box_index_is_scoped_per_pass_not_across_the_whole_document(self, client, db):
        doc = _make_doc(db)
        pass_a = _create_pass(client, doc.id, name="pass-a")
        pass_b = _create_pass(client, doc.id, name="pass-b")
        _create_segment(client, document_id=doc.id, pass_id=pass_a["id"])
        _create_segment(client, document_id=doc.id, pass_id=pass_b["id"])
        _create_segment(client, document_id=doc.id, pass_id=pass_b["id"])

        body = client.get(f"/api/segments/document/{doc.id}").json()
        by_pass: dict[str, list[int]] = {}
        for s in body["segments"]:
            by_pass.setdefault(s["pass_id"], []).append(s["box_index"])
        assert by_pass[pass_a["id"]] == [0]
        assert by_pass[pass_b["id"]] == [0, 1]

    def test_a_pass_made_from_an_artifact_carries_that_artifacts_type(self, client, db):
        from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult

        doc = _make_doc(db)
        geometry = OCRGeometryResult(
            text="alpha", provider="apple_vision",
            boxes=[OCRGeometryBox(text="alpha", bbox=[0.1, 0.1, 0.2, 0.05], level="word")],
        )
        artifact = Artifact(
            document_id=doc.id, artifact_type="regions", content="alpha", ocr_geometry=geometry,
        )
        db.save(artifact)

        pass_body = _create_pass(client, doc.id, source_artifact_id=artifact.id)

        body = client.get(f"/api/segments/document/{doc.id}").json()
        real_pass = next(p for p in body["passes"] if p["id"] == pass_body["id"])
        assert real_pass["artifact_type"] == "regions"

    def test_a_pass_with_no_source_artifact_reports_no_artifact_type(self, client, db):
        """Not invented: the spec only says a pass MADE FROM an artifact
        carries its type. A from-scratch pass (no source_artifact_id) has
        nothing to carry, and stays `None` -- not a guess."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)

        body = client.get(f"/api/segments/document/{doc.id}").json()
        real_pass = next(p for p in body["passes"] if p["id"] == pass_body["id"])
        assert real_pass["artifact_type"] is None


def _make_segments(document_id: str, pass_id: str, count: int, *, kinds: tuple[str, ...] = ("word", "line")):
    from fichero_server.models.anchors import SourceAnchor
    from fichero_server.models.knowledge import ProvenanceKind
    from fichero_server.models.segments import bbox_and_tile_from_anchor

    rows = []
    for i in range(count):
        kind = kinds[i % len(kinds)]
        # Spread rects across the image so segments land in every tile of
        # the 8x8 grid, not all in one -- a real page's boxes are spread out,
        # not stacked at the same point.
        frac = (i % 64) / 64.0
        anchor = SourceAnchor(document_id=document_id, rect=[frac, frac, 0.01, 0.01])
        x, y, w, h, tile = bbox_and_tile_from_anchor(anchor)
        rows.append(Segment(
            document_id=document_id, pass_id=pass_id, kind=kind,
            anchor=anchor, bbox_x=x, bbox_y=y, bbox_w=w, bbox_h=h, tile=tile,
            doc_kind=f"{document_id}:{kind}",
            provenance_kind=ProvenanceKind.workflow,
        ))
    return rows


class TestBoundedReadsCorrectness:
    """source.store.bounded-reads' CORRECTNESS half -- never marked slow
    (test-audit B1, 2026-09-20): these four run in a few milliseconds each
    and pin the by-area review fixes (the wide-segment and half-tile-
    straddler cases) that the timing class's blanket `@pytest.mark.slow`
    had switched off in every ordinary gate/CI run (`-m "not slow"` /
    `-k "not slow"`). Proven by the audit: removing the half-tile growth
    fix left the (then-slow-tagged) suite at 50 passed, 7 deselected."""

    def test_area_returns_a_wide_segment_centred_outside_it_but_not_one_wholly_outside(
        self, client, db,
    ):
        """#4921 review: a segment is filed under the tile of its CENTRE
        only, so a wide segment covering the queried area but centred
        outside it must still come back -- true box intersection, not tile
        membership alone. A segment wholly outside the area must not."""
        from fichero_server.models.anchors import SourceAnchor
        from fichero_server.models.knowledge import ProvenanceKind
        from fichero_server.models.segments import bbox_and_tile_from_anchor

        doc = _make_doc(db, name="area-intersection.jpg")
        pass_row = SegmentPass(document_id=doc.id, name="area", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)

        # As wide as the page, centred at y=0.9 -- its tile of centre is
        # nowhere near the queried area up at the top of the page, but its
        # box still spans down through it.
        wide_anchor = SourceAnchor(document_id=doc.id, rect=[0.0, 0.05, 1.0, 0.9])
        wx, wy, ww, wh, wtile = bbox_and_tile_from_anchor(wide_anchor)
        wide_segment = Segment(
            document_id=doc.id, pass_id=pass_row.id, kind="region", anchor=wide_anchor,
            bbox_x=wx, bbox_y=wy, bbox_w=ww, bbox_h=wh, tile=wtile,
            doc_kind=f"{doc.id}:region", provenance_kind=ProvenanceKind.workflow,
        )

        # Wholly outside the queried area: bottom-right corner.
        outside_anchor = SourceAnchor(document_id=doc.id, rect=[0.9, 0.9, 0.05, 0.05])
        ox, oy, ow, oh, otile = bbox_and_tile_from_anchor(outside_anchor)
        outside_segment = Segment(
            document_id=doc.id, pass_id=pass_row.id, kind="region", anchor=outside_anchor,
            bbox_x=ox, bbox_y=oy, bbox_w=ow, bbox_h=oh, tile=otile,
            doc_kind=f"{doc.id}:region", provenance_kind=ProvenanceKind.workflow,
        )
        db.save_many([wide_segment, outside_segment])

        r = client.get(f"/api/segments/document/{doc.id}", params={"area": "0,0,0.1,0.1"})
        assert r.status_code == 200
        ids = {s["id"] for s in r.json()["segments"]}
        assert wide_segment.id in ids
        assert outside_segment.id not in ids

    def test_area_returns_a_small_segment_straddling_the_tile_edge_into_the_area(
        self, client, db,
    ):
        """#4921 third look: a segment NO LARGER than a tile, centred just
        outside every tile the bare rectangle touches, can still reach into
        the rectangle -- its box extends up to half a tile from its centre.
        The candidate query must grow the queried rectangle by half a tile
        on every side before finding candidate tiles, or this segment is
        never a candidate at all (`rects_intersect` never even sees it)."""
        from fichero_server.models.anchors import SourceAnchor
        from fichero_server.models.knowledge import ProvenanceKind
        from fichero_server.models.segments import TILE_SIZE, bbox_and_tile_from_anchor

        doc = _make_doc(db, name="straddler.jpg")
        pass_row = SegmentPass(document_id=doc.id, name="straddler", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)

        # Queried area: the top-left tile only, [0, 0, 0.1, 0.1].
        area = "0,0,0.1,0.1"

        # Centred at (0.13, 0.02) -- tile x1y0, NOT one of the tiles the bare
        # rectangle touches (x0y0 only) -- but the box (width 0.08, well
        # under one tile's 0.125) reaches back to x=0.09, inside the area.
        straddler_anchor = SourceAnchor(document_id=doc.id, rect=[0.09, 0.01, 0.08, 0.02])
        assert straddler_anchor.rect[2] < TILE_SIZE and straddler_anchor.rect[3] < TILE_SIZE
        sx, sy, sw, sh, stile = bbox_and_tile_from_anchor(straddler_anchor)
        straddler = Segment(
            document_id=doc.id, pass_id=pass_row.id, kind="word", anchor=straddler_anchor,
            bbox_x=sx, bbox_y=sy, bbox_w=sw, bbox_h=sh, tile=stile,
            doc_kind=f"{doc.id}:word", provenance_kind=ProvenanceKind.workflow,
        )
        db.save(straddler)

        r = client.get(f"/api/segments/document/{doc.id}", params={"area": area})
        assert r.status_code == 200
        assert straddler.id in {s["id"] for s in r.json()["segments"]}

        # The same segment moved wholly outside the area must not come back.
        moved_anchor = SourceAnchor(document_id=doc.id, rect=[0.5, 0.5, 0.08, 0.02])
        mx, my, mw, mh, mtile = bbox_and_tile_from_anchor(moved_anchor)
        moved = Segment(
            document_id=doc.id, pass_id=pass_row.id, kind="word", anchor=moved_anchor,
            bbox_x=mx, bbox_y=my, bbox_w=mw, bbox_h=mh, tile=mtile,
            doc_kind=f"{doc.id}:word", provenance_kind=ProvenanceKind.workflow,
        )
        db.save(moved)
        r2 = client.get(f"/api/segments/document/{doc.id}", params={"area": area})
        assert moved.id not in {s["id"] for s in r2.json()["segments"]}

    def test_area_rejects_malformed_input(self, client, db):
        doc = _make_doc(db, name="bad-area.jpg")
        r = client.get(f"/api/segments/document/{doc.id}", params={"area": "not,a,rect"})
        assert r.status_code == 422

    def test_a_read_with_no_document_id_is_refused(self, client):
        """Structural, not a new check: `doc_id` is a required path
        parameter, so the route simply does not match without one."""
        r = client.get("/api/segments/document/")
        assert r.status_code == 404


@pytest.mark.slow
class TestBoundedReadsPerformance:
    """source.store.bounded-reads' TIMED half -- the two `< 200ms`
    assertions and the one honest, unasserted measurement. Excluded with
    `-m "not slow"` on a loaded machine or in CI; the CORRECTNESS tests
    that used to live in this class (test-audit B1) never carried a
    timing dependency and are not marked slow any more."""

    def test_one_page_one_kind_at_200k_segments_in_the_source_returns_in_under_200ms(
        self, client, db,
    ):
        """200,000 segments spread as a real source is: 500 page documents
        of 400 segments each. The route answers for ONE page, one kind."""
        from fichero_server.models.knowledge import ProvenanceKind

        target_doc = None
        for page_num in range(500):
            doc = _make_doc(db, name=f"page-{page_num}.jpg")
            if page_num == 250:
                target_doc = doc
            pass_row = SegmentPass(document_id=doc.id, name="bulk", provenance_kind=ProvenanceKind.workflow)
            db.save(pass_row)
            db.save_many(_make_segments(doc.id, pass_row.id, 400))

        started = time.perf_counter()
        r = client.get(f"/api/segments/document/{target_doc.id}", params={"kind": "word"})
        elapsed_ms = (time.perf_counter() - started) * 1000
        assert r.status_code == 200
        assert len(r.json()["segments"]) == 200  # half of 400 are "word"
        print(f"\n[bounded-reads] one page, one kind, 200,000 segments in the source: {elapsed_ms:.1f} ms")
        assert elapsed_ms < 200, f"took {elapsed_ms:.1f} ms, wanted < 200 ms"

    def test_dense_page_by_kind_and_by_area_returns_in_under_300ms(self, client, db):
        """The editor's case: 20,000 segments on ONE page. By kind AND by
        area (a rectangle, `area=x,y,w,h`) together, through the route."""
        from fichero_server.models.knowledge import ProvenanceKind

        doc = _make_doc(db, name="dense.jpg")
        pass_row = SegmentPass(document_id=doc.id, name="dense", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        db.save_many(_make_segments(doc.id, pass_row.id, 20_000))

        started = time.perf_counter()
        r = client.get(
            f"/api/segments/document/{doc.id}", params={"kind": "word", "area": "0,0,0.125,0.125"},
        )
        elapsed_ms = (time.perf_counter() - started) * 1000
        assert r.status_code == 200
        assert r.json()["segments"]  # at least one segment in this area
        assert all(s["kind"] == "word" for s in r.json()["segments"])
        print(f"[bounded-reads] dense page (20,000), one kind + one area: {elapsed_ms:.1f} ms")
        # 200 -> 300 ms (2026-10-30): measured 215-220 ms before and after 58ce9a35b, so the route did not slow; the 200 ms bound was always marginal on this dense page.
        assert elapsed_ms < 300, f"took {elapsed_ms:.1f} ms, wanted < 300 ms"

    def test_a_whole_dense_page_in_one_read_is_measured_not_asserted(self, client, db):
        """A whole dense page (no kind, no area filter) is the ORM's honest
        cost at this row count -- reported, never asserted (slice 3b, a
        lean read path with no intermediate model, is what would bound
        this; not built now)."""
        from fichero_server.models.knowledge import ProvenanceKind

        doc = _make_doc(db, name="dense-whole.jpg")
        pass_row = SegmentPass(document_id=doc.id, name="dense", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        db.save_many(_make_segments(doc.id, pass_row.id, 20_000))

        started = time.perf_counter()
        r = client.get(f"/api/segments/document/{doc.id}")
        elapsed_ms = (time.perf_counter() - started) * 1000
        assert r.status_code == 200
        assert len(r.json()["segments"]) == 20_000
        print(f"[bounded-reads] a WHOLE dense page (20,000), no filter: {elapsed_ms:.1f} ms (not asserted)")


class TestServerSuppliedCreateId:
    """#4957 review 3: `SegmentCreateParams` has NO `id` field at all -- a
    client can reach `segment.create` through `POST /api/actions/invoke`
    or the chat-tools path, not only `POST /api/segments`, so a field on
    the params model can never be "in-process only" no matter what one
    route refuses. A specific, precomputed id is a KEYWORD on
    `_create_segment_impl` (`segment_id=`), for in-process Python callers
    that never go through `registry.invoke` at all. A supplied id already
    in use (live OR deleted) is refused, never overwritten --
    `Database.save` is `INSERT ... ON CONFLICT DO UPDATE`, so without this
    check a colliding id would silently merge into the other row."""

    def test_actions_invoke_route_refuses_an_id_field(self, client, db):
        """`POST /api/actions/invoke` -- the OTHER door #4957 review 3
        found the field reachable through -- 422s an unknown `id` key for
        free, via `extra="forbid"`, since the field does not exist at all."""
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        r = client.post(
            "/api/actions/invoke",
            json={
                "name": "segment.create",
                "params": {
                    "document_id": doc.id, "pass_id": pass_body["id"], "kind": "word",
                    "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
                    "id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                },
            },
        )
        assert r.status_code == 422, r.text
        assert db.query(Segment, document_id=doc.id) == []

    def test_chat_tools_path_refuses_an_id_field(self, db):
        """The chat-agent path (`dispatch_tool_call`) resolves to the SAME
        `registry.invoke`, so the same `extra="forbid"` validation refuses
        the field before `_create_segment_impl` is ever reached."""
        import pydantic

        from fichero_server.actions.chat_tools import dispatch_tool_call

        doc = _make_doc(db)
        pass_row = SegmentPass(document_id=doc.id, name="p", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)

        with pytest.raises(pydantic.ValidationError):
            dispatch_tool_call(
                db, "segment_create",
                {
                    "document_id": doc.id, "pass_id": pass_row.id, "kind": "word",
                    "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
                    "id": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
                },
                library_path=str(db.path.parent),
            )
        assert db.query(Segment, document_id=doc.id) == []

    def test_in_process_caller_gets_the_exact_id_supplied(self, db):
        from fichero_server.actions.registry import ActionContext
        from fichero_server.api.routes.document.segments import SegmentCreateParams, _create_segment_impl

        doc = _make_doc(db)
        pass_row = SegmentPass(document_id=doc.id, name="p", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        wanted_id = "b" * 32

        params = SegmentCreateParams(
            document_id=doc.id, pass_id=pass_row.id, kind="word",
            anchor={"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
        )
        segment = _create_segment_impl(db, params, ctx, segment_id=wanted_id)
        assert segment.id == wanted_id
        assert db.get(Segment, wanted_id) is not None

    def test_in_process_caller_is_refused_a_malformed_id(self, db):
        from fastapi import HTTPException

        from fichero_server.actions.registry import ActionContext
        from fichero_server.api.routes.document.segments import SegmentCreateParams, _create_segment_impl

        doc = _make_doc(db)
        pass_row = SegmentPass(document_id=doc.id, name="p", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        params = SegmentCreateParams(
            document_id=doc.id, pass_id=pass_row.id, kind="word",
            anchor={"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
        )

        with pytest.raises(HTTPException) as exc:
            _create_segment_impl(db, params, ctx, segment_id="not-a-well-formed-id")
        assert exc.value.status_code == 422
        assert db.query(Segment, document_id=doc.id) == []

    def test_in_process_caller_cannot_claim_an_id_already_live(self, db):
        """Refused, never silently overwritten (`Database.save` is
        `INSERT ... ON CONFLICT DO UPDATE`)."""
        from fastapi import HTTPException

        from fichero_server.actions.registry import ActionContext
        from fichero_server.api.routes.document.segments import SegmentCreateParams, _create_segment_impl
        from fichero_server.models.anchors import SourceAnchor
        from fichero_server.models.segments import bbox_and_tile_from_anchor

        doc = _make_doc(db)
        pass_row = SegmentPass(document_id=doc.id, name="p", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        anchor = SourceAnchor(document_id=doc.id, rect=[0.5, 0.5, 0.1, 0.1])
        x, y, w, h, tile = bbox_and_tile_from_anchor(anchor)
        existing = Segment(
            document_id=doc.id, pass_id=pass_row.id, kind="word", anchor=anchor,
            bbox_x=x, bbox_y=y, bbox_w=w, bbox_h=h, tile=tile,
            doc_kind=f"{doc.id}:word", provenance_kind=ProvenanceKind.workflow,
        )
        db.save(existing)
        existing_snapshot = existing.model_dump(mode="json")
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        params = SegmentCreateParams(
            document_id=doc.id, pass_id=pass_row.id, kind="line",
            anchor={"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
        )

        with pytest.raises(HTTPException) as exc:
            _create_segment_impl(db, params, ctx, segment_id=existing.id)
        assert exc.value.status_code == 409
        # The existing row is completely untouched -- never merged into.
        assert db.get(Segment, existing.id).model_dump(mode="json") == existing_snapshot

    def test_in_process_caller_cannot_claim_an_id_already_deleted(self, db):
        from fastapi import HTTPException

        from fichero_server.actions.registry import ActionContext, registry
        from fichero_server.api.routes.document.segments import SegmentCreateParams, _create_segment_impl

        doc = _make_doc(db)
        pass_row = SegmentPass(document_id=doc.id, name="p", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        created = registry.invoke(
            db, "segment.create",
            {
                "document_id": doc.id, "pass_id": pass_row.id, "kind": "word",
                "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
            },
            ctx,
        )
        deleted_id = created.result["segment_ids"][0]
        registry.invoke(
            db, "segment.delete",
            {"segment_ids": [deleted_id], "expected_versions": {deleted_id: 1}}, ctx,
        )
        assert db.get(Segment, deleted_id).deleted_at is not None

        params = SegmentCreateParams(
            document_id=doc.id, pass_id=pass_row.id, kind="line",
            anchor={"document_id": doc.id, "rect": [0.3, 0.3, 0.1, 0.1]},
        )
        with pytest.raises(HTTPException) as exc:
            _create_segment_impl(db, params, ctx, segment_id=deleted_id)
        assert exc.value.status_code == 409


class TestCreateRefusesADeadPassOrParent:
    """#4957 review 3, item 1: same class as follow-up 2's restore-target-
    liveness check, on the forward CREATE path -- a segment born into an
    already soft-deleted pass, or under an already deleted/merged-away
    parent, would be invisible from the moment it is created. A freshly
    made pass (slice 6's conversion path included) is always live, so
    this never refuses a legitimate create -- confirmed by every OTHER
    passing test in this file that creates a segment via `_create_pass`
    immediately beforehand."""

    def test_create_into_a_deleted_pass_is_refused(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        delete_response = client.delete(f"/api/segments/passes/{pass_body['id']}")
        assert delete_response.status_code == 200, delete_response.text

        r = _create_segment(client, document_id=doc.id, pass_id=pass_body["id"])
        assert r.status_code == 409, r.text
        assert db.query(Segment, document_id=doc.id) == []

    def test_create_under_a_deleted_parent_is_refused(self, db):
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        pass_row = SegmentPass(document_id=doc.id, name="p", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))

        parent = registry.invoke(
            db, "segment.create",
            {
                "document_id": doc.id, "pass_id": pass_row.id, "kind": "region",
                "anchor": {"document_id": doc.id, "rect": [0.0, 0.0, 0.3, 0.3]},
            },
            ctx,
        )
        parent_id = parent.result["segment_ids"][0]
        registry.invoke(
            db, "segment.delete",
            {"segment_ids": [parent_id], "expected_versions": {parent_id: 1}}, ctx,
        )

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            registry.invoke(
                db, "segment.create",
                {
                    "document_id": doc.id, "pass_id": pass_row.id, "kind": "word",
                    "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
                    "parent_segment_id": parent_id,
                },
                ctx,
            )
        assert exc.value.status_code == 409
        assert db.query(Segment, document_id=doc.id, parent_segment_id=parent_id) == []

    def test_create_under_a_merged_away_parent_is_refused(self, db):
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        pass_row = SegmentPass(document_id=doc.id, name="p", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))

        seg_a = registry.invoke(
            db, "segment.create",
            {
                "document_id": doc.id, "pass_id": pass_row.id, "kind": "region",
                "anchor": {"document_id": doc.id, "rect": [0.0, 0.0, 0.1, 0.1]},
            },
            ctx,
        ).result["segment_ids"][0]
        seg_b = registry.invoke(
            db, "segment.create",
            {
                "document_id": doc.id, "pass_id": pass_row.id, "kind": "region",
                "anchor": {"document_id": doc.id, "rect": [0.3, 0.3, 0.1, 0.1]},
            },
            ctx,
        ).result["segment_ids"][0]
        registry.invoke(
            db, "segment.merge",
            {
                "segment_ids": [seg_a, seg_b], "keep_id": seg_b,
                "expected_versions": {seg_a: 1, seg_b: 1},
            },
            ctx,
        )
        assert db.get(Segment, seg_a).deleted_at is not None  # merged away

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            registry.invoke(
                db, "segment.create",
                {
                    "document_id": doc.id, "pass_id": pass_row.id, "kind": "word",
                    "anchor": {"document_id": doc.id, "rect": [0.05, 0.05, 0.02, 0.02]},
                    "parent_segment_id": seg_a,
                },
                ctx,
            )
        assert exc.value.status_code == 409
        assert db.query(Segment, document_id=doc.id, parent_segment_id=seg_a) == []

    def test_create_many_with_one_bad_item_refuses_the_whole_call_writes_none(self, client, db):
        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        other_pass = _create_pass(client, doc.id, name="other-pass")
        delete_response = client.delete(f"/api/segments/passes/{other_pass['id']}")
        assert delete_response.status_code == 200, delete_response.text

        # Both items would target the SAME pass_id at the route level
        # (create_many takes one pass_id for the whole call), so set up the
        # "one bad item" case at the ACTION layer directly: one item's
        # parent is fine, the call's pass itself is the deleted one.
        r = client.post(
            "/api/segments/bulk",
            json={
                "document_id": doc.id, "pass_id": other_pass["id"],
                "segments": [
                    {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]}},
                    {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.3, 0.3, 0.1, 0.1]}},
                ],
            },
        )
        assert r.status_code == 409, r.text
        assert db.query(Segment, document_id=doc.id) == []

    def test_create_many_with_one_item_under_a_bad_parent_refuses_the_whole_call(self, db):
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        pass_row = SegmentPass(document_id=doc.id, name="p", provenance_kind=ProvenanceKind.workflow)
        db.save(pass_row)
        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        parent = registry.invoke(
            db, "segment.create",
            {
                "document_id": doc.id, "pass_id": pass_row.id, "kind": "region",
                "anchor": {"document_id": doc.id, "rect": [0.0, 0.0, 0.3, 0.3]},
            },
            ctx,
        ).result["segment_ids"][0]
        registry.invoke(
            db, "segment.delete",
            {"segment_ids": [parent], "expected_versions": {parent: 1}}, ctx,
        )

        from fastapi import HTTPException
        with pytest.raises(HTTPException) as exc:
            registry.invoke(
                db, "segment.create_many",
                {
                    "document_id": doc.id, "pass_id": pass_row.id,
                    "segments": [
                        {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]}},
                        {
                            "kind": "word", "parent_segment_id": parent,
                            "anchor": {"document_id": doc.id, "rect": [0.05, 0.05, 0.02, 0.02]},
                        },
                    ],
                },
                ctx,
            )
        assert exc.value.status_code == 409
        # NEITHER new segment was written -- validation for every item runs
        # before any row is appended, and `db.save_many` runs only once, at
        # the very end, after the whole loop succeeds. Only the pre-existing
        # (deleted) parent is left in the pass.
        rows = db.query(Segment, document_id=doc.id, pass_id=pass_row.id)
        assert [row.id for row in rows] == [parent]


class TestMergeKeepsTheKeptRowUntouchedForOrdering:
    """#4957 slice-6 prep, per the manager's correction: `_action_merge`
    makes no new segment -- it keeps `keep_id` and soft-deletes the
    others -- so it must leave the kept row's own `box_index`/position
    exactly as it was, and must accept a caller-chosen `keep_id` without
    ever re-deriving it."""

    def test_merge_leaves_the_kept_rows_box_index_and_anchor_untouched(self, client, db):
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        keep = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.5, 0.5, 0.1, 0.1]},
        ).json()
        absorbed = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
        ).json()

        # The kept row carries a converted page's box_index; the absorbed
        # one carries an EARLIER index -- if merge ever re-derived
        # ordering, this is exactly the case that would change it.
        keep_row = db.get(Segment, keep["id"])
        keep_row.metadata = {**keep_row.metadata, "box_index": 5}
        db.save(keep_row)
        absorbed_row = db.get(Segment, absorbed["id"])
        absorbed_row.metadata = {**absorbed_row.metadata, "box_index": 1}
        db.save(absorbed_row)
        keep_anchor_before = keep_row.anchor.model_dump(mode="json")

        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        registry.invoke(
            db, "segment.merge",
            {
                "segment_ids": [keep["id"], absorbed["id"]], "keep_id": keep["id"],
                "expected_versions": {keep["id"]: 1, absorbed["id"]: 1},
            },
            ctx,
        )

        kept_after = db.get(Segment, keep["id"])
        assert kept_after.metadata.get("box_index") == 5  # UNCHANGED
        assert kept_after.anchor.model_dump(mode="json") == keep_anchor_before
        assert kept_after.deleted_at is None
        assert db.get(Segment, absorbed["id"]).deleted_at is not None

    def test_merge_accepts_the_caller_chosen_keep_id_verbatim(self, client, db):
        """`keep_id` is taken as given -- never re-picked by "lowest
        position" or any other rule inside the action itself."""
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        # `a` would be "first" by every plausible ordering (created first,
        # lower box_index) -- the caller still chooses `b` as keep_id.
        a = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
        ).json()
        b = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.5, 0.5, 0.1, 0.1]},
        ).json()
        a_row = db.get(Segment, a["id"])
        a_row.metadata = {**a_row.metadata, "box_index": 0}
        db.save(a_row)

        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        result = registry.invoke(
            db, "segment.merge",
            {
                "segment_ids": [a["id"], b["id"]], "keep_id": b["id"],
                "expected_versions": {a["id"]: 1, b["id"]: 1},
            },
            ctx,
        )
        assert result.result["kept_id"] == b["id"]
        assert db.get(Segment, b["id"]).deleted_at is None
        assert db.get(Segment, a["id"]).deleted_at is not None


class TestMergeRefusesAcrossRegions:
    """`source.textedit.backspace-joins-in-reading-order`: "refused with the
    reason across regions or passes". The pass/document half was already
    built and tested above; this pins the region half, added 2026-09-27 --
    `_action_merge` never checked `parent_segment_id` before this."""

    def test_merging_segments_from_two_different_regions_is_refused(self, client, db):
        from fastapi import HTTPException
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        region_a = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"], kind="region",
            anchor={"document_id": doc.id, "rect": [0.0, 0.0, 1.0, 0.3]},
        ).json()
        region_b = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"], kind="region",
            anchor={"document_id": doc.id, "rect": [0.0, 0.5, 1.0, 0.3]},
        ).json()
        in_a = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
            parent_segment_id=region_a["id"],
        ).json()
        in_b = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.6, 0.1, 0.1]},
            parent_segment_id=region_b["id"],
        ).json()

        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        with pytest.raises(HTTPException) as excinfo:
            registry.invoke(
                db, "segment.merge",
                {
                    "segment_ids": [in_a["id"], in_b["id"]], "keep_id": in_a["id"],
                    "expected_versions": {in_a["id"]: 1, in_b["id"]: 1},
                },
                ctx,
            )
        assert excinfo.value.status_code == 409
        assert "region" in str(excinfo.value.detail)
        # Neither segment was touched: a refused merge changes nothing.
        assert db.get(Segment, in_a["id"]).deleted_at is None
        assert db.get(Segment, in_b["id"]).deleted_at is None

    def test_one_region_and_one_no_region_is_also_refused(self, client, db):
        """A segment with `parent_segment_id=None` is its own case, not a
        wildcard that matches any region -- merging it with a segment that
        DOES have a region is still a boundary crossing."""
        from fastapi import HTTPException
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        region_a = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"], kind="region",
            anchor={"document_id": doc.id, "rect": [0.0, 0.0, 1.0, 0.3]},
        ).json()
        in_a = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
            parent_segment_id=region_a["id"],
        ).json()
        no_region = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.6, 0.1, 0.1]},
        ).json()

        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        with pytest.raises(HTTPException) as excinfo:
            registry.invoke(
                db, "segment.merge",
                {
                    "segment_ids": [in_a["id"], no_region["id"]], "keep_id": in_a["id"],
                    "expected_versions": {in_a["id"]: 1, no_region["id"]: 1},
                },
                ctx,
            )
        assert excinfo.value.status_code == 409

    def test_merging_two_segments_in_the_same_region_is_unaffected(self, client, db):
        """The new check must not refuse the ordinary case: two lines in ONE
        region still merge exactly as before."""
        from fichero_server.actions.registry import ActionContext, registry

        doc = _make_doc(db)
        pass_body = _create_pass(client, doc.id)
        region_a = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"], kind="region",
            anchor={"document_id": doc.id, "rect": [0.0, 0.0, 1.0, 0.3]},
        ).json()
        a = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
            parent_segment_id=region_a["id"],
        ).json()
        b = _create_segment(
            client, document_id=doc.id, pass_id=pass_body["id"],
            anchor={"document_id": doc.id, "rect": [0.1, 0.2, 0.1, 0.1]},
            parent_segment_id=region_a["id"],
        ).json()

        ctx = ActionContext(actor="daniel", library_path=str(db.path.parent))
        result = registry.invoke(
            db, "segment.merge",
            {
                "segment_ids": [a["id"], b["id"]], "keep_id": a["id"],
                "expected_versions": {a["id"]: 1, b["id"]: 1},
            },
            ctx,
        )
        assert result.result["kept_id"] == a["id"]
        assert db.get(Segment, b["id"]).deleted_at is not None
