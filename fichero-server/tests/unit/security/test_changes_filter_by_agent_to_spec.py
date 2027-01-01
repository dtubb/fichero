"""multiuser.agent-shown-and-filterable (#9433 step 2.3): the change list (`GET /api/actions/audit`) names the agent on each
row and takes `agent=` and `since=`, so "changes by worker X today" is one call.

Spec: docs/contributor_manual/specs/transport/multiuser-always-on.md, section I.
"""

# ruff: noqa: F811  -- pytest fixtures are passed by name; the parameter shadows the imported fixture on purpose
from tests.signed_in import signed_in_client
from tests.unit.security.test_agent_cannot_confirm_to_spec import _agent_headers
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401


def _note(harness, headers, body):
    done = harness.client().post("/api/actions/invoke", headers=headers, json={"name": "note.create", "params": {"body": body}})
    assert done.status_code == 200, done.text


def _list(harness, headers, **query):
    got = harness.client().get("/api/actions/audit", headers=headers, params=query)
    assert got.status_code == 200, got.text
    return got.json()["items"]


def test_the_change_list_names_and_filters_by_agent(harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    person = signed_in_client(harness, users["owner"], kind="app", name="Fichero")
    one = _agent_headers(harness, "worker:one")
    two = _agent_headers(harness, "worker:two")
    _note(harness, one, "by one")
    _note(harness, two, "by two")
    _note(harness, person.headers, "by a person")

    rows = _list(harness, person.headers, limit=50)
    assert {r["agent"] for r in rows if r["action_name"] == "note.create"} == {"worker:one", "worker:two", None}

    mine = _list(harness, person.headers, agent="worker:one")
    assert [r["agent"] for r in mine] == ["worker:one"]
    assert _list(harness, person.headers, agent="worker:nobody") == []


def test_since_keeps_only_newer_rows(harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    person = signed_in_client(harness, users["owner"], kind="app", name="Fichero")
    one = _agent_headers(harness, "worker:one")
    _note(harness, one, "today")
    assert _list(harness, person.headers, agent="worker:one", since="2000-01-01T00:00:00Z")
    assert _list(harness, person.headers, agent="worker:one", since="2999-01-01T00:00:00Z") == []


def test_the_folded_activity_frame_carries_the_agent():
    from fichero_server.api.change_stream import ChangeEvent
    from fichero_server.api.routes.system.activity import _change_event_to_activity_response

    frame = _change_event_to_activity_response(ChangeEvent(type="note.created", agent="worker:one"))
    assert frame.metadata["agent"] == "worker:one"
    assert "agent" not in _change_event_to_activity_response(ChangeEvent(type="note.created")).metadata
