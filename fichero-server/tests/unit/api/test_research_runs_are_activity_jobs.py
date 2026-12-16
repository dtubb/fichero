"""`research.runs-are-activity-jobs` (#6953): writing a plan from a term is an Activity job, not one blocking request.

Spec: `docs/contributor_manual/specs/ui/research.md`. Starting a plan returns at once with a job id; the job is listed by
`GET /api/activity/jobs` under the research folder's name; stopping it in Activity stops it; its run fills the plan.
"""
from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch

from fichero_server.api.routes.research import crud
from fichero_server.execution import jobs

AGENT_RESULT = {
    "result": '{"archives":["national archives"],"locations":["Bogota"],"multilingual_terms":{"es":["termino"]},"summary":"s"}',
    "tool_calls": [],
    "iterations": 1,
}


@pytest.fixture(autouse=True)
def _lane_stays_asleep(monkeypatch):
    """The test runs the job's function itself; no lane takes the row first."""
    monkeypatch.setattr(jobs._scheduler, "wake", lambda *_a, **_k: None)


def _start(client, term="mining term"):
    project = client.post("/api/research/projects", json={"name": "Gold Folder"}).json()
    plan = client.post("/api/research/plans", json={"project_id": project["id"], "name": "Phase 1", "term": term})
    assert plan.status_code == 200
    return project, plan.json()


def test_starting_a_plan_returns_at_once_with_a_job_listed_in_activity_under_its_folder(client, db):
    with patch("fichero_server.api.routes.research.crud.react_agent", AsyncMock(side_effect=AssertionError("ran in the request"))):
        project, plan = _start(client)
    job_id = plan["metadata"]["job_id"]
    assert plan["metadata"]["research_term"] == "mining term"
    assert "research_plan" not in plan["metadata"]
    listed = client.get("/api/activity/jobs").json()["jobs"]
    row = next(j for j in listed if j["id"] == job_id)
    assert row["task_type"] == crud.PLAN_JOB_KIND
    assert "Gold Folder" in row["name"]


def test_the_job_fills_the_plan_and_stop_ends_it_without_a_run(client, db):
    with patch("fichero_server.api.routes.research.crud.react_agent", AsyncMock(return_value=AGENT_RESULT)):
        _project, plan = _start(client)
        crud._run_plan_job(db, plan["id"])
    stored = client.get(f"/api/research/plans/{plan['id']}").json()
    assert stored["metadata"]["research_plan"]["archives"] == ["national archives"]

    with patch("fichero_server.api.routes.research.crud.react_agent", AsyncMock(side_effect=AssertionError("stopped job ran"))):
        _project, second = _start(client, "other term")
        assert jobs.cancel_job(db, second["metadata"]["job_id"]) == "cancelled"
        crud._run_plan_job(db, second["id"])
    assert "research_plan" not in client.get(f"/api/research/plans/{second['id']}").json()["metadata"]


def test_the_plan_carries_its_job_id_before_the_lane_is_woken(client, db, monkeypatch):
    from fichero_server.models.research import ResearchPlan

    seen = []
    monkeypatch.setattr(
        jobs._scheduler, "wake", lambda *_a, **_k: seen.extend(p.metadata.get("job_id") for p in db.query(ResearchPlan))
    )
    _project, plan = _start(client)
    assert seen and all(seen)
    assert seen[-1] == plan["metadata"]["job_id"]
