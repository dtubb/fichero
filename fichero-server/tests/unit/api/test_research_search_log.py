"""`research.plan.search-log` (#6958): a search pass is done only when its search is logged.

Spec: `docs/contributor_manual/specs/ui/research.md`. Driven through the real routes.
"""
from __future__ import annotations


def _search_pass(client, tool="web_search"):
    project = client.post("/api/research/projects", json={"name": "Folder"}).json()
    plan = client.post("/api/research/plans", json={"project_id": project["id"], "name": "Phase"}).json()
    lead = client.post("/api/research/tasks", json={"plan_id": plan["id"], "name": "Find the deed"}).json()
    step = client.post("/api/research/steps", json={"task_id": lead["id"], "tool": tool, "label": "search"}).json()
    return project, lead, step


def _log(client, project, lead, step, **extra):
    body = {
        "project_id": project["id"],
        "task_id": lead["id"],
        "step_id": step["id"],
        "catalogue": "Archives Nationales",
        "terms": "deed 1790 Saint-Domingue",
        "hits": 4,
        **extra,
    }
    return client.post("/api/research/search-log", json=body)


def test_a_search_pass_with_no_row_cannot_be_marked_done(client):
    project, lead, step = _search_pass(client)
    done = client.patch(f"/api/research/steps/{step['id']}", json={"status": "completed"})
    assert done.status_code == 409
    steps = client.get(f"/api/research/tasks/{lead['id']}/steps").json()["items"]
    assert [x["status"] for x in steps] == ["pending"]


def test_a_search_pass_with_a_row_is_marked_done(client):
    project, lead, step = _search_pass(client)
    assert _log(client, project, lead, step).status_code == 200
    done = client.patch(f"/api/research/steps/{step['id']}", json={"status": "completed"})
    assert done.status_code == 200


def test_an_import_pass_needs_no_search_row(client):
    project, lead, step = _search_pass(client, tool="import")
    assert client.patch(f"/api/research/steps/{step['id']}", json={"status": "completed"}).status_code == 200


def test_the_row_keeps_date_catalogue_terms_hits_and_lead(client):
    project, lead, step = _search_pass(client)
    row = _log(client, project, lead, step).json()
    assert row["catalogue"] == "Archives Nationales"
    assert row["terms"] == "deed 1790 Saint-Domingue"
    assert row["hits"] == 4
    assert row["task_id"] == lead["id"]
    assert row["searched_at"]


def test_searches_lists_newest_first(client):
    project, lead, step = _search_pass(client)
    _log(client, project, lead, step, terms="older", searched_at="2026-01-01T00:00:00Z")
    _log(client, project, lead, step, terms="newer", searched_at="2026-02-01T00:00:00Z")
    items = client.get(f"/api/research/projects/{project['id']}/search-log").json()["items"]
    assert [i["terms"] for i in items] == ["newer", "older"]


def test_a_deleted_row_leaves_the_list(client):
    project, lead, step = _search_pass(client)
    row = _log(client, project, lead, step).json()
    assert client.delete(f"/api/research/search-log/{row['id']}").status_code == 200
    items = client.get(f"/api/research/projects/{project['id']}/search-log").json()["items"]
    assert items == []


def test_searches_pages_newest_first_and_counts_the_whole_log(client):
    project, lead, step = _search_pass(client)
    for month in (1, 2, 3):
        _log(client, project, lead, step, terms=f"m{month}", searched_at=f"2026-0{month}-01T00:00:00Z")
    url = f"/api/research/projects/{project['id']}/search-log"
    page = client.get(url, params={"limit": 2}).json()
    assert [i["terms"] for i in page["items"]] == ["m3", "m2"]
    assert page["count"] == 3
    rest = client.get(url, params={"limit": 2, "offset": 2}).json()
    assert [i["terms"] for i in rest["items"]] == ["m1"]
    assert client.get(url, params={"limit": 0}).status_code == 422
