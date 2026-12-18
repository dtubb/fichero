"""A page's flow continuations are listed, re-pointed and ended (#7109).

Spec: docs/contributor_manual/specs/source/segment-editor-crud.md --
`source.editor.orders.flows-listed-changed-and-removed`.

WHY: the Manage Orders sheet's Flows section shows where a flow crosses from one page to the next and lets a
person move or end the crossing. If this regresses, a crossing is invisible from the page it arrives on, a
change leaves a flow holding one segment twice or crossing onto its own page, or an undo loses the entries
a removal took.

Through the app's route, the audited `reading_order.flow_*` actions and the real undo route.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import registry
from fichero_server.models.reading_orders import ReadingOrderEntry
from tests.unit.api.test_flows_that_could_continue_onto_a_page import PERSON, _flow, _source
from tests.unit.api.test_segments_multiuser_access import (  # noqa: F401  (fixtures)
    _grant_role, _make_segment, _override, multiuser_client, users,
)

pytestmark = pytest.mark.source_model


def _listed(client, page_id, headers=None):
    response = client.get(f"/api/reading-orders/flows/document/{page_id}", headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def _invoke(db, action_name, /, **params):
    return registry.invoke(db, action_name, params, PERSON)


def _refused(db, action_name, /, **params) -> HTTPException:
    with pytest.raises(HTTPException) as refusal:
        _invoke(db, action_name, **params)
    return refusal.value


def _undo(client, done):
    undone = client.post(f"/api/actions/audit/{done.audit_id}/undo")
    assert undone.status_code == 200, undone.text


def _entry_of(db, order_id, segment):
    return next(row for row in db.query(ReadingOrderEntry, order_id=order_id) if row.segment_id == segment.id)


def _letter(db):
    """Three pages; page 1 has two words, pages 2 and 3 have one each. A flow runs a1 -> b1."""
    _doc, [(p1, r1, a1), (p2, r2, b1), (p3, r3, c1)] = _source(db, "Letter", ["3r", "3v", "4r"])
    a2 = _make_segment(db, document_id=p1.id, pass_id=r1.id, rect=[0.1, 0.3, 0.5, 0.04])
    b2 = _make_segment(db, document_id=p2.id, pass_id=r2.id, rect=[0.1, 0.3, 0.5, 0.04])
    flow = _flow(db, p1, r1, [a2, b1], "the body")
    return flow, (p1, p2, p3), {"a1": a1, "a2": a2, "b1": b1, "b2": b2, "c1": c1}


class TestList:
    def test_a_continuation_is_listed_on_both_of_its_pages(self, db, client):
        flow, (p1, p2, p3), s = _letter(db)

        out = _listed(client, p1.id)["continuations"]
        incoming = _listed(client, p2.id)["continuations"]

        assert [(c["direction"], c["order_id"], c["from_segment_id"], c["to_segment_id"]) for c in out] == [
            ("outgoing", flow, s["a2"].id, s["b1"].id)]
        assert [c["direction"] for c in incoming] == ["incoming"]
        row = out[0]
        assert (row["from_page_id"], row["to_page_id"], row["from_page_name"], row["to_page_name"]) == (
            p1.id, p2.id, "3r", "3v")
        assert (row["from_kind"], row["from_number"], row["to_kind"], row["to_number"]) == ("word", 2, "word", 1)
        assert row["entry_id"] == _entry_of(db, flow, s["b1"]).id
        assert _listed(client, p3.id)["continuations"] == []

    def test_a_flow_that_stays_on_one_page_has_no_continuation(self, db, client):
        _doc, [(p1, r1, a1)] = _source(db, "Note", ["1r"])
        a2 = _make_segment(db, document_id=p1.id, pass_id=r1.id, rect=[0.1, 0.3, 0.5, 0.04])
        _flow(db, p1, r1, [a1, a2], "within the page")

        assert _listed(client, p1.id)["continuations"] == []

    def test_a_continuation_onto_a_page_the_caller_may_not_read_is_withheld_and_counted(
        self, multiuser_client, app_db, users, db,  # noqa: F811
    ):
        client, login, library_path = multiuser_client
        _grant_role(app_db, users.editor, library_path, "viewer")
        _flow_id, (p1, p2, _p3), _s = _letter(db)
        _override(app_db, users.editor, library_path, p2.id, "deny")

        body = _listed(client, p1.id, login("editor"))

        assert body["continuations"] == [] and body["withheld"] == 1


class TestUpdate:
    def test_the_second_entry_points_at_another_segment_keeping_its_place_and_undo_points_it_back(self, db, client):
        flow, _pages, s = _letter(db)
        entry = _entry_of(db, flow, s["b1"])
        place = entry.position

        done = _invoke(db, "reading_order.flow_update", order_id=flow, entry_id=entry.id, segment_id=s["b2"].id)

        moved = db.get(ReadingOrderEntry, entry.id)
        assert (moved.segment_id, moved.position) == (s["b2"].id, place)
        _undo(client, done)
        assert db.get(ReadingOrderEntry, entry.id).segment_id == s["b1"].id

    def test_an_order_that_is_not_a_flow_is_refused_in_words(self, db):
        flow, (p1, _p2, _p3), s = _letter(db)
        from fichero_server.models.reading_orders import ReadingOrder
        order = db.get(ReadingOrder, flow)
        order.kind = "imposed"
        db.save(order)
        entry = _entry_of(db, flow, s["b1"])

        refusal = _refused(db, "reading_order.flow_update", order_id=flow, entry_id=entry.id, segment_id=s["b2"].id)

        assert "is not a flow" in refusal.detail

    def test_an_entry_that_does_not_continue_from_another_page_is_refused(self, db):
        flow, _pages, s = _letter(db)
        first = _entry_of(db, flow, s["a2"])

        refusal = _refused(db, "reading_order.flow_update", order_id=flow, entry_id=first.id, segment_id=s["b2"].id)

        assert "does not continue from another page" in refusal.detail

    def test_a_segment_the_flow_already_holds_is_refused(self, db):
        flow, _pages, s = _letter(db)
        entry = _entry_of(db, flow, s["b1"])

        refusal = _refused(db, "reading_order.flow_update", order_id=flow, entry_id=entry.id, segment_id=s["a2"].id)

        assert "already holds" in refusal.detail

    def test_a_segment_on_the_page_it_continues_from_is_refused(self, db):
        flow, _pages, s = _letter(db)
        entry = _entry_of(db, flow, s["b1"])

        refusal = _refused(db, "reading_order.flow_update", order_id=flow, entry_id=entry.id, segment_id=s["a1"].id)

        assert "a flow continues onto another page; that segment is on the page it comes from" in refusal.detail
        assert db.get(ReadingOrderEntry, entry.id).segment_id == s["b1"].id


class TestRemove:
    def test_the_entry_and_every_later_one_leave_the_flow_and_undo_writes_them_back(self, db, client):
        flow, _pages, s = _letter(db)
        _flow_more = _invoke(db, "reading_order.place", order_id=flow, segment_id=s["c1"].id, at_end=True)
        entry = _entry_of(db, flow, s["b1"])
        before = {row.id: (row.segment_id, row.position) for row in db.query(ReadingOrderEntry, order_id=flow)}

        done = _invoke(db, "reading_order.flow_remove", order_id=flow, entry_id=entry.id)

        left = {row.segment_id for row in db.query(ReadingOrderEntry, order_id=flow)}
        assert left == {s["a2"].id}
        assert db.get(type(s["b1"]), s["b1"].id) is not None      # the segments are untouched
        _undo(client, done)
        after = {row.id: (row.segment_id, row.position) for row in db.query(ReadingOrderEntry, order_id=flow)}
        assert after == before

    def test_an_entry_that_does_not_continue_from_another_page_is_refused(self, db):
        flow, _pages, s = _letter(db)
        first = _entry_of(db, flow, s["a2"])

        refusal = _refused(db, "reading_order.flow_remove", order_id=flow, entry_id=first.id)

        assert "does not continue from another page" in refusal.detail
        assert len(db.query(ReadingOrderEntry, order_id=flow)) == 2


class TestRestoreTellsEveryPageItTouched:
    def test_the_restore_names_the_pages_of_the_entries_it_writes_back_like_the_removal_did(self, db):
        flow, (p1, p2, _p3), s = _letter(db)
        entry = _entry_of(db, flow, s["b1"])
        taken = registry.get("reading_order.flow_remove")
        _result, removed = taken.execute(db, taken.params_model(order_id=flow, entry_id=entry.id), PERSON)
        assert set(removed.document_ids) == {p1.id, p2.id}

        restoring = registry.get("reading_order.flow_restore")
        _result, spec = restoring.execute(
            db, restoring.params_model(order_id=flow, entries=removed.before["entries"]), PERSON)

        assert set(spec.document_ids) == {p1.id, p2.id}


class TestRestoreIsTyped:
    def test_an_entry_with_an_unknown_field_is_refused_before_it_runs(self, db):
        flow, _pages, s = _letter(db)
        entry = _entry_of(db, flow, s["b1"])
        bad = {"id": entry.id, "order_id": flow, "segment_id": s["b1"].id, "position": 1.0, "surprise": 1}

        with pytest.raises(Exception) as refusal:
            _invoke(db, "reading_order.flow_restore", order_id=flow, entries=[bad])

        assert "surprise" in str(refusal.value)


class TestListFields:
    def test_each_crossing_names_its_pages_and_its_direction(self, db, client):
        flow, (p1, p2, _p3), _s = _letter(db)

        found = _listed(client, p2.id)["continuations"]

        assert [(c["direction"], c["from_page_name"], c["to_page_name"]) for c in found] == [
            ("incoming", p1.name, p2.name)]
