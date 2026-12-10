"""A failed page's job keeps and serves the exception type and message, never an empty failure (#7334).

Spec: docs/contributor_manual/specs/ (`activity.failure.*`); the row's detail holds what `_with_error_detail` wrote.
"""
from __future__ import annotations

import json

from fichero_server.execution import jobs


def test_a_failed_job_serves_its_exception_type_and_message():
    detail = json.dumps({"error": "the page file is gone", "error_type": "FileNotFoundError"})
    failure = jobs.failed_failure(jobs.failed_reason("read-a-page", KeyError("x")), detail)
    assert failure.exception_type == "FileNotFoundError" and failure.detail == "the page file is gone"


def test_a_failed_job_without_a_kept_error_serves_the_failure_as_before():
    failure = jobs.failed_failure(jobs.failed_reason("read-a-page", KeyError("x")), None)
    assert failure.exception_type is None



def test_the_listed_failed_row_carries_the_kept_exception(db):
    """The snapshot the jobs answer is built from hands a failed row its kept error type and text, not null and empty."""
    import json as _json
    jobs._ensure(db)
    db.execute("INSERT INTO jobs (id, kind, subject, state, reason, attempts, created_at, finished_at, detail) "
               "VALUES ('j1', 'read-a-page', 's', 'failed', 'Something went wrong in Fichero', 1, now(), now(), ?)",
               [_json.dumps({"error": "boom text", "error_type": "KeyError"})])
    row = next(r for r in jobs.snapshot(db) if r["id"] == "j1")
    failure = jobs.failed_failure(row["reason"], row.get("detail"))
    assert failure.exception_type == "KeyError" and failure.detail == "boom text"
