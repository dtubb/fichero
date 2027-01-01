"""multiuser.agent-recorded-on-every-change (#9433 step 2.2): an action an agent session runs stamps the agent on the audit
row and on the change event, once, in the action layer; a person's own action carries none.

Spec: docs/contributor_manual/specs/transport/multiuser-always-on.md, section I.
"""

# ruff: noqa: F811  -- pytest fixtures are passed by name; the parameter shadows the imported fixture on purpose
import pytest

from fichero_server.api import change_stream
from fichero_server.models import ActionAudit
from tests.signed_in import signed_in_client
from tests.unit.security.test_agent_cannot_confirm_to_spec import _agent_headers
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401

#: one action per domain, each run through the real `/api/actions/invoke` route
DOMAIN_ACTIONS = [
    ("note", "note.create", {"body": "an agent's note"}),
    ("entity", "entity.create", {"canonical_name": "An agent's entity"}),
]


def _capture(monkeypatch):
    seen = []
    real = change_stream._change_hub.emit
    monkeypatch.setattr(change_stream._change_hub, "emit", lambda lib, ev: (seen.append(ev), real(lib, ev))[1])
    return seen


def _invoke(harness, headers, name, params):
    return harness.client().post("/api/actions/invoke", headers=headers, json={"name": name, "params": params})


def _audit(harness, name):
    from fichero_server.db.manager import db_manager

    return [r for r in db_manager.get_database(harness.library).query(ActionAudit) if r.action_name == name]


@pytest.mark.parametrize("domain,name,params", DOMAIN_ACTIONS)
def test_each_action_domain_stamps_agent_through_its_route(domain, name, params, harness, monkeypatch):
    _multiuser_on(harness, monkeypatch)
    agent = _agent_headers(harness, "worker:stamp")
    seen = _capture(monkeypatch)

    done = _invoke(harness, agent, name, params)
    assert done.status_code == 200, done.text

    (row,) = _audit(harness, name)
    assert row.device["agent"] == "worker:stamp"
    assert row.actor == "owner"
    events = [e for e in seen if e.type.startswith(domain)]
    assert events, [e.type for e in seen]
    assert {e.agent for e in events} == {"worker:stamp"}


def test_a_persons_own_action_carries_no_agent(harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    person = signed_in_client(harness, users["owner"], kind="app", name="Fichero")
    seen = _capture(monkeypatch)

    done = _invoke(harness, person.headers, "note.create", {"body": "a person's note"})
    assert done.status_code == 200, done.text

    (row,) = _audit(harness, "note.create")
    assert "agent" not in (row.device or {})
    assert {e.agent for e in seen if e.type.startswith("note")} == {None}


def test_a_run_an_agent_starts_names_the_agent():
    from fichero_server.actions.registry import ActionContext, started_by_for

    agent = ActionContext(actor="owner", device={"id": "c1", "name": "host", "kind": "cli", "agent": "worker:x"})
    assert started_by_for(agent) == "worker:x for owner"
