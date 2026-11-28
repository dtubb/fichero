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
