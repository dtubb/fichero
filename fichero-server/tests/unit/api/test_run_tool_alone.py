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
