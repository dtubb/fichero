"""`research.plan.leads-and-milestones` (#6957): a lead has a milestone, one outcome, and passes of three kinds in order.

Spec: `docs/contributor_manual/specs/ui/research.md`. Driven through the real routes (`/api/research/tasks`, `/steps`).
"""
from __future__ import annotations


def _lead(client, **extra):
    project = client.post("/api/research/projects", json={"name": "Folder"}).json()
    plan = client.post("/api/research/plans", json={"project_id": project["id"], "name": "Phase"}).json()
    resp = client.post("/api/research/tasks", json={"plan_id": plan["id"], "name": "Find the deed", **extra})
    assert resp.status_code == 200, resp.text
    return {**resp.json(), "project_id": project["id"]}


def _pass(client, lead, tool, order):
    resp = client.post("/api/research/steps", json={"task_id": lead["id"], "tool": tool, "label": tool, "order_index": order})
    assert resp.status_code == 200, resp.text
    step = resp.json()
    if tool in ("web_search", "browser_navigate", "document_fetch", "local_search"):
        row = {"project_id": lead["project_id"], "task_id": lead["id"], "step_id": step["id"], "catalogue": "c", "terms": "t"}
        assert client.post("/api/research/search-log", json=row).status_code == 200
    return step


def _done(client, step):
    return client.patch(f"/api/research/steps/{step['id']}", json={"status": "completed"})


def test_a_lead_keeps_its_milestone_and_starts_open(client):
    lead = _lead(client, milestone="Colonial period")
    stored = client.get(f"/api/research/tasks/{lead['id']}").json()
    assert stored["milestone"] == "Colonial period"
    assert stored["outcome"] is None


def test_a_lead_ends_with_exactly_one_outcome(client):
    lead = _lead(client)
    first = client.patch(f"/api/research/tasks/{lead['id']}", json={"outcome": "found"})
    assert first.status_code == 200
    assert client.get(f"/api/research/tasks/{lead['id']}").json()["outcome"] == "found"
    assert client.patch(f"/api/research/tasks/{lead['id']}", json={"outcome": "found"}).status_code == 200
    second = client.patch(f"/api/research/tasks/{lead['id']}", json={"outcome": "not_found"})
    assert second.status_code == 409
    assert client.get(f"/api/research/tasks/{lead['id']}").json()["outcome"] == "found"


def test_an_outcome_outside_the_three_is_refused(client):
    lead = _lead(client)
    assert client.patch(f"/api/research/tasks/{lead['id']}", json={"outcome": "maybe"}).status_code == 422


def test_a_pass_is_refused_before_the_one_it_depends_on(client):
    lead = _lead(client)
    search = _pass(client, lead, "web_search", 0)
    imp = _pass(client, lead, "import", 1)
    read = _pass(client, lead, "read_and_tag", 2)
    assert _done(client, read).status_code == 409
    assert _done(client, imp).status_code == 409
    assert _done(client, search).status_code == 200
    assert _done(client, read).status_code == 409
    assert _done(client, imp).status_code == 200
    assert _done(client, read).status_code == 200


def test_search_kinds_do_not_wait_on_each_other(client):
    lead = _lead(client)
    a = _pass(client, lead, "web_search", 0)
    b = _pass(client, lead, "local_search", 1)
    assert _done(client, b).status_code == 200
    assert _done(client, a).status_code == 200


def test_a_skipped_earlier_pass_unblocks_the_next(client):
    lead = _lead(client)
    search = _pass(client, lead, "web_search", 0)
    imp = _pass(client, lead, "import", 1)
    assert client.patch(f"/api/research/steps/{search['id']}", json={"status": "skipped"}).status_code == 200
    assert _done(client, imp).status_code == 200
