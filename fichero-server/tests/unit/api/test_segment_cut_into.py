"""Cut into Words / Cut into Characters on a selection: one action over regions, lines and words.

Spec: docs/contributor_manual/specs/source/segment-editor.md -- `source.editor.cut-into-words-or-characters` (one
action `segment.cut_into`, `level` word or character; a region stands for its lines; one undo; one Activity row; a line
with no reading refuses the whole action and names the lines). Through the real action and the real undo route.
"""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import registry
from fichero_server.models import Segment
from tests.unit.api.test_segment_cut_words import POSITIONS, TEXT, _line, _page, _person, _read, _words

pytestmark = pytest.mark.source_model


def _cut_into(db, ids, level):
    return registry.invoke(db, "segment.cut_into", {
        "segment_ids": ids, "level": level,
        "expected_versions": {sid: db.get(Segment, sid).version for sid in ids}}, _person())


def _read_line(db, client):
    doc, pass_id = _page(db, client)
    line = _line(client, doc, pass_id)
    _read(db, line, TEXT, POSITIONS)
    return doc, pass_id, line


def _characters(db, line):
    return [char for word in _words(db, line) for char in _words(db, word.id)]


def test_word_level_makes_each_lines_words(db, client):
    _doc, _pass_id, line = _read_line(db, client)

    made = _cut_into(db, [line], "word")

    words = _words(db, line)
    assert [word.kind for word in words] == ["word"] * 3
    assert [word.metadata["reading_span"] for word in words] == [[0, 2], [3, 5], [6, 12]]
    assert set(made.result["segment_ids"]) == {word.id for word in words}


def test_character_level_cuts_the_words_first_where_a_line_has_none(db, client):
    _doc, _pass_id, line = _read_line(db, client)

    made = _cut_into(db, [line], "character")

    assert len(_words(db, line)) == 3
    characters = _characters(db, line)
    assert [char.kind for char in characters] == ["character"] * 10
    assert [char.metadata["reading_span"][0] for char in characters] == [0, 1, 3, 4, 6, 7, 8, 9, 10, 11]
    assert len(made.result["segment_ids"]) == 13, "three words and their ten characters"


def test_one_undo_takes_the_words_and_the_characters_away(db, client):
    _doc, _pass_id, line = _read_line(db, client)
    made = _cut_into(db, [line], "character")

    undone = client.post(f"/api/actions/audit/{made.audit_id}/undo")

    assert undone.status_code == 200, undone.text
    assert _words(db, line) == []
    assert [row for row in db.all(Segment) if row.deleted_at is None and row.kind == "character"] == []


def test_character_level_keeps_the_words_a_line_has(db, client):
    _doc, _pass_id, line = _read_line(db, client)
    _cut_into(db, [line], "word")
    before = [word.id for word in _words(db, line)]

    made = _cut_into(db, [line], "character")

    assert [word.id for word in _words(db, line)] == before
    assert len(made.result["segment_ids"]) == 10
    client.post(f"/api/actions/audit/{made.audit_id}/undo")
    assert [word.id for word in _words(db, line)] == before, "the undo takes only what this cut made"
    assert _characters(db, line) == []


def test_a_word_is_cut_into_its_characters(db, client):
    _doc, _pass_id, line = _read_line(db, client)
    _cut_into(db, [line], "word")
    nombre = _words(db, line)[-1]

    _cut_into(db, [nombre.id], "character")

    assert len(_words(db, nombre.id)) == 6
    assert len(_characters(db, line)) == 6, "the other words are left as they were"


def test_a_word_is_refused_at_the_word_level(db, client):
    _doc, _pass_id, line = _read_line(db, client)
    _cut_into(db, [line], "word")
    with pytest.raises(HTTPException) as refused:
        _cut_into(db, [_words(db, line)[0].id], "word")
    assert refused.value.status_code == 422
    assert "already a word" in str(refused.value.detail)


def test_a_region_stands_for_its_lines(db, client):
    doc, pass_id = _page(db, client)
    region = client.post("/api/segments", json={
        "document_id": doc.id, "pass_id": pass_id, "kind": "region",
        "anchor": {"document_id": doc.id, "rect": [0.05, 0.2, 0.9, 0.2]},
    }).json()["id"]
    line = _line(client, doc, pass_id)
    row = db.get(Segment, line)
    row.parent_segment_id = region
    db.save(row)
    _read(db, line, TEXT, POSITIONS)

    _cut_into(db, [region], "word")

    assert len(_words(db, line)) == 3


def test_a_line_with_no_reading_refuses_the_whole_action_and_is_named(db, client):
    doc, pass_id, line = _read_line(db, client)
    unread = _line(client, doc, pass_id)

    with pytest.raises(HTTPException) as refused:
        _cut_into(db, [line, unread], "word")

    assert refused.value.status_code == 422
    assert refused.value.detail["no_reading"] == [unread]
    assert _words(db, line) == [], "the read line is not cut either"


def test_a_line_read_only_in_another_kind_is_not_refused_as_unread(db, client):
    doc, pass_id, _line_id = _read_line(db, client)
    other = _line(client, doc, pass_id)
    registry.invoke(db, "representation.create", {
        "document_id": doc.id, "segment_id": other, "kind": "translation", "content": TEXT}, _person())

    try:
        _cut_into(db, [other], "word")
    except HTTPException as refused:
        assert not (isinstance(refused.detail, dict) and refused.detail.get("no_reading")), refused.detail


def test_the_run_is_one_row_in_activity(db, client):
    _doc, _pass_id, line = _read_line(db, client)

    _cut_into(db, [line], "character")

    rows = db.execute_fetchall("SELECT state, subject FROM jobs WHERE kind = 'cut-into'")
    assert [row[0] for row in rows] == ["done"]


def test_an_unknown_level_is_refused(db, client):
    _doc, _pass_id, line = _read_line(db, client)
    with pytest.raises(Exception) as refused:
        _cut_into(db, [line], "sentence")
    assert "level" in str(refused.value)


def _queries(counts):
    return counts["query"] + counts["query_in"] + counts["all"]


def test_the_no_reading_check_asks_the_same_number_of_questions_for_3_lines_as_for_10(db, client, monkeypatch):
    from tests.unit.db.test_read_path_queries import _install_query_counter

    doc, pass_id = _page(db, client)
    lines = [_line(client, doc, pass_id) for _ in range(10)]
    counts = _install_query_counter(monkeypatch)

    def refused(ids):
        before = _queries(counts)
        with pytest.raises(HTTPException) as caught:
            _cut_into(db, ids, "word")
        assert caught.value.detail["no_reading"] == ids
        return _queries(counts) - before

    assert refused(lines[:3]) == refused(lines)
