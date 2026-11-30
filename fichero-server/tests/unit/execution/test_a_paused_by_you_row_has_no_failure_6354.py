"""`activity.failure.cancelled-is-not-a-failure` (#6354), the engine half: a row the person paused ("Paused by you") is listed by `GET /api/activity/jobs` with no `failure`, so the app has nothing to alert on."""
from __future__ import annotations

from fichero_server.execution import jobs


def _listed(client, db, job_id: str, state: str, reason: str) -> dict:
    jobs._ensure(db)
    db.execute("INSERT INTO jobs (id, kind, subject, state, reason, created_at, finished_at) "
               "VALUES (?, 'embed-page', 'p1', ?, ?, now(), now())", [job_id, state, reason])
    rows = client.get("/api/activity/jobs").json()["jobs"]
    return next(r for r in rows if r["id"] == job_id)


def test_a_row_the_person_paused_has_no_failure(client, db):
    row = _listed(client, db, "paused-row-6354", "paused", "Paused by you")
    assert row["state"] == "paused" and row["failure"] is None, row
