"""A saved search has a name and a query, two fields (`search.saved.rename-keeps-the-query`, #6790)."""

from __future__ import annotations

from fichero_server.models import Document, SavedSearch


def test_save_with_a_name_keeps_name_and_query(client, db):
    r = client.post("/api/search/saved", json={"query": "asprilla goals", "name": "Goals"})
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Goals"
    assert body["query"] == "asprilla goals"
    assert db.get(SavedSearch, body["id"]).name == "Goals"
    assert db.get(Document, body["id"]).name == "Goals"


def test_save_without_a_name_has_no_name_and_the_row_is_named_by_the_query(client, db):
    body = client.post("/api/search/saved", json={"query": "asprilla goals"}).json()
    assert body["name"] is None
    assert db.get(Document, body["id"]).name == "asprilla goals"


def test_rename_through_the_route_leaves_the_query(client, db):
    saved_id = client.post("/api/search/saved", json={"query": "asprilla goals"}).json()["id"]
    r = client.put(f"/api/search/saved/{saved_id}", json={"name": "Goals"})
    assert r.status_code == 200
    assert r.json()["name"] == "Goals"
    assert r.json()["query"] == "asprilla goals"
    assert db.get(SavedSearch, saved_id).query == "asprilla goals"
    assert db.get(Document, saved_id).name == "Goals"
    listed = client.get("/api/search/saved").json()["items"]
    assert [(i["name"], i["query"]) for i in listed if i["id"] == saved_id] == [("Goals", "asprilla goals")]


def test_editing_the_query_leaves_the_name(client, db):
    saved_id = client.post("/api/search/saved", json={"query": "a", "name": "Goals"}).json()["id"]
    r = client.put(f"/api/search/saved/{saved_id}", json={"query": "b"})
    assert (r.json()["name"], r.json()["query"]) == ("Goals", "b")


def test_duplicate_copies_the_name(client):
    saved_id = client.post("/api/search/saved", json={"query": "a", "name": "Goals"}).json()["id"]
    copy = client.post(f"/api/search/saved/{saved_id}/duplicate").json()
    assert (copy["name"], copy["query"]) == ("Goals", "a")


def test_scope_and_filters_round_trip(client):
    filters = {"scope": "folder", "scope_ids": ["f1"], "kind": "pdf"}
    saved_id = client.post("/api/search/saved", json={"query": "a", "filters": filters}).json()["id"]
    listed = client.get("/api/search/saved").json()["items"]
    assert [i["filters"] for i in listed if i["id"] == saved_id] == [filters]
