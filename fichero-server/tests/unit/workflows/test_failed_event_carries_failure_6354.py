"""`run.fail.failed-stream-event` (#6354): the stream's error events carry `failure`, so a client need not poll."""

from __future__ import annotations

import pytest

from fichero_server.execution import runner


def test_the_failure_is_built_by_the_one_table_and_never_raises():
    class _Wf:
        name, provider, model = "Read pages", "openrouter", "some/model"

    out = runner._run_failure(RuntimeError("boom"), "boom", _Wf(), done=3, total=10)
    assert out["kind"] == "unexpected" and out["step"] == "Read pages" and out["provider"] == "OpenRouter"
    assert out["pages_done"] == 3 and out["pages_total"] == 10
    assert runner._run_failure(None, "", object())["kind"] == "unexpected"


class _FailedEvents:
    """An activity tracker that keeps what `workflow_failed` was told; everything else it ignores."""

    def __init__(self) -> None:
        from tests.unit.workflows.test_run_step_failure_legibility import _RecordingActivityStore

        self.store, self.failed = _RecordingActivityStore(), []

    def workflow_failed(self, **told) -> None:
        self.failed.append(told)

    def __getattr__(self, _name):
        return lambda **_kwargs: None


async def _failed_run(monkeypatch, thread_id: str, exc: BaseException) -> tuple[_FailedEvents, list]:
    import tempfile
    from pathlib import Path

    from fichero_server.db import Database
    from tests.unit.workflows.test_run_carries_its_failure_6354 import _AppThatFails, _drive

    tracker = _FailedEvents()
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "fichero.duckdb")
        try:
            await _drive(monkeypatch, db, thread_id, _AppThatFails(exc), tracker)
            replay = list(runner._get_workflow_state(thread_id)["events"]._buffer)
        finally:
            db.close()
    return tracker, replay


@pytest.mark.asyncio
async def test_the_workflow_failed_event_carries_the_failure_the_run_row_keeps(monkeypatch):
    """A run that dies in a node: the `workflow_failed` event, the `error` event and the run row carry one and the same `failure`."""
    tracker, replay = await _failed_run(monkeypatch, "run-ev-1", RuntimeError("provider returned 401"))
    row = [u for u in tracker.store.updates if u.get("status") == "failed"][-1]["failure"]
    assert row["kind"] == "key-refused"
    assert [told["failure"] for told in tracker.failed] == [row]
    assert [e.data["failure"] for e in replay if getattr(e, "event", None) == "error"] == [row]


@pytest.mark.asyncio
async def test_a_systemic_failure_says_it_on_workflow_failed_and_on_systemic_error(monkeypatch):
    from fichero_server.workflows.builder import SystemicErrorDetected

    exc = SystemicErrorDetected("5 of 5 pages failed: boom", error_count=5, total_count=5, errors=["boom"])
    tracker, replay = await _failed_run(monkeypatch, "run-ev-2", exc)
    row = [u for u in tracker.store.updates if u.get("status") == "failed"][-1]["failure"]
    assert row["kind"] == "unexpected" and row["pages_total"] == 5
    assert [told["failure"] for told in tracker.failed] == [row]
    assert [e.data["failure"] for e in replay if getattr(e, "event", None) == "systemic_error"] == [row]


def test_the_event_a_client_reads_holds_the_failure(tmp_path):
    """The activity the tracker logs, as the stream serves it: every metadata value is a string there, so `failure` is its JSON."""
    import json

    from fichero_server.workflows.activity import ActivityTracker

    failure = runner._run_failure(RuntimeError("boom"), "boom", object())
    activity = ActivityTracker(str(tmp_path / "activity.duckdb")).workflow_failed("wf", "run-ev-3", "Read pages", "boom", failure=failure)
    assert json.loads(activity.to_dict()["metadata"]["failure"]) == failure
    plain = ActivityTracker(str(tmp_path / "other.duckdb")).workflow_failed("wf", "run-ev-4", "Read pages", "boom")
    assert "failure" not in plain.to_dict()["metadata"]  # an event with no failure carries no key, never "None"
