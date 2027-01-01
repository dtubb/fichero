"""The page names its working reading and says why it is the one (`runs.working.named-and-why`, #9534), and lists a
reading with no line boxes as "not on the image" (`runs.working.not-on-the-image`, #9534). Through the route the app
will call: `GET /api/documents/{doc_id}/working-reading`, and `POST /api/actions/invoke` to choose.
"""

from __future__ import annotations

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.models import Artifact
from tests.unit.api.test_page_text_follows_the_file import SYRIAC, _import


def _working(client, doc_id: str) -> dict:
    got = client.get(f"/api/documents/{doc_id}/working-reading")
    assert got.status_code == 200, got.text
    return got.json()


def test_with_nothing_chosen_the_rule_is_named(db, client):
    doc_id = _import(db, SYRIAC)
    answer = _working(client, doc_id)
    working = answer["working"]
    assert working["pass_id"] and working["name"] and working["made_at"]
    assert working["basis"] != "chosen"
    assert working["chosen_by"] is None and working["chosen_at"] is None
    assert working["reason"].startswith("by rule: "), working["reason"]
    assert answer["not_on_image"] == []


def test_a_chosen_reading_says_who_chose_it_and_when(db, client):
    doc_id = _import(db, SYRIAC)
    made = client.post("/api/actions/invoke", json={"name": "segment.pass_create", "params": {
        "document_id": doc_id, "name": "a second reading of the page"}})
    assert made.status_code == 200, made.text
    second_id = made.json()["result"]["id"]
    chosen = client.post("/api/actions/invoke", json={"name": "pass.choose_working", "params": {
        "document_id": doc_id, "pass_id": second_id}})
    assert chosen.status_code == 200, chosen.text

    working = _working(client, doc_id)["working"]
    assert working["pass_id"] == second_id and working["name"] == "a second reading of the page"
    assert working["basis"] == "chosen"
    assert working["chosen_by"] and working["chosen_at"]
    assert working["reason"] == f"chosen by {working['chosen_by']}, {working['chosen_at'][:10]}"


def test_a_reading_with_no_line_boxes_is_listed_as_not_on_the_image(db, client):
    doc_id = _import(db, SYRIAC)
    bare = Artifact(document_id=doc_id, artifact_type="transcription", content="a whole page of text, no lines",
                    provider="qwen", model="qwen-vl-max")
    db.save(bare)
    [row] = _working(client, doc_id)["not_on_image"]
    assert row["artifact_id"] == bare.id
    assert row["model"] == "qwen-vl-max" and row["provider"] == "qwen"
    assert row["note"] == "not on the image"
