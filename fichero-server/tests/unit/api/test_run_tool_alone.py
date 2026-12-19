"""POST /api/workflow-execution/run-tool: one tool alone on the selected pages
(`recipe-tools.surface.run-alone-from-the-bar-and-the-menu`)."""

import asyncio
import threading
from unittest.mock import AsyncMock, patch

from fichero_server.models import Document, DocType, FileType, Status
from fichero_server.workflows.activity import get_activity_tracker


def _page(db) -> Document:
    doc = Document(name="p1.png", doc_type=DocType.file, file_type=FileType.image, path="/tmp/p1.png", status=Status.completed)
    db.save(doc)
    return doc


def _body(tool: str, doc: Document) -> dict:
    return {"tool_name": tool, "selection": {"kind": "documents", "ids": [doc.id]}}


def test_run_alone_is_one_activity_job_named_for_the_tool(client, db):
    doc = _page(db)
    started: list[str] = []
    real_thread = threading.Thread

    def _spy(*args, **kwargs):
        thread = real_thread(*args, **kwargs)
        started.append(thread.name)
        return thread

    with patch("fichero_server.execution.runner.threading.Thread", side_effect=_spy), patch(
        "fichero_server.execution.runner._run_workflow_in_background", new=AsyncMock(return_value=None)
    ):
        r = client.post("/api/workflow-execution/run-tool", json=_body("clean_text", doc))

    assert r.status_code == 202, r.text
    data = r.json()
    assert data["workflow_name"] == "Clean Up Text"
    runs = asyncio.run(get_activity_tracker(str(db.path)).store.get_workflow_run(data["thread_id"]))
    assert runs.workflow_name == "Clean Up Text"
    # the pages' readings feed the one tool; the run is the tool and nothing else
    assert [n["tool"] for n in runs.workflow_snapshot["nodes"]] == ["artifacts_source", "clean_text"]
    assert {(e["source_port"], e["target_port"]) for e in runs.workflow_snapshot["edges"]} == {("text", "text"), ("documents", "documents")}
    assert sum(1 for name in started if name == f"workflow-{data['thread_id']}") == 1


def test_run_alone_refuses_a_tool_whose_kind_of_model_is_not_installed(client, db):
    doc = _page(db)
    with patch("fichero_server.llm.whisper_runtime.is_installed", return_value=False), patch(
        "fichero_server.execution.runner.start_run", new=AsyncMock()
    ) as start:
        r = client.post("/api/workflow-execution/run-tool", json=_body("audio_transcribe", doc))
    assert r.status_code == 400
    assert "speech model" in r.json()["detail"] and "none is installed" in r.json()["detail"]
    start.assert_not_called()


def test_run_alone_refuses_an_unknown_tool(client, db):
    r = client.post("/api/workflow-execution/run-tool", json=_body("no_such_tool", _page(db)))
    assert r.status_code == 404


def test_run_alone_refuses_an_unknown_whisper_size_in_words(client, db):
    doc = _page(db)
    body = _body("audio_transcribe", doc) | {"config": {"whisper_model_size": "gigantic"}}
    with patch("fichero_server.execution.runner.start_run", new=AsyncMock()) as start:
        r = client.post("/api/workflow-execution/run-tool", json=body)
    assert r.status_code == 400
    assert "gigantic" in r.json()["detail"]
    start.assert_not_called()


def test_run_alone_refuses_tools_that_write_a_path_or_run_a_program(client, db):
    doc = _page(db)
    with patch("fichero_server.execution.runner.start_run", new=AsyncMock()) as start:
        for tool in ("cli_agent", "write_file"):
            r = client.post("/api/workflow-execution/run-tool", json=_body(tool, doc))
            assert r.status_code == 400, (tool, r.text)
            assert "cannot be run alone" in r.json()["detail"]
    start.assert_not_called()


