"""A segment's text orientation (`source.segment.text-orientation`, #7108): degrees clockwise from upright,
on a line or a region, set through `segment.update_many`, undoable, and a line inherits its region's."""

from __future__ import annotations

import fichero_server.api.main  # noqa: F401  (registers every action)
from tests.unit.api.test_page_text_follows_the_file import CLM, SYRIAC, _import
from tests.unit.api.test_segment_inspect import _inspect, _of_kind, _page, _rows, _update


def _set(client, segment: dict, value):
    return _update(client, [{"segment_id": segment["id"], "expected_version": segment["version"], "orientation": value}])


def _now(client, doc_id: str, segment_id: str) -> dict:
    return next(s for s in _page(client, doc_id) if s["id"] == segment_id)


def test_a_line_states_its_orientation_and_one_undo_takes_it_back(db, client):
    doc_id = _import(db, SYRIAC)
    line = _of_kind(client, doc_id, "line")[0]
    assert line["orientation"] is None

    sent = _set(client, line, 90)
    assert sent.status_code == 200, sent.text
    assert _now(client, doc_id, line["id"])["orientation"] == 90

    assert client.post(f"/api/actions/audit/{sent.json()['audit_id']}/undo").status_code == 200
    assert _now(client, doc_id, line["id"])["orientation"] is None


def test_any_float_is_allowed_and_is_taken_modulo_360(db, client):
    doc_id = _import(db, SYRIAC)
    line = _of_kind(client, doc_id, "line")[0]
    assert _set(client, line, 12.5).status_code == 200
    line = _now(client, doc_id, line["id"])
    assert line["orientation"] == 12.5
    assert _set(client, line, -90).status_code == 200
    line = _now(client, doc_id, line["id"])
    assert line["orientation"] == 270
    assert _set(client, line, 450).status_code == 200
    assert _now(client, doc_id, line["id"])["orientation"] == 90


def test_a_number_that_is_not_finite_is_refused(db, client):
    doc_id = _import(db, SYRIAC)
    line = _of_kind(client, doc_id, "line")[0]
    body = (
        '{"name": "segment.update_many", "params": {"updates": [{"segment_id": "%s", '
        '"expected_version": %d, "orientation": NaN}]}}' % (line["id"], line["version"])
    )
    sent = client.post("/api/actions/invoke", content=body, headers={"content-type": "application/json"})
    assert sent.status_code == 422, sent.text
    assert _now(client, doc_id, line["id"])["orientation"] is None


def test_a_word_has_no_orientation_of_its_own(db, client):
    doc_id = _import(db, CLM)
    word = _of_kind(client, doc_id, "word")[0]
    sent = _set(client, word, 90)
    assert sent.status_code == 422, sent.text


def test_the_form_has_an_orientation_row_on_a_region_and_a_line_and_not_on_a_word(db, client):
    syriac = _import(db, SYRIAC)
    region = _of_kind(client, syriac, "region")[0]
    line = _of_kind(client, syriac, "line")[0]
    for segment in (region, line):
        row = _rows(_inspect(client, [segment["id"]]))["orientation"]
        assert row["state"] == "none"
        assert [c["value"] for c in row["choices"]] == ["0", "90", "180", "270"]
        assert row["free_text"] is True
    word = _of_kind(client, _import(db, CLM), "word")[0]
    assert "orientation" not in _rows(_inspect(client, [word["id"]]))


def test_a_line_inherits_its_regions_orientation_unless_it_states_its_own(db, client):
    doc_id = _import(db, SYRIAC)
    region = _of_kind(client, doc_id, "region")[0]
    line = next(s for s in _of_kind(client, doc_id, "line") if s["parent_segment_id"] == region["id"])
    assert _set(client, region, 90).status_code == 200

    inherited = _rows(_inspect(client, [line["id"]]))["orientation"]
    assert (inherited["state"], inherited["value"], inherited["inherited_from"]) == ("inherited", "90", "parent")

    assert _set(client, _now(client, doc_id, line["id"]), 180).status_code == 200
    own = _rows(_inspect(client, [line["id"]]))["orientation"]
    assert (own["state"], own["value"]) == ("set", "180")


def test_orientation_of_many_lines_loads_their_ancestors_once_per_level(db, client):
    from fichero_server.models import Segment
    from fichero_server.models.segments import effective_orientation, segments_with_ancestors

    doc_id = _import(db, SYRIAC)
    region = _of_kind(client, doc_id, "region")[0]
    assert _set(client, region, 90).status_code == 200
    first = next(row for row in db.query(Segment, document_id=doc_id) if row.kind == "line" and row.parent_segment_id == region["id"])
    lines = [first]
    for n in range(2):
        copy = first.model_copy(update={"id": f"extra-line-{n}"})
        db.save(copy)
        lines.append(copy)

    gets, ins = [], []
    real_get, real_in = db.get, db.query_in
    db.get = lambda *a, **k: gets.append(a) or real_get(*a, **k)
    db.query_in = lambda *a, **k: ins.append(a) or real_in(*a, **k)
    try:
        by_id = segments_with_ancestors(db, lines)
        answers = {effective_orientation(line, by_id) for line in lines}
    finally:
        del db.get, db.query_in
    assert answers == {90.0} and not gets and len(ins) == 1
