"""A names run counts the pages it left out, with why, on its row (`runner.results.no-silent-loss`,
`engine.silent.pages-left-out-of-a-names-run`; #4420, #6673).

WHY: 997 pages were "left out: no text" in one names run. Each was a WARNING in the log and an entry in the step's summary; the
run's row said only that it was done."""

from __future__ import annotations

import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from fichero_server.execution import runner
from fichero_server.workflows.run_account import done_row_words, left_out_words
from fichero_server.workflows.tools.extract_entities_only import NO_TEXT


def _state(left_out: list[dict]) -> dict:
    return {"files": ["/a"], "outputs": {"names": {"summary": {"documents_processed": 1, "entities_created": 2,
                                                                "documents_left_out": len(left_out), "left_out": left_out}}}}


def _no_text(n: int) -> list[dict]:
    return [{"document_id": f"d{i}", "name": f"p{i}.png", "why": NO_TEXT} for i in range(n)]


def test_the_pages_a_step_left_out_are_counted_with_their_reason():
    assert left_out_words(_state(_no_text(997))) == "997 pages left out: no text"
    assert left_out_words(_state(_no_text(1))) == "1 page left out: no text"


def test_a_run_that_left_nothing_out_says_nothing():
    assert left_out_words(_state([])) is None
    assert left_out_words({"files": ["/a"], "outputs": {"read": {"text": "x"}}}) is None
    assert left_out_words(None) is None


def test_each_reason_has_its_own_count():
    left = [*_no_text(2), {"document_id": "s", "name": "slow.png", "why": "took over 120 s: stopped"}]
    assert left_out_words(_state(left)) == "2 pages left out: no text; 1 page left out: took over 120 s"


def test_the_done_rows_words_begin_partial_and_follow_the_lost_pages():
    """A done row is shown by the word "Partial" (`activity.run.partial-said-on-a-done-row`): the count takes it, or follows it."""
    assert done_row_words(_state(_no_text(3))) == "Partial: 3 pages left out: no text"
    lost = {"files": ["/a", "/b"], "parallel_results": {"read": [
        {"index": 0, "file": "/a", "success": True, "result": {}}, {"index": 1, "file": "/b", "success": False, "error": "boom"}]},
        "outputs": _state(_no_text(2))["outputs"]}
    assert done_row_words(lost) == "Partial: 1 of 2 pages read (1 failed); 2 pages left out: no text"
    assert done_row_words({"files": ["/a"], "outputs": {"read": {"text": "x"}}}) is None


class _AppThatFinishes:
    async def astream_events(self, _initial_state, *_args, **_kwargs):
        for node in ("node-1", "node-2"):
            yield {"event": "on_chain_start", "name": node, "data": {}}
            yield {"event": "on_chain_end", "name": node, "data": {"output": {}}}


@pytest.mark.asyncio
async def test_a_finished_names_run_says_the_count_on_its_row(monkeypatch):
    """Driven through the real background runner: the run ends completed and its row's words are the count."""
    from fichero_server.api.routes.workflow_execution.schemas import ExecuteWorkflowRequest
    from fichero_server.db import Database
    from fichero_server.models import Document, Workflow
    from tests.unit.workflows.test_run_step_failure_legibility import _RecordingActivityTracker

    final = {**_state(_no_text(3)), "files": []}

    class _Checkpointer:
        async def aget_tuple(self, _config):
            return SimpleNamespace(checkpoint={"id": "ckpt-1", "channel_values": final})

    tracker = _RecordingActivityTracker()
    workflow = Workflow(id="wf-names", name="Find names", format="nodes",
                        nodes=[{"id": "node-1", "tool": "transcribe", "label": "node-1"},
                               {"id": "node-2", "tool": "transcribe", "label": "node-2"}],
                        edges=[{"source": "node-1", "target": "node-2"}])
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "fichero.duckdb")
        try:
            db.save(Document(name="names.png", path="/tmp/names.png"))
            runner._set_workflow_state("run-names", {"events": runner.WorkflowEventHub()})
            with monkeypatch.context() as patched:
                patched.setattr(runner, "get_activity_tracker", lambda _p: tracker)
                patched.setattr(runner, "build_graph", lambda *_a, **_k: SimpleNamespace(
                    get_graph=lambda: SimpleNamespace(draw_mermaid=lambda: "graph TD")))
                patched.setattr(runner, "create_compiled_app", lambda *_a, **_k: (_AppThatFinishes(), _Checkpointer()))
                patched.setattr("fichero_server.db.manager.db_manager.get_database", lambda _library_path: db)
                patched.setattr("fichero_server.db.manager.db_manager.close_current_thread", lambda: None)
                await runner._run_workflow_in_background(
                    "run-names", workflow, ExecuteWorkflowRequest(workflow_id="wf-names", inputs={}), db)
        finally:
            db.close()
    ended = [u for u in tracker.store.updates if u.get("status") in ("completed", "failed")]
    assert [u["status"] for u in ended] == ["completed"], ended
    assert ended[0]["partial"] == "Partial: 3 pages left out: no text"
