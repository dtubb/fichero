"""multiuser.agent-proposes-person-confirms (#9433 step 2.4): an agent session calling a confirm action (a verdict, a
merge) gets 403 with the stable code `agent_cannot_confirm`, and nothing changes; a person's session is not held back.

Spec: docs/contributor_manual/specs/transport/multiuser-always-on.md, section I.
"""

# ruff: noqa: F811  -- pytest fixtures are passed by name; the parameter shadows the imported fixture on purpose
import pytest

from tests.signed_in import new_key, signed_in_client, uds_client
from tests.unit.security.test_agent_identity_to_spec import BASE, PEER, _bootstrap, _sign_in
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401

CONFIRM_ACTIONS = ["check.verdict", "entity.merge", "claim.merge", "classification.merge"]
CODE = "agent_cannot_confirm"


def _agent_headers(harness, label):
    key, pem = new_key()
    made = uds_client(harness, PEER).post(BASE, json={"agent": label, "public_key_pem": pem}, headers=_bootstrap(harness))
    assert made.status_code == 200, made.text
    signed = _sign_in(harness, key, made.json()["id"])
    assert signed.status_code == 200, signed.text
    return {"Authorization": f"Bearer {signed.json()['session_token']}"}


def _invoke(harness, headers, name):
    return harness.client().post("/api/actions/invoke", headers=headers, json={"name": name, "params": {}})


@pytest.mark.parametrize("name", CONFIRM_ACTIONS)
def test_agent_cannot_confirm(name, harness, monkeypatch):
    users = _multiuser_on(harness, monkeypatch)
    agent = _agent_headers(harness, "worker:confirm-test")
    person = signed_in_client(harness, users["owner"], kind="app", name="Fichero")

    refused = _invoke(harness, agent, name)
    assert refused.status_code == 403, refused.text
    assert refused.json()["detail"] == "an agent proposes; a person confirms"

    # The same call from a person is not refused for being an agent (empty params: it fails later, in validation).
    allowed = _invoke(harness, person.headers, name)
    assert allowed.status_code != 403 and CODE not in allowed.text, allowed.text


def test_the_refusal_carries_the_stable_code():
    from types import SimpleNamespace

    from fichero_server.actions.registry import ActionContext, ActionRegistry, registry
    from fichero_server.api.auth import library_access_denial_payload
    from fichero_server.security import authz

    agent = ActionContext(actor="owner", device={"id": "c1", "name": "worker:x", "kind": "cli", "agent": "worker:x"})
    with pytest.raises(authz.AuthorizationError) as refused:
        ActionRegistry.invoke(registry, None, "check.verdict", {}, agent)
    assert refused.value.required == authz.REQUIRED_PERSON
    payload = library_access_denial_payload(
        SimpleNamespace(state=SimpleNamespace()), "/x", required=refused.value.required, detail=str(refused.value)
    )
    assert payload["code"] == CODE


def test_an_agent_may_still_run_an_action_that_confirms_nothing(harness, monkeypatch):
    _multiuser_on(harness, monkeypatch)
    agent = _agent_headers(harness, "worker:reader")
    response = _invoke(harness, agent, "check.verdict_does_not_exist")
    assert CODE not in response.text
