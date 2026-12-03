"""Rename in place: a region, word or character keeps a name in its metadata.

Spec: docs/contributor_manual/specs/source/segment-editor.md -- `source.editor.rename-in-place` (`segment.rename` keeps
the name as `name` in the segment's metadata; an empty name clears it; one undo; a line edits its text through the
correction path, not here). Through the real action and the real undo route.
"""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import registry
from fichero_server.models import Segment
from tests.unit.api.test_segment_cut_words import _line, _page, _person

pytestmark = pytest.mark.source_model


def _region(client, doc, pass_id) -> str:
    response = client.post("/api/segments", json={
        "document_id": doc.id, "pass_id": pass_id, "kind": "region",
        "anchor": {"document_id": doc.id, "rect": [0.05, 0.2, 0.9, 0.2]},
    })
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _rename(db, segment_id, name, version=None):
    return registry.invoke(db, "segment.rename", {
        "segment_id": segment_id, "name": name,
        "expected_version": db.get(Segment, segment_id).version if version is None else version}, _person())


def test_the_name_is_kept_in_the_segments_metadata_and_read_back(db, client):
    doc, pass_id = _page(db, client)
    region = _region(client, doc, pass_id)

    _rename(db, region, "  Marginal note ")

    assert db.get(Segment, region).metadata["name"] == "Marginal note"
    read = client.get(f"/api/segments/{region}")
    assert read.status_code == 200, read.text
    assert read.json()["segment"]["metadata"]["name"] == "Marginal note"


def test_one_undo_puts_the_old_name_back_and_a_second_brings_the_new_one(db, client):
    doc, pass_id = _page(db, client)
    region = _region(client, doc, pass_id)
    _rename(db, region, "Heading")
    renamed = _rename(db, region, "Title")

    undone = client.post(f"/api/actions/audit/{renamed.audit_id}/undo")
    assert undone.status_code == 200, undone.text
    assert db.get(Segment, region).metadata["name"] == "Heading"
    redone = client.post(f"/api/actions/audit/{undone.json()['audit_id']}/undo")
    assert redone.status_code == 200, redone.text
    assert db.get(Segment, region).metadata["name"] == "Title"


def test_an_empty_name_clears_it_and_its_undo_brings_it_back(db, client):
    doc, pass_id = _page(db, client)
    region = _region(client, doc, pass_id)
    _rename(db, region, "Heading")

    cleared = _rename(db, region, "   ")

    assert "name" not in (db.get(Segment, region).metadata or {})
    client.post(f"/api/actions/audit/{cleared.audit_id}/undo")
    assert db.get(Segment, region).metadata["name"] == "Heading"


def test_the_rest_of_the_metadata_is_left_as_it_was(db, client):
    doc, pass_id = _page(db, client)
    region = _region(client, doc, pass_id)
    row = db.get(Segment, region)
    row.metadata = {**(row.metadata or {}), "cut_source": "person"}
    db.save(row)

    _rename(db, region, "Heading")

    assert db.get(Segment, region).metadata["cut_source"] == "person"


def test_a_line_is_refused_in_words(db, client):
    doc, pass_id = _page(db, client)
    line = _line(client, doc, pass_id)
    with pytest.raises(HTTPException) as refused:
        _rename(db, line, "First line")
    assert refused.value.status_code == 422
    assert "a line's row edits its text" in str(refused.value.detail)


def test_a_segment_changed_since_it_was_read_is_refused(db, client):
    doc, pass_id = _page(db, client)
    region = _region(client, doc, pass_id)
    stale = db.get(Segment, region).version
    _rename(db, region, "Heading")
    with pytest.raises(HTTPException) as refused:
        _rename(db, region, "Title", version=stale)
    assert refused.value.status_code == 409
    assert db.get(Segment, region).metadata["name"] == "Heading"
