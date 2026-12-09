"""Source-model slice 2 (#4920) — the change stream learns segment ids.

Engine half only: `ChangeEvent`/`emit_change` gain `segment_ids`/`pass_ids`,
`CHANGE_ID_LISTS` becomes the one place a new kind is declared, and every id
list is de-duplicated with order kept. Nothing emits a segment event yet —
no segment action exists until slice 4 — so there is no emitter to test here,
only the seam.

Spec: docs/contributor_manual/specs/source/build-notes-identity-and-storage.md,
"Slice 2 — the change stream names segments and passes". Each test names the
behaviour id it pins.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from _scan_files import scan_rglob
from pydantic import BaseModel

from fichero_server.actions.registry import (
    ActionContext,
    ActionRegistration,
    ChangeSpec,
    registry,
)
from fichero_server.api import change_stream
from fichero_server.api.change_stream import CHANGE_ID_LISTS, ChangeEvent, emit_change
from fichero_server.api.routes.system.activity import _change_event_to_activity_response

pytestmark = pytest.mark.source_model

#: Committed fixture the Swift-side contract test reads (app lane owns that
#: half). Not named in the build note, so placed under tests/contracts/ per
#: the manager's instruction, and reported.
FIXTURE_PATH = (
    Path(__file__).resolve().parents[2] / "contracts" / "change_event_all_id_lists.json"
)

#: Set to regenerate the committed fixture; unset (the normal case) compares
#: against it instead of writing, so a stale committed copy FAILS rather than
#: being silently overwritten (review fix 1, slice-2-engine-review.md).
_REGENERATE_ENV = "FICHERO_REGENERATE_CONTRACT_FIXTURES"
_REGENERATE_CMD = (
    f"{_REGENERATE_ENV}=1 pytest "
    "fichero-server/tests/unit/api/test_change_stream_segment_ids.py"
    "::TestCrossLanguageContractFixture -q"
)


def _build_fixture_event() -> ChangeEvent:
    """Deterministic contract fixture: a FIXED timestamp and fixed ids
    generated from `CHANGE_ID_LISTS`, never a real one -- a real timestamp
    would dirty the tree on every run and a stale committed fixture would
    never fail anywhere."""
    payload = {name: [f"{name}-fixture"] for name in CHANGE_ID_LISTS}
    return ChangeEvent(
        type="test.contract_fixture", ts="2026-01-01T00:00:00+00:00", **payload
    )


class TestChangeIdListsTuple:
    def test_declares_every_old_kind_plus_segment_pass_and_the_row_domains(self):
        """source.events.segment-ids. `CHANGE_ID_LISTS` is the one place a
        new kind is added -- pin its membership so nobody edits `emit_change`
        by hand again without also touching the tuple."""
        assert CHANGE_ID_LISTS == (
            "entity_ids", "claim_ids", "document_ids", "artifact_ids",
            "citation_ids", "reference_ids", "interpretation_ids",
            "segment_ids", "pass_ids",
            "note_ids", "annotation_ids", "action_ids", "research_ids",
        )

    def test_tuple_matches_changeevent_changespec_and_emit_change_exactly(self):
        """Review follow-up (3): a name in the tuple missing from
        `ChangeEvent`, `ChangeSpec` or `emit_change`'s keywords raises inside
        `emit_change`'s `except Exception` and silently stops EVERY change
        event. Pin the alignment directly rather than trust the round trip
        to notice."""
        import dataclasses
        import inspect

        event_id_fields = {
            name for name in ChangeEvent.model_fields if name.endswith("_ids")
        }
        # `target_ids` also ends `_ids` but is NOT a CHANGE_ID_LISTS kind --
        # it populates ActionResult.changed_domains / the audit row, never
        # emit_change. Excluded deliberately, not missed.
        spec_id_fields = {
            f.name
            for f in dataclasses.fields(ChangeSpec)
            if f.name.endswith("_ids") and f.name != "target_ids"
        }
        emit_change_id_kwargs = {
            name
            for name in inspect.signature(emit_change).parameters
            if name.endswith("_ids")
        }

        assert set(CHANGE_ID_LISTS) == event_id_fields
        assert set(CHANGE_ID_LISTS) == spec_id_fields
        assert set(CHANGE_ID_LISTS) == emit_change_id_kwargs


class TestRoundTripEveryDeclaredKindBothPaths:
    def test_every_kind_reaches_the_direct_stream_and_the_activity_fold(self, monkeypatch):
        """source.events.segment-ids. One round trip per declared kind,
        through BOTH paths: the direct-stream subscriber (`_change_hub.emit`)
        and the activity fold (`_change_event_to_activity_response`). Iterates
        `CHANGE_ID_LISTS`, so a kind added later is covered with no test edit —
        closing the four-site silent-omission class from the recon."""
        for name in CHANGE_ID_LISTS:
            captured: list[ChangeEvent] = []
            monkeypatch.setattr(
                change_stream._change_hub,
                "emit",
                lambda lib, event: captured.append(event) or 1,
            )

            emit_change(
                "/lib/A.fichero",
                type="test.changed",
                **{name: [f"{name}-1"]},
            )

            assert len(captured) == 1, name
            event = captured[0]
            assert getattr(event, name) == [f"{name}-1"], name
            # every OTHER declared list stays empty -- one kind at a time
            for other in CHANGE_ID_LISTS:
                if other != name:
                    assert getattr(event, other) == [], (name, other)

            activity = _change_event_to_activity_response(event)
            assert json.loads(activity.metadata[name]) == [f"{name}-1"], name


class TestChangeSpecReachesSubscriber:
    @pytest.fixture
    def dummy_segment_action(self):
        """A throwaway action whose ChangeSpec carries segment_ids/pass_ids —
        this is the test that would have failed against the OLD hand-written
        keyword list in `_emit` (they were not in it at all)."""
        name = "test.dummy_segment_change"

        def _execute(db, params: BaseModel, ctx: ActionContext):
            return (
                {"ok": True},
                ChangeSpec(
                    domains=["test"],
                    emit_type="test.segment_changed",
                    segment_ids=["seg-1"],
                    pass_ids=["pass-1"],
                ),
            )

        class _Params(BaseModel):
            pass

        registry.register(
            ActionRegistration(
                name=name, params_model=_Params, execute=_execute,
                domains=["test"], undoable=False,
            )
        )
        yield name
        registry._actions.pop(name, None)

    def test_changespec_segment_and_pass_ids_reach_the_subscriber(
        self, db, dummy_segment_action, monkeypatch,
    ):
        """source.events.segment-ids."""
        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            "fichero_server.api.change_stream.emit_change",
            lambda *a, **k: captured.append(k),
        )
        ctx = ActionContext(actor="ui", library_path="/lib/test.fichero")
        registry.invoke(db, dummy_segment_action, {}, ctx)

        assert len(captured) == 1
        assert captured[0]["segment_ids"] == ["seg-1"]
        assert captured[0]["pass_ids"] == ["pass-1"]


class TestDeduplicationKeepsOrder:
    @pytest.mark.parametrize("list_name", ["segment_ids", "document_ids"])
    def test_dedupe_first_occurrence_wins_never_sorted(self, monkeypatch, list_name):
        """source.events.segment-ids. Ruled 2026-09-20: de-duplicated, order
        kept (first occurrence wins), never sorted -- for a NEW list
        (segment_ids) and an OLD one (document_ids), same rule."""
        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            change_stream._change_hub,
            "emit",
            lambda lib, event: captured.append(event) or 1,
        )

        emit_change("/lib/A.fichero", type="test.changed", **{list_name: ["b", "a", "b", "c"]})

        assert getattr(captured[0], list_name) == ["b", "a", "c"]


class TestOldEventStillDecodes:
    def test_event_with_neither_new_key_still_decodes(self):
        """source.events.segment-ids. An event serialised before this change
        (no segment_ids/pass_ids key) still decodes -- engine side."""
        old_shape = {"type": "entity.updated", "entity_ids": ["e1"]}
        event = ChangeEvent.model_validate(old_shape)
        assert event.segment_ids == []
        assert event.pass_ids == []


class TestSegmentIdsAloneDoNotPopulateDocumentIds:
    def test_only_segment_ids_set_leaves_document_ids_empty(self, monkeypatch):
        """source.events.segment-ids. The stream must not guess: a later
        slice decides to send both."""
        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            change_stream._change_hub,
            "emit",
            lambda lib, event: captured.append(event) or 1,
        )

        emit_change("/lib/A.fichero", type="test.changed", segment_ids=["seg-1"])

        assert captured[0].segment_ids == ["seg-1"]
        assert captured[0].document_ids == []


class TestSegmentEventsSeenWorking:
    """The honest POSITIVE (source.events.segment-ids): slice 3's actions
    now emit real segment/pass ids, through both the direct stream and the
    activity fold -- replacing the prior honest negative, which correctly
    started failing the day `segment.create` began emitting, exactly as its
    own docstring said it would."""

    def _make_doc(self, db):
        from fichero_server.models import Document, DocType, FileType, Status

        doc = Document(
            name="p.jpg", doc_type=DocType.file, file_type=FileType.image,
            path="/p.jpg", status=Status.completed,
        )
        db.save(doc)
        return doc

    def test_pass_create_emits_pass_ids_and_document_ids(self, client, db, monkeypatch):
        doc = self._make_doc(db)
        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            change_stream._change_hub, "emit",
            lambda lib, event: captured.append(event) or 1,
        )

        r = client.post("/api/segments/passes", json={"document_id": doc.id, "name": "n"})
        assert r.status_code == 200, r.text
        pass_id = r.json()["id"]

        events = [e for e in captured if e.type == "pass.created"]
        assert len(events) == 1
        assert events[0].pass_ids == [pass_id]
        assert events[0].document_ids == [doc.id]
        assert events[0].segment_ids == []

        activity = _change_event_to_activity_response(events[0])
        assert json.loads(activity.metadata["pass_ids"]) == [pass_id]
        assert json.loads(activity.metadata["document_ids"]) == [doc.id]

    def test_segment_create_emits_segment_and_pass_ids(self, client, db, monkeypatch):
        doc = self._make_doc(db)
        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            change_stream._change_hub, "emit",
            lambda lib, event: captured.append(event) or 1,
        )

        pass_id = client.post(
            "/api/segments/passes", json={"document_id": doc.id, "name": "n"},
        ).json()["id"]
        r = client.post("/api/segments", json={
            "document_id": doc.id, "pass_id": pass_id, "kind": "word",
            "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]},
        })
        assert r.status_code == 200, r.text
        segment_id = r.json()["id"]

        events = [e for e in captured if e.type == "segment.created"]
        assert len(events) == 1
        assert events[0].segment_ids == [segment_id]
        assert events[0].pass_ids == [pass_id]
        assert events[0].document_ids == [doc.id]

        activity = _change_event_to_activity_response(events[0])
        assert json.loads(activity.metadata["segment_ids"]) == [segment_id]
        assert json.loads(activity.metadata["pass_ids"]) == [pass_id]

    def test_segment_create_many_emits_every_id_deduplicated_in_order(self, client, db, monkeypatch):
        doc = self._make_doc(db)
        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            change_stream._change_hub, "emit",
            lambda lib, event: captured.append(event) or 1,
        )

        pass_id = client.post(
            "/api/segments/passes", json={"document_id": doc.id, "name": "n"},
        ).json()["id"]
        r = client.post("/api/segments/bulk", json={
            "document_id": doc.id, "pass_id": pass_id,
            "segments": [
                {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.1, 0.1, 0.1, 0.1]}},
                {"kind": "word", "anchor": {"document_id": doc.id, "rect": [0.3, 0.3, 0.1, 0.1]}},
            ],
        })
        assert r.status_code == 200, r.text
        segment_ids = [s["id"] for s in r.json()["segments"]]
        assert len(segment_ids) == 2

        events = [e for e in captured if e.type == "segment.created"]
        assert len(events) == 1
        assert events[0].segment_ids == segment_ids  # order preserved, both unique
        assert events[0].pass_ids == [pass_id]
        assert events[0].document_ids == [doc.id]

    def test_pass_delete_emits_pass_ids(self, client, db, monkeypatch):
        doc = self._make_doc(db)
        pass_id = client.post(
            "/api/segments/passes", json={"document_id": doc.id, "name": "n"},
        ).json()["id"]

        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            change_stream._change_hub, "emit",
            lambda lib, event: captured.append(event) or 1,
        )
        r = client.delete(f"/api/segments/passes/{pass_id}")
        assert r.status_code == 200, r.text

        events = [e for e in captured if e.type == "pass.deleted"]
        assert len(events) == 1
        assert events[0].pass_ids == [pass_id]
        assert events[0].document_ids == [doc.id]

    def test_reading_the_seam_emits_nothing(self, client, db, monkeypatch):
        """The smaller negative kept alongside the positives: a READ emits
        no change event at all."""
        doc = self._make_doc(db)
        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            change_stream._change_hub, "emit",
            lambda lib, event: captured.append(event) or 1,
        )

        r = client.get(f"/api/segments/document/{doc.id}")
        assert r.status_code == 200
        assert captured == []


class TestCrossLanguageContractFixture:
    """The engine half of the cross-language contract test (the build note's
    last bullet). The committed fixture is what the Swift side reads; the
    Swift-side decode test is the app lane's, not written here.

    Writing only happens under `FICHERO_REGENERATE_CONTRACT_FIXTURES=1`.
    A normal run COMPARES against the committed file and fails, naming the
    regenerate command, if it is stale -- it never rewrites it."""

    def test_fixture_matches_change_id_lists_or_says_how_to_regenerate(self):
        expected = _build_fixture_event().model_dump_json(indent=2) + "\n"

        if os.environ.get(_REGENERATE_ENV):
            FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
            FIXTURE_PATH.write_text(expected, encoding="utf-8")
            pytest.skip(f"regenerated {FIXTURE_PATH}")

        if not FIXTURE_PATH.exists():
            pytest.fail(f"{FIXTURE_PATH} is missing. Regenerate with:\n  {_REGENERATE_CMD}")

        actual = FIXTURE_PATH.read_text(encoding="utf-8")
        assert actual == expected, (
            "committed fixture is stale (CHANGE_ID_LISTS changed since it was "
            f"generated). Regenerate with:\n  {_REGENERATE_CMD}"
        )

        # Prove the fixture is exactly what a Swift decode test needs: every
        # declared list present and non-empty.
        written = json.loads(actual)
        for name in CHANGE_ID_LISTS:
            assert written[name], name


#: The list a `<domain>.<verb>` event fills, per domain (#4427,
#: `observable.change-events-carry-item-ids`).
DOMAIN_ID_LIST = {
    "artifact": "artifact_ids",
    "note": "note_ids",
    "annotation": "annotation_ids",
    "action": "action_ids",
    "research": "research_ids",
    "claim": "claim_ids",
    "citation": "citation_ids",
    "reference": "reference_ids",
    "interpretation": "interpretation_ids",
}


#: A claim-suppression rule hides claims at read time and changes no claim row, so
#: its `claim.updated` has no claim id to name.
EXEMPT_FILES = {"api/routes/kg/curation_rules.py"}


def _emitters_missing_their_list() -> list[str]:
    """Every `emit_change(...)` / `ChangeSpec(...)` call whose literal event type
    names a domain in `DOMAIN_ID_LIST` and passes no keyword for that domain's list."""
    import ast

    root = Path(change_stream.__file__).resolve().parents[1]
    missing: list[str] = []
    for path in sorted(scan_rglob(root, "*.py")):
        if str(path.relative_to(root)) in EXEMPT_FILES:
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = getattr(func, "id", getattr(func, "attr", None))
            if name not in ("emit_change", "ChangeSpec"):
                continue
            keywords = {k.arg: k.value for k in node.keywords if k.arg}
            type_node = keywords.get("type") or keywords.get("emit_type")
            if type_node is None or any(k.arg is None for k in node.keywords):
                continue
            literals: list[str] = []
            for sub in ast.walk(type_node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    literals.append(sub.value)
                elif isinstance(sub, ast.JoinedStr):
                    literals.append(
                        "".join(v.value for v in sub.values if isinstance(v, ast.Constant))
                    )
            for literal in literals:
                list_name = DOMAIN_ID_LIST.get(literal.split(".")[0])
                if list_name and list_name not in keywords:
                    missing.append(f"{path.relative_to(root)}:{node.lineno} {literal} lacks {list_name}")
    return sorted(set(missing))


class TestNoteAndActionRoutesNameTheirRows:
    """POST /api/notes and POST /api/actions emit events whose id lists name
    the created row (observable.change-events-carry-item-ids)."""

    def _capture(self, monkeypatch) -> list[ChangeEvent]:
        captured: list[ChangeEvent] = []
        monkeypatch.setattr(
            change_stream._change_hub, "emit",
            lambda lib, event: captured.append(event) or 1,
        )
        return captured

    def test_note_create_names_the_note(self, client, monkeypatch):
        captured = self._capture(monkeypatch)
        r = client.post("/api/notes", json={"title": "t", "body": "b", "kind": "zettel"})
        assert r.status_code == 200, r.text
        events = [e for e in captured if e.type == "note.created"]
        assert len(events) == 1
        assert events[0].note_ids == [r.json()["id"]]

    def test_action_create_names_the_action(self, client, monkeypatch):
        captured = self._capture(monkeypatch)
        r = client.post("/api/actions", json={
            "name": "A", "description": "d", "category": "custom", "tags": [],
            "icon": "square", "node_template": {}, "nodes": [], "edges": [], "author": "",
        })
        assert r.status_code == 200, r.text
        events = [e for e in captured if e.type == "action.created"]
        assert len(events) == 1
        assert events[0].action_ids == [r.json()["id"]]


class TestEveryEmitterOfADomainFillsItsList:
    def test_every_literal_domain_event_passes_its_domains_id_list(self):
        """observable.change-events-carry-item-ids. A store of a domain updates the
        rows an event names; an emitter that names none leaves it nothing to update."""
        assert _emitters_missing_their_list() == []

    def test_the_domain_map_names_only_declared_lists(self):
        assert set(DOMAIN_ID_LIST.values()) <= set(CHANGE_ID_LISTS)
