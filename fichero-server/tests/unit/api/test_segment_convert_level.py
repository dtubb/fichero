"""Convert level: a region becomes a line and a line a region, keeping shape, reading and order.

Spec: docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.convert-level` (each direction keeps shape,
text and order; a region with children is refused and says why; undo restores). Engine half only.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import Segment
from tests.unit.api.test_segment_convert_to_box import _kept, _read
from tests.unit.api.test_segments_validate import _box, _page, _segment

pytestmark = pytest.mark.source_model


def _person() -> ActionContext:
    return ActionContext(actor="historian", library_path=None, is_bootstrap=True)


def _convert(db, ids, kind):
    versions = {sid: db.get(Segment, sid).version for sid in ids}
    return registry.invoke(
        db, "segment.convert_level", {"segment_ids": ids, "to_kind": kind, "expected_versions": versions}, _person())


def test_a_region_becomes_a_line_with_a_baseline_in_its_lower_third_and_keeps_shape_text_and_order(db, client):
    doc, pass_id = _page(db, client)
    sid = _segment(client, doc, pass_id, kind="region", polygon=_box(0.1, 0.2, 0.6, 0.3))
    _read(db, doc, sid, "caput")
    kept, shape = _kept(db, sid), db.get(Segment, sid).anchor.polygon

    _convert(db, [sid], "line")

    row = db.get(Segment, sid)
    assert (row.kind, row.doc_kind) == ("line", f"{doc.id}:line")
    assert row.anchor.polygon == shape and _kept(db, sid) == kept
    assert row.baseline == [[0.1, pytest.approx(0.4)], [pytest.approx(0.7), pytest.approx(0.4)]]


def test_a_line_becomes_a_region_and_one_undo_puts_it_back(db, client):
    doc, pass_id = _page(db, client)
    sid = _segment(client, doc, pass_id, polygon=_box(0.1, 0.2, 0.6, 0.05), baseline=[[0.1, 0.24], [0.7, 0.24]])
    _read(db, doc, sid, "in nomine")
    kept = _kept(db, sid)

    done = _convert(db, [sid], "region")

    assert db.get(Segment, sid).kind == "region" and _kept(db, sid) == kept
    assert client.post(f"/api/actions/audit/{done.audit_id}/undo").status_code == 200
    row = db.get(Segment, sid)
    assert (row.kind, row.doc_kind) == ("line", f"{doc.id}:line") and row.baseline == [[0.1, 0.24], [0.7, 0.24]]
    assert _kept(db, sid) == kept


def test_a_region_with_child_lines_is_refused_with_the_reason_and_nothing_changes(db, client):
    doc, pass_id = _page(db, client)
    region = _segment(client, doc, pass_id, kind="region", polygon=_box(0.05, 0.1, 0.9, 0.5))
    other = _segment(client, doc, pass_id, kind="region", polygon=_box(0.05, 0.7, 0.9, 0.2))
    _segment(client, doc, pass_id, polygon=_box(0.1, 0.2, 0.8, 0.05), parent=region)
    _segment(client, doc, pass_id, polygon=_box(0.1, 0.3, 0.8, 0.05), parent=region)

    with pytest.raises(HTTPException) as refused:
        _convert(db, [other, region], "line")

    assert refused.value.status_code == 422
    assert refused.value.detail == f"This region holds 2 lines; move or delete them first ({region})"
    assert db.get(Segment, other).kind == "region" and db.get(Segment, region).kind == "region"


def test_a_segment_already_at_that_level_is_refused(db, client):
    doc, pass_id = _page(db, client)
    sid = _segment(client, doc, pass_id, kind="region", polygon=_box(0.1, 0.2, 0.6, 0.3))
    with pytest.raises(HTTPException) as refused:
        _convert(db, [sid], "region")
    assert refused.value.status_code == 422


def test_a_region_with_child_lines_on_a_second_selected_document_is_refused(db, client):
    first_doc, first_pass = _page(db, client)
    second_doc, second_pass = _page(db, client)
    plain = _segment(client, first_doc, first_pass, kind="region", polygon=_box(0.05, 0.7, 0.9, 0.2))
    region = _segment(client, second_doc, second_pass, kind="region", polygon=_box(0.05, 0.1, 0.9, 0.5))
    _segment(client, second_doc, second_pass, polygon=_box(0.1, 0.2, 0.8, 0.05), parent=region)

    with pytest.raises(HTTPException) as refused:
        _convert(db, [plain, region], "line")

    assert refused.value.status_code == 422 and region in refused.value.detail
    assert db.get(Segment, plain).kind == "region" and db.get(Segment, region).kind == "region"


def test_the_child_check_reads_only_the_children_of_the_selected_regions(db, client, monkeypatch):
    doc, pass_id = _page(db, client)
    sid = _segment(client, doc, pass_id, kind="region", polygon=_box(0.1, 0.2, 0.6, 0.3))
    whole_page = []
    query = db.query

    def spy(model, **filters):
        if model is Segment and "document_id" in filters:
            whole_page.append(filters)
        return query(model, **filters)

    monkeypatch.setattr(db, "query", spy)
    _convert(db, [sid], "line")

    assert db.get(Segment, sid).kind == "line" and whole_page == []


def test_a_line_becomes_a_word_of_the_line_given_keeping_shape_and_text_and_one_undo_puts_it_back(db, client):
    doc, pass_id = _page(db, client)
    region = _segment(client, doc, pass_id, kind="region", polygon=_box(0.05, 0.1, 0.9, 0.5))
    host = _segment(client, doc, pass_id, polygon=_box(0.1, 0.2, 0.8, 0.05), parent=region)
    sig = _segment(client, doc, pass_id, polygon=_box(0.1, 0.3, 0.3, 0.05), parent=region)
    _read(db, doc, sig, "Ioannes")
    kept, shape = _kept(db, sig), db.get(Segment, sig).anchor.polygon
    versions = {sig: db.get(Segment, sig).version}

    done = registry.invoke(db, "segment.convert_level", {
        "segment_ids": [sig], "to_kind": "word", "expected_versions": versions, "parent_segment_id": host}, _person())

    row = db.get(Segment, sig)
    assert (row.kind, row.parent_segment_id, row.doc_kind) == ("word", host, f"{doc.id}:word")
    assert row.anchor.polygon == shape and _kept(db, sig) == kept
    assert client.post(f"/api/actions/audit/{done.audit_id}/undo").status_code == 200
    row = db.get(Segment, sig)
    assert (row.kind, row.parent_segment_id) == ("line", region) and _kept(db, sig) == kept


def test_a_word_becomes_a_line_under_the_region_of_its_line_and_one_undo_puts_it_back(db, client):
    doc, pass_id = _page(db, client)
    region = _segment(client, doc, pass_id, kind="region", polygon=_box(0.05, 0.1, 0.9, 0.5))
    host = _segment(client, doc, pass_id, polygon=_box(0.1, 0.2, 0.8, 0.05), parent=region)
    word = _segment(client, doc, pass_id, kind="word", polygon=_box(0.1, 0.2, 0.2, 0.05), parent=host)
    _read(db, doc, word, "nomen")
    kept = _kept(db, word)

    done = _convert(db, [word], "line")

    row = db.get(Segment, word)
    assert (row.kind, row.parent_segment_id) == ("line", region) and row.baseline and _kept(db, word) == kept
    assert client.post(f"/api/actions/audit/{done.audit_id}/undo").status_code == 200
    row = db.get(Segment, word)
    assert (row.kind, row.parent_segment_id) == ("word", host)


def test_line_to_word_and_word_to_line_refusals_say_why_and_change_nothing(db, client):
    doc, pass_id = _page(db, client)
    region = _segment(client, doc, pass_id, kind="region", polygon=_box(0.05, 0.1, 0.9, 0.5))
    host = _segment(client, doc, pass_id, polygon=_box(0.1, 0.2, 0.8, 0.05), parent=region)
    other = _segment(client, doc, pass_id, polygon=_box(0.1, 0.3, 0.8, 0.05), parent=region)
    _segment(client, doc, pass_id, kind="word", polygon=_box(0.1, 0.3, 0.2, 0.05), parent=other)
    versions = lambda *ids: {i: db.get(Segment, i).version for i in ids}  # noqa: E731

    def convert(ids, kind, **extra):
        return registry.invoke(db, "segment.convert_level", {
            "segment_ids": ids, "to_kind": kind, "expected_versions": versions(*ids), **extra}, _person())

    for ids, kind, extra, said in [
        ([other], "word", {"parent_segment_id": host}, f"This line holds 1 word; move or delete them first ({other})"),
        ([host], "word", {}, "Choose the line this word belongs to"),
        ([host], "word", {"parent_segment_id": host}, "A line cannot become a word of itself"),
        ([host], "word", {"parent_segment_id": region}, "A word goes under a line"),
        ([region], "word", {"parent_segment_id": host}, "Change Kind makes"),
        ([host], "line", {}, "already a line"),
        ([host], "region", {"parent_segment_id": host}, "only for a line becoming a word"),
    ]:
        with pytest.raises(HTTPException) as refused:
            convert(ids, kind, **extra)
        assert refused.value.status_code == 422 and said in refused.value.detail, (kind, extra, refused.value.detail)
    assert [db.get(Segment, i).kind for i in (host, other, region)] == ["line", "line", "region"]
