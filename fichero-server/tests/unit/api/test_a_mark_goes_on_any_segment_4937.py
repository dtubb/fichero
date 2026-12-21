"""`source.mark.any-level` (#4937): notes, highlights, checks and tags go on any segment, region, line
or word, through the one annotation record a document's marks use (`/api/annotations`, `targets`).

A check is the `rating` kind (`markup.check.cycle`); tags ride on any mark. Real segments: the
Clm 13027 38r page imported through the library, as `test_marks_on_a_selection.py` uses.
"""

from __future__ import annotations

import pytest

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.models import Segment
from tests.unit.api.test_page_text_follows_the_file import CLM, _import

MARKS = [
    {"kind": "note", "text": "a later hand?", "tags": ["hand"]},
    {"kind": "highlight", "color": "#FFD400", "tags": ["abbreviation"]},
    {"kind": "rating", "rating": 1},
]


def _one_of_each_level(db, doc_id: str) -> dict[str, Segment]:
    segments = [s for s in db.all(Segment) if s.document_id == doc_id]
    by_kind = {}
    for kind in ("region", "line", "word"):
        found = [s for s in segments if s.kind == kind]
        assert found, f"the fixture page has no {kind} segment"
        by_kind[kind] = found[0]
    return by_kind


@pytest.mark.parametrize("mark", MARKS, ids=[m["kind"] for m in MARKS])
@pytest.mark.parametrize("level", ["region", "line", "word"])
def test_a_mark_goes_on_a_segment_of_any_level(db, client, level, mark):
    doc_id = _import(db, CLM)
    segment = _one_of_each_level(db, doc_id)[level]
    response = client.post("/api/annotations", json={
        "document_id": doc_id, **mark, "targets": [{"segment_id": segment.id}],
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] == mark["kind"]
    assert [t["segment_id"] for t in body["targets"]] == [segment.id]
    assert body["tags"] == mark.get("tags", [])
    listed = client.get("/api/annotations", params={"document_id": doc_id}).json()["items"]
    assert body["id"] in {item["id"] for item in listed}
