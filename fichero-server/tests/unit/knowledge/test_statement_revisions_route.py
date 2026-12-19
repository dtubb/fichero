"""`GET /api/claims/{id}/revisions` answers the app's own caller, and pages (#7972)."""

from __future__ import annotations

from fichero_server.knowledge import statement_revisions as sr

from ._shape_helpers import claim


def _statement_with_versions(db, versions: int):
    c = claim(text="v0")
    c = c.model_copy(update={"source_document_id": "doc-1"})
    db.save(c)
    for n in range(1, versions + 1):
        c = c.model_copy(update={"text": f"v{n}"})
        with sr.changing(kind="edit", by="tester", by_kind="person"):
            db.save(c)
    return c


def test_the_whole_library_caller_reads_the_history_of_a_statement_on_a_page(client, db):
    c = _statement_with_versions(db, 2)
    response = client.get(f"/api/claims/{c.id}/revisions")
    assert response.status_code == 200
    assert [r["before"]["text"] for r in response.json()["items"]] == ["v0", "v1"]


def test_the_list_pages_and_count_stays_the_total(client, db):
    c = _statement_with_versions(db, 5)
    page = client.get(f"/api/claims/{c.id}/revisions", params={"limit": 2, "offset": 1}).json()
    assert page["count"] == 5
    assert [r["before"]["text"] for r in page["items"]] == ["v1", "v2"]
    tail = client.get(f"/api/claims/{c.id}/revisions", params={"limit": 2, "offset": 4}).json()
    assert tail["count"] == 5
    assert [r["before"]["text"] for r in tail["items"]] == ["v4"]


def test_an_unknown_statement_is_not_found(client):
    assert client.get("/api/claims/nope/revisions").status_code == 404