def test_run_alone_refuses_a_config_wider_than_the_tools_schema(client, db):
    doc = _page(db)
    with patch("fichero_server.execution.runner.start_run", new=AsyncMock()) as start:
        unknown = client.post("/api/workflow-execution/run-tool", json=_body("clean_text", doc) | {"config": {"shell": "rm -rf /"}})
        wrong = client.post("/api/workflow-execution/run-tool", json=_body("clean_text", doc) | {"config": {"fix_ocr": "yes"}})
        huge = client.post("/api/workflow-execution/run-tool", json=_body("clean_text", doc) | {"config": {"prompt": "x" * 30000}})
    assert [r.status_code for r in (unknown, wrong)] == [400, 400]
    assert huge.status_code == 422  # the request model refuses a body this size before the route reads it
    assert "'shell' is not a setting" in unknown.json()["detail"]
    start.assert_not_called()


def test_run_alone_answers_a_refused_selection_as_execute_does(client, db):
    from fichero_server.api.main import LibraryAccessDeniedError

    doc = _page(db)
    denied = LibraryAccessDeniedError({"detail": "no", "required": "write"})
    with patch("fichero_server.api.routes.workflow_execution.core.write_check", new=AsyncMock(side_effect=denied)):
        alone = client.post("/api/workflow-execution/run-tool", json=_body("clean_text", doc))
        execute = client.post("/api/workflow-execution/execute", json={"workflow_id": "x", "selection": {"kind": "documents", "ids": [doc.id]}})
    assert alone.status_code == execute.status_code
    assert alone.json() == execute.json()


def test_run_alone_answers_a_cloud_refusal_as_execute_does(client, db):
    from fichero_server.llm import EgressRefusedError

    doc = _page(db)
    refused = EgressRefusedError("this page may not leave the Mac")
    with patch("fichero_server.api.routes.workflow_execution.core.validate_workflow_for_execution", side_effect=refused), patch(
        "fichero_server.execution.runner.start_run", new=AsyncMock()
    ) as start:
        r = client.post("/api/workflow-execution/run-tool", json=_body("clean_text", doc))
    assert r.status_code == 400
    assert "this page may not leave the Mac" in r.json()["detail"]["message"] and "refusal" in r.json()["detail"]
    start.assert_not_called()


def test_run_alone_reads_a_json_schema_shaped_config_by_its_properties(client, db):
    """A built-in tool's `config_schema` is a JSON Schema object: its real settings pass, its schema keywords are not settings."""
    doc = _page(db)
    with patch("fichero_server.execution.runner.start_run", new=AsyncMock()) as start:
        real = client.post("/api/workflow-execution/run-tool", json=_body("summarize", doc) | {"config": {"style": "bullets"}})
        keyword = client.post("/api/workflow-execution/run-tool", json=_body("summarize", doc) | {"config": {"type": "object"}})
        props = client.post("/api/workflow-execution/run-tool", json=_body("summarize", doc) | {"config": {"properties": {}}})
        wrong = client.post("/api/workflow-execution/run-tool", json=_body("summarize", doc) | {"config": {"style": "poem"}})
    assert real.status_code == 202, real.text
    assert [r.status_code for r in (keyword, props, wrong)] == [400, 400, 400]
    assert "'type' is not a setting" in keyword.json()["detail"]
    assert "'properties' is not a setting" in props.json()["detail"]
    assert start.call_count == 1


def test_run_alone_bounds_the_request_before_the_route_reads_it(client, db):
    doc = _page(db)
    with patch("fichero_server.execution.runner.start_run", new=AsyncMock()) as start:
        long_name = client.post("/api/workflow-execution/run-tool", json=_body("x" * 101, doc))
        odd_name = client.post("/api/workflow-execution/run-tool", json=_body("clean_text; rm", doc))
        many_keys = client.post("/api/workflow-execution/run-tool", json=_body("clean_text", doc) | {"config": {f"k{i}": 1 for i in range(65)}})
    assert [r.status_code for r in (long_name, odd_name, many_keys)] == [422, 422, 422]
    start.assert_not_called()
