"""`run.fail.mcp-says-the-fix` (#6354): a failed run's `failure` reaches an MCP caller intact, and an engine error that carries it names
the tool that does each action; a bug in Fichero names the bug-report tool first."""
from __future__ import annotations

import json

import pytest

from fichero_mcp import openapi_runtime
from fichero_mcp.openapi_runtime import EngineError, _with_ways_through

FAILURE = {"kind": "no-credit", "words": "OpenRouter has no credit left.", "fix": "Add credit, then run it again.",
           "actions": [{"kind": "open-settings", "control": "settings.ai.providers"}, {"kind": "choose-model"}, {"kind": "retry"}]}
BUG = {"kind": "unexpected", "words": "w", "fix": "This is a bug in Fichero.", "actions": [{"kind": "retry"}, {"kind": "report-bug"}]}


def test_the_message_names_the_tool_for_each_action_and_the_failure_stays_intact():
    out = _with_ways_through({"message": "The run failed.", "failure": FAILURE})
    assert out["failure"] == FAILURE
    assert "Fix: Add credit, then run it again." in out["message"]
    for tool in ("fichero_providers_set_api_key", "fichero_workflow_run", "fichero_activity_retry_job"):
        assert tool in out["message"], tool


def test_a_bug_in_fichero_names_the_bug_report_tool_first():
    message = _with_ways_through({"failure": BUG})["message"]
    assert message.index("fichero_activity_post_job_bug_report") < message.index("fichero_activity_retry_job")


def test_a_detail_with_no_failure_is_left_alone():
    assert _with_ways_through({"message": "x"}) == {"message": "x"}


def test_a_failed_status_answer_reaches_the_caller_with_its_failure_intact_and_an_error_detail_names_the_tools():
    import httpx
    from fichero_cli.client import FicheroClient

    status = {"thread_id": "t1", "status": "failed", "failure": FAILURE}
    ok = lambda: FicheroClient(base_url="http://engine.test", token="t",  # noqa: E731
                               transport=httpx.MockTransport(lambda request: httpx.Response(200, json=status)))
    openapi_runtime.configure(ok, ok)
    assert openapi_runtime.call("GET", "/api/workflow-execution/threads/t1/status")["failure"] == FAILURE
    bad = lambda: FicheroClient(base_url="http://engine.test", token="t",  # noqa: E731
                                transport=httpx.MockTransport(lambda request: httpx.Response(
                                    409, json={"detail": {"message": "The run failed.", "failure": FAILURE}})))
    openapi_runtime.configure(bad, bad)
    try:
        openapi_runtime.call("POST", "/api/workflow-execution/execute", json={})
    except EngineError as err:
        said = json.loads(str(err))["detail"]
        assert said["failure"] == FAILURE and "fichero_activity_retry_job" in said["message"]
    else:
        raise AssertionError("the error did not reach the tool")


# `runner.cli-mcp.same-words`: a row paused for a cause and a failed remote job reach an MCP caller as the jobs list serves them.
PAUSED = {"kind": "no-credit", "pauses": True, "words": "OpenRouter has no credit left, so the run is paused.",
          "fix": "Add credit at OpenRouter, then Continue.",
          "actions": [{"kind": "resume"}, {"kind": "open-settings", "control": "settings.ai.providers"}]}
REMOTE = {"kind": "network", "words": "Fichero could not reach Hugging Face, so the run stopped.",
          "fix": "Check the connection, then run it again.", "actions": [{"kind": "retry"}]}


def test_a_paused_row_and_a_failed_remote_job_reach_the_caller_with_their_failures_intact():
    import httpx
    from fichero_cli.client import FicheroClient

    jobs = {"paused": False, "jobs": [{"id": "held-1", "kind": "embed-page", "state": "paused", "failure": PAUSED},
                                      {"id": "remote-7", "kind": "remote-read", "state": "failed", "failure": REMOTE}]}
    ok = lambda: FicheroClient(base_url="http://engine.test", token="t",  # noqa: E731
                               transport=httpx.MockTransport(lambda request: httpx.Response(200, json=jobs)))
    openapi_runtime.configure(ok, ok)
    listed = openapi_runtime.call("GET", "/api/activity/jobs")["jobs"]
    assert [j["failure"] for j in listed] == [PAUSED, REMOTE]


def test_a_parked_recipe_runs_block_reaches_the_caller_with_its_failure_intact():
    import httpx
    from fichero_cli.client import FicheroClient

    block = {"id": "recipe-9", "recipe": "Read the diaries", "state": "waiting",
             "reason": "Paused: Out of credit at OpenRouter", "failure": {**PAUSED, "step": "Read each line"}}
    ok = lambda: FicheroClient(base_url="http://engine.test", token="t",  # noqa: E731
                               transport=httpx.MockTransport(lambda request: httpx.Response(200, json={
                                   "jobs": [], "activity": {"live": [block]}})))
    openapi_runtime.configure(ok, ok)
    assert openapi_runtime.call("GET", "/api/activity/jobs")["activity"]["live"] == [block]


def test_a_pause_names_the_tool_that_continues_it_not_the_one_that_runs_it_again():
    message = _with_ways_through({"message": "The run is paused.", "failure": PAUSED})["message"]
    assert "fichero_activity_set_job_paused" in message and "paused=false" in message
    assert "fichero_activity_retry_job" not in message
    assert "fichero_activity_retry_job" in _with_ways_through({"failure": REMOTE})["message"]


