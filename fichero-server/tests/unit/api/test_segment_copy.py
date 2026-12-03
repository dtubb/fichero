"""Duplicate, and Paste of copied or cut segments: a copy keeps its children and their text under new ids.

Spec: docs/contributor_manual/specs/source/segment-editor.md -- `source.editor.duplicate` (`segment.duplicate`:
the copy just after its original, offset, with its children and text, named "<name> copy", one undo) and
`source.editor.copy-cut-paste-segments` (`segment.paste`: the same page, another page at the same page fractions, a
chosen parent, a point; a cut segment pastes; one undo). Through the real actions and the real undo route.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import registry
from fichero_server.api.routes.document.reading_orders import entries_in_sequence
from fichero_server.api.routes.document.segments import _counting_readings
from fichero_server.models import DocType, Document, FileType, Segment, Status
from fichero_server.models.reading_orders import ReadingOrderEntry
from tests.unit.api.test_segment_cut_words import _line, _page, _person, _read
from tests.unit.api.test_segment_rename import _region

pytestmark = pytest.mark.source_model


def _second_page(db, client, size=(500, 800)):
    from PIL import Image

    path = Path(db.path.parent) / "verso.png"
    Image.new("L", size, 255).save(path)
    doc = Document(name="verso.png", doc_type=DocType.file, file_type=FileType.image, path=str(path),
                   status=Status.completed)
    db.save(doc)
    response = client.post("/api/segments/passes", json={"document_id": doc.id, "name": "lines"})
    assert response.status_code == 200, response.text
    return doc, response.json()["id"]


def _region_with_line(db, client, text="Anno domini"):
    """A region holding one read line. Answers (doc, pass id, region id, line id)."""
    doc, pass_id = _page(db, client)
    region = _region(client, doc, pass_id)
    line = _line(client, doc, pass_id)
    row = db.get(Segment, line)
    row.parent_segment_id = region
    db.save(row)
    _read(db, line, text)
    return doc, pass_id, region, line


def _children(db, parent):
    return [row for row in db.all(Segment) if row.parent_segment_id == parent and row.deleted_at is None]


def _text(db, segment_id):
    return _counting_readings(db, segment_id)["transcription"][1]


def _duplicate(db, ids):
    return registry.invoke(db, "segment.duplicate", {"segment_ids": ids}, _person())


def _paste(db, ids, **where):
    return registry.invoke(db, "segment.paste", {"segment_ids": ids, **where}, _person())


def test_a_duplicated_region_keeps_its_line_and_the_lines_text_under_new_ids(db, client):
    doc, pass_id, region, line = _region_with_line(db, client)

    made = _duplicate(db, [region]).result

    [copy] = made["root_ids"]
    assert copy != region and made["copies"][region] == copy
    [copied_line] = _children(db, copy)
    assert copied_line.id not in (line, region) and made["copies"][line] == copied_line.id
    assert sorted(made["segment_ids"]) == sorted([copy, copied_line.id])
    assert _text(db, copied_line.id) == "Anno domini"
    assert [row.id for row in _children(db, region)] == [line]
    assert _text(db, line) == "Anno domini"
    assert (db.get(Segment, copy).pass_id, db.get(Segment, copy).document_id) == (pass_id, doc.id)


def test_the_copy_is_offset_on_the_page_and_its_line_moves_with_it(db, client):
    _doc, _pass_id, region, line = _region_with_line(db, client)

    made = _duplicate(db, [region]).result

    copy = db.get(Segment, made["copies"][region])
    assert copy.anchor.rect == pytest.approx([0.07, 0.22, 0.9, 0.2])
    copied_line = db.get(Segment, made["copies"][line])
    assert copied_line.anchor.polygon[0] == pytest.approx([0.12, 0.26])
    assert copied_line.baseline[0] == pytest.approx([0.12, 0.34])
    assert (copied_line.bbox_x, copied_line.bbox_y) == pytest.approx((0.12, 0.26))
    assert db.get(Segment, region).anchor.rect == [0.05, 0.2, 0.9, 0.2]


def test_the_offset_is_held_on_the_page(db, client):
    doc, pass_id = _page(db, client)
    response = client.post("/api/segments", json={
        "document_id": doc.id, "pass_id": pass_id, "kind": "region",
        "anchor": {"document_id": doc.id, "rect": [0.5, 0.79, 0.5, 0.2]},
    })
    region = response.json()["id"]

    made = _duplicate(db, [region]).result

    assert db.get(Segment, made["copies"][region]).anchor.rect == pytest.approx([0.5, 0.8, 0.5, 0.2])


def test_a_named_region_is_copied_as_name_copy_and_an_unnamed_one_stays_unnamed(db, client):
    doc, pass_id, region, _line_id = _region_with_line(db, client)
    plain = _region(client, doc, pass_id)
    registry.invoke(db, "segment.rename", {"segment_id": region, "name": "Heading", "expected_version": db.get(Segment, region).version}, _person())

    made = _duplicate(db, [region, plain]).result

    assert db.get(Segment, made["copies"][region]).metadata["name"] == "Heading copy"
    assert "name" not in (db.get(Segment, made["copies"][plain]).metadata or {})
    assert db.get(Segment, region).metadata["name"] == "Heading"


def test_a_duplicated_line_comes_just_after_its_original_in_a_named_order(db, client):
    doc, pass_id, region, line = _region_with_line(db, client)
    below = _line(client, doc, pass_id)
    row = db.get(Segment, below)
    row.parent_segment_id = region
    db.save(row)
    order_id = registry.invoke(db, "reading_order.create", {
        "document_id": doc.id, "pass_id": pass_id, "name": "by hand", "seed_from_pass": True}, _person()).result["order_id"]

    def level():
        [parent] = db.query(ReadingOrderEntry, order_id=order_id, segment_id=region)
        return [entry.segment_id for entry in entries_in_sequence(db, order_id, parent_entry_id=parent.id)]

    first, second = level()

    copy = _duplicate(db, [first]).result["copies"][first]

    assert level() == [first, copy, second]


def test_a_duplicated_regions_lines_are_under_its_entry_in_a_named_order(db, client):
    doc, pass_id, region, line = _region_with_line(db, client)
    order_id = registry.invoke(db, "reading_order.create", {
        "document_id": doc.id, "pass_id": pass_id, "name": "by hand", "seed_from_pass": True}, _person()).result["order_id"]

    made = _duplicate(db, [region]).result

    top = [entry.segment_id for entry in entries_in_sequence(db, order_id, parent_entry_id=None)]
    assert top == [region, made["copies"][region]]
    [parent] = db.query(ReadingOrderEntry, order_id=order_id, segment_id=made["copies"][region])
    assert [entry.segment_id for entry in entries_in_sequence(db, order_id, parent_entry_id=parent.id)] == [made["copies"][line]]


def test_one_undo_removes_the_copy_and_its_children_and_a_second_brings_them_back(db, client):
    _doc, _pass_id, region, line = _region_with_line(db, client)
    duplicated = _duplicate(db, [region])
    copies = duplicated.result["segment_ids"]

    undone = client.post(f"/api/actions/audit/{duplicated.audit_id}/undo")

    assert undone.status_code == 200, undone.text
    assert all(db.get(Segment, sid).deleted_at is not None for sid in copies)
    assert db.get(Segment, region).deleted_at is None and db.get(Segment, line).deleted_at is None
    redone = client.post(f"/api/actions/audit/{undone.json()['audit_id']}/undo")
    assert redone.status_code == 200, redone.text
    assert all(db.get(Segment, sid).deleted_at is None for sid in copies)


def test_a_region_named_with_its_own_line_is_copied_once(db, client):
    _doc, _pass_id, region, line = _region_with_line(db, client)

    made = _duplicate(db, [line, region]).result

    assert made["root_ids"] == [made["copies"][region]]
    assert len(made["segment_ids"]) == 2


def _word_under(db, client, doc, pass_id, line):
    response = client.post("/api/segments", json={
        "document_id": doc.id, "pass_id": pass_id, "kind": "word",
        "anchor": {"document_id": doc.id, "polygon": [[0.1, 0.24], [0.4, 0.24], [0.4, 0.34], [0.1, 0.34]]},
    })
    assert response.status_code == 200, response.text
    row = db.get(Segment, response.json()["id"])
    row.parent_segment_id = line
    db.save(row)
    return row.id


def test_parent_child_and_grandchild_selected_are_one_root_and_each_is_copied_once(db, client):
    doc, pass_id, region, line = _region_with_line(db, client)
    word = _word_under(db, client, doc, pass_id, line)

    made = _duplicate(db, [word, line, region]).result

    assert made["root_ids"] == [made["copies"][region]]
    assert sorted(made["copies"]) == sorted([region, line, word])
    assert len(made["segment_ids"]) == 3
    assert db.get(Segment, made["copies"][word]).parent_segment_id == made["copies"][line]


def test_a_grandchild_named_with_only_its_grandparent_is_not_a_separate_root(db, client):
    doc, pass_id, region, line = _region_with_line(db, client)
    word = _word_under(db, client, doc, pass_id, line)

    made = _duplicate(db, [word, region]).result

    assert made["root_ids"] == [made["copies"][region]]
    assert len(made["segment_ids"]) == 3


def test_paste_on_another_page_keeps_the_page_fractions_and_joins_that_pages_pass(db, client):
    _doc, _pass_id, region, line = _region_with_line(db, client)
    other, other_pass = _second_page(db, client)

    pasted = _paste(db, [region], document_id=other.id)

    copy = db.get(Segment, pasted.result["copies"][region])
    assert (copy.document_id, copy.pass_id, copy.parent_segment_id) == (other.id, other_pass, None)
    assert copy.anchor.rect == [0.05, 0.2, 0.9, 0.2] and copy.anchor.document_id == other.id
    copied_line = db.get(Segment, pasted.result["copies"][line])
    assert (copied_line.document_id, copied_line.pass_id, copied_line.parent_segment_id) == (other.id, other_pass, copy.id)
    assert copied_line.anchor.polygon == db.get(Segment, line).anchor.polygon
    assert _text(db, copied_line.id) == "Anno domini"
    undone = client.post(f"/api/actions/audit/{pasted.audit_id}/undo")
    assert undone.status_code == 200, undone.text
    assert db.get(Segment, copy.id).deleted_at is not None and db.get(Segment, copied_line.id).deleted_at is not None
    assert db.get(Segment, region).deleted_at is None


def test_paste_on_the_same_page_is_offset_while_the_original_is_there(db, client):
    _doc, _pass_id, region, _line_id = _region_with_line(db, client)

    pasted = _paste(db, [region]).result

    assert db.get(Segment, pasted["copies"][region]).anchor.rect == pytest.approx([0.07, 0.22, 0.9, 0.2])


def test_a_cut_region_pastes_in_its_own_place_with_the_line_cut_with_it(db, client):
    _doc, _pass_id, region, line = _region_with_line(db, client)
    registry.invoke(db, "segment.delete", {
        "segment_ids": [region, line], "expected_versions": {sid: db.get(Segment, sid).version for sid in (region, line)}}, _person())

    pasted = _paste(db, [region, line]).result

    copy = db.get(Segment, pasted["copies"][region])
    assert copy.deleted_at is None and copy.anchor.rect == [0.05, 0.2, 0.9, 0.2]
    [copied_line] = _children(db, copy.id)
    assert _text(db, copied_line.id) == "Anno domini"
    assert db.get(Segment, region).deleted_at is not None


def test_paste_under_a_chosen_parent_puts_the_line_in_that_region(db, client):
    doc, pass_id, _region_id, line = _region_with_line(db, client)
    target = _region(client, doc, pass_id)

    pasted = _paste(db, [line], parent_segment_id=target).result

    assert db.get(Segment, pasted["copies"][line]).parent_segment_id == target


def test_paste_at_a_point_centres_the_copy_there(db, client):
    _doc, _pass_id, region, line = _region_with_line(db, client)

    pasted = _paste(db, [line], point=[0.5, 0.7]).result

    copy = db.get(Segment, pasted["copies"][line])
    assert (copy.bbox_x, copy.bbox_y) == pytest.approx((0.1, 0.65))
    assert copy.baseline[0] == pytest.approx([0.1, 0.73])


def test_refusals_are_in_words(db, client):
    doc, pass_id, region, line = _region_with_line(db, client)
    other, _other_pass = _second_page(db, client)
    far = client.post("/api/segments", json={
        "document_id": other.id, "pass_id": _other_pass, "kind": "region",
        "anchor": {"document_id": other.id, "rect": [0.1, 0.1, 0.2, 0.2]}}).json()["id"]

    with pytest.raises(HTTPException) as nothing:
        _duplicate(db, [])
    assert nothing.value.status_code == 422 and "nothing to duplicate" in str(nothing.value.detail)
    with pytest.raises(HTTPException) as unknown:
        _duplicate(db, ["0" * 32])
    assert unknown.value.status_code == 404
    with pytest.raises(HTTPException) as two_pages:
        _duplicate(db, [region, far])
    assert two_pages.value.status_code == 409 and "same pass and document" in str(two_pages.value.detail)
    with pytest.raises(HTTPException) as wrong_page:
        _paste(db, [line], document_id=doc.id, parent_segment_id=far)
    assert wrong_page.value.status_code == 422 and "is on another page" in str(wrong_page.value.detail)
    registry.invoke(db, "segment.delete", {"segment_ids": [line], "expected_versions": {line: db.get(Segment, line).version}}, _person())
    with pytest.raises(HTTPException) as deleted:
        _duplicate(db, [line])
    assert deleted.value.status_code == 409
    before = len(db.all(Segment))
    with pytest.raises(HTTPException) as no_pass:
        _paste(db, [region], document_id=_passless_page(db).id)
    assert no_pass.value.status_code == 422 and "has no segments layer" in str(no_pass.value.detail)
    assert len(db.all(Segment)) == before


def _passless_page(db):
    from PIL import Image

    path = Path(db.path.parent) / "blank.png"
    Image.new("L", (100, 100), 255).save(path)
    doc = Document(name="blank.png", doc_type=DocType.file, file_type=FileType.image, path=str(path),
                   status=Status.completed)
    db.save(doc)
    return doc


def test_copying_reads_the_readings_with_the_same_number_of_queries_for_3_lines_as_for_10(db, client, monkeypatch):
    from fichero_server.db import Database
    from fichero_server.models import ContentRepresentation

    doc, pass_id = _page(db, client)
    lines = [_line(client, doc, pass_id) for _ in range(10)]
    for line in lines:
        _read(db, line, "Anno")
    asked = []
    for name in ("query", "query_in"):
        original = getattr(Database, name)

        def counting(self, model_class, *args, _original=original, **kwargs):
            if model_class is ContentRepresentation:
                asked.append(model_class)
            return _original(self, model_class, *args, **kwargs)

        monkeypatch.setattr(Database, name, counting)

    def reading_queries(ids):
        before = len(asked)
        _duplicate(db, ids)
        return len(asked) - before

    assert reading_queries(lines[:3]) == reading_queries(lines)


def test_duplicating_a_region_reads_the_reading_orders_with_the_same_number_of_queries_for_3_lines_as_for_10(
    db, client, monkeypatch,
):
    from fichero_server.db import Database
    from fichero_server.models.reading_orders import ReadingOrder

    asked = []
    for name in ("query", "query_in", "get"):
        original = getattr(Database, name)

        def counting(self, model_class, *args, _original=original, **kwargs):
            if model_class in (ReadingOrderEntry, ReadingOrder):
                asked.append(model_class)
            return _original(self, model_class, *args, **kwargs)

        monkeypatch.setattr(Database, name, counting)

    def region_of(count):
        doc, pass_id = _page(db, client)
        region = _region(client, doc, pass_id)
        for _ in range(count):
            line = _line(client, doc, pass_id)
            row = db.get(Segment, line)
            row.parent_segment_id = region
            db.save(row)
            word = db.get(Segment, _line(client, doc, pass_id))
            word.kind, word.parent_segment_id = "word", line
            db.save(word)
        before = len(asked)
        _duplicate(db, [region])
        return len(asked) - before

    assert region_of(3) == region_of(10)
