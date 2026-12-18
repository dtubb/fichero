"""A page's orders are renamed, duplicated, made the default and put in their own order (#7109).

Spec: docs/contributor_manual/specs/source/segment-editor-crud.md --
`source.editor.orders.rename-duplicate-default-reorder-are-audited`.

WHY: the Manage Orders sheet shows what the engine holds and calls these actions; the rules (one name per
page, one default per page, the as-written order kept) are the engine's. If one regresses, a page holds two
orders nobody can tell apart, two defaults, or loses the order its pass is read by.

Through the audited actions and the real undo route.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import registry
from fichero_server.models.reading_orders import AS_WRITTEN, ReadingOrder
from tests.unit.api.test_reading_orders import _create, _page, _person

pytestmark = pytest.mark.source_model


def _invoke(db, action_name, /, **params):
    return registry.invoke(db, action_name, params, _person())


def _undo(client, done):
    undone = client.post(f"/api/actions/audit/{done.audit_id}/undo")
    assert undone.status_code == 200, undone.text
    return undone.json()


def _refused(db, action_name, /, **params) -> HTTPException:
    with pytest.raises(HTTPException) as refusal:
        _invoke(db, action_name, **params)
    return refusal.value


def _two_orders(db):
    """A page with its as-written order and one made by hand, "mine"."""
    doc, pass_row, rows = _page(db)
    written = _create(db, doc, pass_row, seed_from_pass=True)["order_id"]
    mine = _create(db, doc, pass_row, name="mine", kind="imposed", seed_from_pass=True)["order_id"]
    return doc, pass_row, rows, written, mine


class TestRename:
    def test_a_rename_sets_the_trimmed_name_and_its_undo_puts_the_old_one_back(self, db, client):
        _doc, _pass, _rows, _written, mine = _two_orders(db)

        done = _invoke(db, "reading_order.rename", order_id=mine, name="  the editor's order ")

        assert db.get(ReadingOrder, mine).name == "the editor's order"
        _undo(client, done)
        assert db.get(ReadingOrder, mine).name == "mine"

    def test_a_name_another_order_of_the_page_has_is_refused_in_words(self, db):
        doc, pass_row, _rows, _written, mine = _two_orders(db)
        _create(db, doc, pass_row, name="Commentary", kind="imposed")

        refusal = _refused(db, "reading_order.rename", order_id=mine, name="commentary")

        assert refusal.status_code == 409
        assert "already has an order named" in refusal.detail
        assert db.get(ReadingOrder, mine).name == "mine"

    def test_a_deleted_orders_name_is_free(self, db):
        doc, pass_row, _rows, _written, mine = _two_orders(db)
        gone = _create(db, doc, pass_row, name="Commentary", kind="imposed")["order_id"]
        _invoke(db, "reading_order.delete", order_id=gone)

        _invoke(db, "reading_order.rename", order_id=mine, name="Commentary")

        assert db.get(ReadingOrder, mine).name == "Commentary"

    def test_an_empty_name_is_refused(self, db):
        _doc, _pass, _rows, _written, mine = _two_orders(db)

        refusal = _refused(db, "reading_order.rename", order_id=mine, name="   ")

        assert refusal.status_code == 422
        assert "needs a name" in refusal.detail

    def test_the_as_written_order_keeps_its_name_and_no_other_takes_it(self, db):
        doc, pass_row, _rows, written, mine = _two_orders(db)

        of_it = _refused(db, "reading_order.rename", order_id=written, name="Layout")
        to_it = _refused(db, "reading_order.rename", order_id=mine, name=AS_WRITTEN)

        assert of_it.status_code == 422 and "as-written order keeps its name" in of_it.detail
        assert to_it.status_code == 422 and "kept for a pass's own order" in to_it.detail
        assert db.get(ReadingOrder, written).name == AS_WRITTEN
        assert db.get(ReadingOrder, mine).name == "mine"


class TestDuplicate:
    def test_a_copy_holds_every_entry_nested_as_the_original_and_is_named_after_it(self, db):
        from fichero_server.api.routes.document.reading_orders import segment_ids_in_reading_sequence
        from tests.unit.api.test_reading_order_renumber_by_clicks import _level, _lines_page

        original, region, lines = _lines_page(db)
        registry.invoke(db, "reading_order.sequence", {"order_id": original, "segment_ids": [lines[4], lines[0]]}, _person())

        made = _invoke(db, "reading_order.duplicate", order_id=original).result

        copy = db.get(ReadingOrder, made["order_id"])
        assert copy.id != original and copy.name == "by hand copy"
        assert copy.pass_id == db.get(ReadingOrder, original).pass_id
        assert made["entries"] == len(segment_ids_in_reading_sequence(db, original))
        assert segment_ids_in_reading_sequence(db, copy.id) == segment_ids_in_reading_sequence(db, original)
        assert _level(db, copy.id, region.id) == [lines[4], lines[0], lines[1], lines[2], lines[3]]

    def test_a_change_to_the_copy_leaves_the_original(self, db):
        from tests.unit.api.test_reading_order_renumber_by_clicks import _level, _lines_page

        original, region, lines = _lines_page(db)
        copy = _invoke(db, "reading_order.duplicate", order_id=original).result["order_id"]

        registry.invoke(db, "reading_order.sequence", {"order_id": copy, "segment_ids": [lines[2]]}, _person())

        assert _level(db, original, region.id) == lines

    def test_a_second_copy_is_numbered_and_a_given_name_that_is_taken_is_refused(self, db):
        _doc, _pass, _rows, _written, mine = _two_orders(db)
        first = _invoke(db, "reading_order.duplicate", order_id=mine).result["order_id"]

        second = _invoke(db, "reading_order.duplicate", order_id=mine).result["order_id"]
        named = _invoke(db, "reading_order.duplicate", order_id=mine, name="for the edition").result["order_id"]
        refusal = _refused(db, "reading_order.duplicate", order_id=mine, name="MINE")

        assert db.get(ReadingOrder, first).name == "mine copy"
        assert db.get(ReadingOrder, second).name == "mine copy 2"
        assert db.get(ReadingOrder, named).name == "for the edition"
        assert refusal.status_code == 409 and "already has an order named" in refusal.detail

    def test_a_copy_of_the_as_written_order_is_a_persons_order(self, db):
        _doc, _pass, rows, written, _mine = _two_orders(db)

        made = _invoke(db, "reading_order.duplicate", order_id=written).result

        copy = db.get(ReadingOrder, made["order_id"])
        assert copy.name == f"{AS_WRITTEN} copy" and copy.kind == "imposed"
        assert copy.created_by == "historian"
        assert made["entries"] == len(rows)

    def test_its_undo_deletes_the_copy_and_leaves_the_original(self, db, client):
        _doc, _pass, _rows, _written, mine = _two_orders(db)
        done = _invoke(db, "reading_order.duplicate", order_id=mine)

        _undo(client, done)

        assert db.get(ReadingOrder, done.result["order_id"]).deleted_at is not None
        assert db.get(ReadingOrder, mine).deleted_at is None


def _listed(client, doc) -> list[dict]:
    response = client.get(f"/api/reading-orders/document/{doc.id}")
    assert response.status_code == 200, response.text
    return response.json()["orders"]


def _defaults(client, doc) -> list[str]:
    return [row["id"] for row in _listed(client, doc) if row["is_default"]]


class TestSetDefault:
    def test_the_working_passes_as_written_order_is_the_default_until_one_is_chosen(self, db, client):
        doc, _pass, _rows, written, _mine = _two_orders(db)

        assert _defaults(client, doc) == [written]

    def test_the_chosen_order_is_the_one_default_and_a_second_choice_moves_the_mark(self, db, client):
        doc, pass_row, _rows, _written, mine = _two_orders(db)
        other = _create(db, doc, pass_row, name="other", kind="imposed")["order_id"]

        _invoke(db, "reading_order.set_default", order_id=mine)
        assert _defaults(client, doc) == [mine]

        _invoke(db, "reading_order.set_default", order_id=other)
        assert _defaults(client, doc) == [other]
        assert [row.id for row in db.query(ReadingOrder, document_id=doc.id) if row.is_default] == [other]

    def test_its_undo_puts_the_mark_back_where_it_was_or_on_none(self, db, client):
        doc, pass_row, _rows, written, mine = _two_orders(db)
        other = _create(db, doc, pass_row, name="other", kind="imposed")["order_id"]
        first = _invoke(db, "reading_order.set_default", order_id=mine)
        second = _invoke(db, "reading_order.set_default", order_id=other)

        _undo(client, second)
        assert _defaults(client, doc) == [mine]

        _undo(client, first)
        assert _defaults(client, doc) == [written]
        assert not [row for row in db.query(ReadingOrder, document_id=doc.id) if row.is_default]

    def test_a_deleted_order_is_not_made_the_default(self, db, client):
        doc, _pass, _rows, written, mine = _two_orders(db)
        _invoke(db, "reading_order.delete", order_id=mine)

        refusal = _refused(db, "reading_order.set_default", order_id=mine)

        assert refusal.status_code == 409
        assert _defaults(client, doc) == [written]

    def test_deleting_the_default_leaves_one_default_and_restoring_it_does_not_make_two(self, db, client):
        doc, pass_row, _rows, written, mine = _two_orders(db)
        other = _create(db, doc, pass_row, name="other", kind="imposed")["order_id"]
        _invoke(db, "reading_order.set_default", order_id=mine)
        _invoke(db, "reading_order.delete", order_id=mine)
        assert _defaults(client, doc) == [written]

        _invoke(db, "reading_order.set_default", order_id=other)
        _invoke(db, "reading_order.restore", order_id=mine)

        assert _defaults(client, doc) == [other]


class TestReorder:
    def _three(self, db):
        doc, pass_row, _rows, written, mine = _two_orders(db)
        other = _create(db, doc, pass_row, name="other", kind="imposed")["order_id"]
        return doc, pass_row, written, mine, other

    def test_the_list_answers_the_orders_in_the_order_stored(self, db, client):
        doc, _pass, written, mine, other = self._three(db)
        assert [row["id"] for row in _listed(client, doc)] == [written, mine, other]

        _invoke(db, "reading_order.reorder", document_id=doc.id, order_ids=[other, written, mine])

        assert [row["id"] for row in _listed(client, doc)] == [other, written, mine]

    def test_an_order_made_after_a_reorder_is_listed_after_the_placed_ones(self, db, client):
        doc, pass_row, written, mine, other = self._three(db)
        _invoke(db, "reading_order.reorder", document_id=doc.id, order_ids=[other, mine, written])

        late = _create(db, doc, pass_row, name="a late one", kind="imposed")["order_id"]

        assert [row["id"] for row in _listed(client, doc)] == [other, mine, written, late]

    def test_its_undo_stores_the_sequence_listed_before(self, db, client):
        doc, _pass, written, mine, other = self._three(db)
        done = _invoke(db, "reading_order.reorder", document_id=doc.id, order_ids=[mine, other, written])

        _undo(client, done)

        assert [row["id"] for row in _listed(client, doc)] == [written, mine, other]

    def test_a_list_that_is_not_the_pages_live_orders_each_once_is_refused_in_words(self, db, client):
        doc, pass_row, written, mine, other = self._three(db)
        gone = _create(db, doc, pass_row, name="gone", kind="imposed")["order_id"]
        _invoke(db, "reading_order.delete", order_id=gone)

        left_out = _refused(db, "reading_order.reorder", document_id=doc.id, order_ids=[mine, written])
        twice = _refused(db, "reading_order.reorder", document_id=doc.id, order_ids=[mine, mine, written, other])
        not_live = _refused(db, "reading_order.reorder", document_id=doc.id, order_ids=[mine, written, other, gone])

        assert left_out.status_code == 422 and "leaves out" in left_out.detail
        assert twice.status_code == 422 and "more than once" in twice.detail
        assert not_live.status_code == 422 and "not live orders of this page" in not_live.detail
        assert [row["id"] for row in _listed(client, doc)] == [written, mine, other]


class TestUndoOfACreate:
    def test_a_default_named_create_is_undone_though_delete_refuses_that_name(self, db, client):
        doc, pass_row, _rows = _page(db)
        made = registry.invoke(
            db, "reading_order.create",
            {"document_id": doc.id, "pass_id": pass_row.id, "seed_from_pass": True}, _person(),
        )
        order_id = made.result["order_id"]
        assert db.get(ReadingOrder, order_id).name == AS_WRITTEN
        assert _refused(db, "reading_order.delete", order_id=order_id).status_code == 409

        _undo(client, made)

        assert db.get(ReadingOrder, order_id).deleted_at is not None