# `fichero_workflow_run` with `wait` (`run.fail.mcp-says-the-fix`): a failed run is an error carrying the run's failure.
def _engine(monkeypatch, statuses: list[dict]):
    """The MCP server over a stub engine: `execute` answers a thread id, the status route answers `statuses` in turn, and the
    activity log has the terminal event once the last status is the one left, if it is a stopped run's. Returns the requests."""
    import httpx
    from fichero_cli import __main__ as cli
    from fichero_cli.client import FicheroClient
    from fichero_mcp import server

    asked: list[tuple[str, str]] = []
    left = list(statuses)

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append((request.method, request.url.path))
        if request.url.path.endswith("/execute"):
            return httpx.Response(202, json={"thread_id": "t1", "status": "accepted"})
        if request.url.path == "/api/activity":
            event = {"id": "e1", "type": f"workflow_{left[0]['status']}", "level": "info", "timestamp": "t", "message": "m"}
            return httpx.Response(200, json=[event] if len(left) == 1 and event["type"] in cli._TERMINAL_ACTIVITY_TYPES else [])
        return httpx.Response(200, json={"workflow_id": "wf", "workflow_name": "W", **(left.pop(0) if len(left) > 1 else left[0])})

    stub = lambda: FicheroClient(base_url="http://engine.test", token="t", transport=httpx.MockTransport(answer))  # noqa: E731
    monkeypatch.setattr(server, "_client", stub)
    monkeypatch.setattr(server, "_mutating_client", stub)
    monkeypatch.setattr("time.sleep", lambda seconds: None)
    openapi_runtime.configure(lambda: server._client(), lambda: server._mutating_client())
    return server, asked


def test_the_run_tool_takes_wait_beside_every_argument_of_the_generated_tool():
    import asyncio
    import inspect

    from fichero_mcp import server
    from fichero_mcp.openapi_tools_generated import fichero_workflow_execution_execute as generated

    tool = next(t for t in asyncio.run(server.mcp.list_tools()) if t.name == "fichero_workflow_run")
    properties = tool.input_schema["properties"]
    assert properties["wait"]["type"] == "boolean" and "wait_seconds" in properties
    assert set(inspect.signature(generated).parameters) <= set(properties)
    assert tool.input_schema["required"] == ["workflow_id"]


def test_run_with_wait_on_a_run_that_fails_is_an_error_carrying_the_failure_and_naming_the_tools(monkeypatch):
    server, asked = _engine(monkeypatch, [{"thread_id": "t1", "status": "running"},
                                          {"thread_id": "t1", "status": "failed", "failure": FAILURE}])
    with pytest.raises(EngineError) as raised:
        server.fichero_workflow_run(workflow_id="wf", wait=True)
    said = json.loads(str(raised.value))["detail"]
    assert said["failure"] == FAILURE and said["thread_id"] == "t1"
    assert said["message"].startswith("OpenRouter has no credit left.") and "Fix: Add credit" in said["message"]
    assert "fichero_activity_retry_job" in said["message"] and "fichero_providers_set_api_key" in said["message"]
    assert asked[0] == ("POST", "/api/workflow-execution/execute") and len(asked) == 6, asked


def test_a_status_that_says_completed_between_two_nodes_does_not_end_the_wait(monkeypatch):
    """#1088: the wait ends on the run's terminal activity event, so the failure that comes after is the error raised."""
    server, _asked = _engine(monkeypatch, [{"thread_id": "t1", "status": "completed"},
                                           {"thread_id": "t1", "status": "failed", "failure": FAILURE}])
    with pytest.raises(EngineError) as raised:
        server.fichero_workflow_run(workflow_id="wf", wait=True)
    assert json.loads(str(raised.value))["detail"]["failure"] == FAILURE


def test_run_with_wait_on_a_bug_names_the_bug_report_tool_first(monkeypatch):
    server, _asked = _engine(monkeypatch, [{"thread_id": "t1", "status": "failed", "failure": BUG}])
    with pytest.raises(EngineError) as raised:
        server.fichero_workflow_run(workflow_id="wf", wait=True)
    message = json.loads(str(raised.value))["detail"]["message"]
    assert message.index("fichero_activity_post_job_bug_report") < message.index("fichero_activity_retry_job")


def test_run_with_wait_on_a_run_that_completes_answers_its_last_status(monkeypatch):
    server, _asked = _engine(monkeypatch, [{"thread_id": "t1", "status": "accepted"}, {"thread_id": "t1", "status": "running"},
                                           {"thread_id": "t1", "status": "completed", "failure": None}])
    assert server.fichero_workflow_run(workflow_id="wf", wait=True)["status"] == "completed"


def test_run_with_wait_on_a_run_paused_for_a_cause_answers_the_status_with_its_failure_intact(monkeypatch):
    server, _asked = _engine(monkeypatch, [{"thread_id": "t1", "status": "paused", "failure": PAUSED}])
    answer = server.fichero_workflow_run(workflow_id="wf", wait=True)
    assert answer["status"] == "paused" and answer["failure"] == PAUSED


def test_run_without_wait_starts_the_run_and_asks_for_no_status(monkeypatch):
    server, asked = _engine(monkeypatch, [{"thread_id": "t1", "status": "failed", "failure": FAILURE}])
    assert server.fichero_workflow_run(workflow_id="wf")["thread_id"] == "t1"
    assert asked == [("POST", "/api/workflow-execution/execute")]


def test_a_wait_that_runs_out_is_an_error_naming_the_run(monkeypatch):
    from fichero_cli import FicheroError

    server, _asked = _engine(monkeypatch, [{"thread_id": "t1", "status": "running"}])
    with pytest.raises(FicheroError, match="Timed out after 0s waiting for workflow thread t1"):
        server.fichero_workflow_run(workflow_id="wf", wait=True, wait_seconds=0)
