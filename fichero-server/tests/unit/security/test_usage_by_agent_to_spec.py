"""multiuser.cost-per-identity (#9433 step 2.7): a model call records the person, client, agent and run it was spent for,
set where the call is recorded and never at a call site; a call outside any session records `unattributed`, never a default
agent; the usage totals group by agent and by run.

Spec: docs/contributor_manual/specs/transport/multiuser-always-on.md, section I.
"""

# ruff: noqa: F811  -- pytest fixtures are passed by name; the parameter shadows the imported fixture on purpose
from fichero_server import llm
from fichero_server.actions.registry import ActionContext, ActionRegistration, registry
from fichero_server.llm.usage import aggregate_usage
from pydantic import BaseModel

from tests.unit.security.test_agent_cannot_confirm_to_spec import _agent_headers
from tests.unit.security.test_sharing_probe_2026_10_01 import _multiuser_on, harness  # noqa: F401


def _spend(provider="mock", model="m", tokens=10):
    llm._record_usage(provider, model, "chat", input_tokens=tokens, output_tokens=tokens, total_tokens=2 * tokens)


def _record_as(ctx):
    from fichero_server.llm.usage import spending_as

    bucket: list = []
    token = llm._usage_collector.set(bucket)
    try:
        if ctx is None:
            _spend()
        else:
            with spending_as(ctx):
                _spend()
    finally:
        llm._usage_collector.reset(token)
    return bucket[0]


def _ctx(agent, run_id=None, actor="owner"):
    device = {"id": "c1", "name": "host", "kind": "cli", **({"agent": agent} if agent else {})}
    return ActionContext(actor=actor, client="fichero-cli", device=device, run_id=run_id)


def test_a_call_records_who_it_was_spent_for():
    entry = _record_as(_ctx("worker:ann", run_id="run-1"))
    assert (entry["person"], entry["client"], entry["agent"], entry["run_id"]) == ("owner", "fichero-cli", "worker:ann", "run-1")


def test_a_call_outside_any_session_is_unattributed_with_no_agent():
    entry = _record_as(None)
    assert entry["person"] == "unattributed"
    assert entry["agent"] is None


def test_usage_by_agent_to_spec():
    calls = [_record_as(_ctx("worker:ann", "run-1")), _record_as(_ctx("worker:ann", "run-2")),
             _record_as(_ctx("worker:bob", "run-1")), _record_as(_ctx(None)), _record_as(None)]
    totals = aggregate_usage(calls, grouped=True)
    assert {k: v.model_calls for k, v in totals.by_agent.items()} == {"worker:ann": 2, "worker:bob": 1, "person": 1, "unattributed": 1}
    assert {k: v.total_tokens for k, v in totals.by_run.items()} == {"run-1": 40, "run-2": 20, "none": 40}
    assert totals.by_agent["worker:ann"].total_tokens == 40
    assert totals.by_agent["worker:ann"].calls == []  # a saved run does not keep its calls again per group
    assert aggregate_usage(calls).by_agent == {}  # grouping is asked for, not default


def test_the_action_layer_sets_who_a_call_inside_an_action_was_spent_for(harness, monkeypatch):
    class NoParams(BaseModel):
        pass

    seen: list = []

    def spend(db, params, ctx):
        from fichero_server.actions.registry import ChangeSpec

        seen.append(_record_as_current())
        return {}, ChangeSpec(domains=["note"], target_ids=[], emit_type=None)

    registry.register(ActionRegistration(name="test.spend_9433", params_model=NoParams, domains=["note"], execute=spend))
    try:
        _multiuser_on(harness, monkeypatch)
        agent = _agent_headers(harness, "worker:spender")
        done = harness.client().post("/api/actions/invoke", headers=agent, json={"name": "test.spend_9433", "params": {}})
        assert done.status_code == 200, done.text
    finally:
        registry._actions.pop("test.spend_9433", None)
    assert seen[0]["agent"] == "worker:spender"


def _record_as_current():
    bucket: list = []
    token = llm._usage_collector.set(bucket)
    try:
        _spend()
    finally:
        llm._usage_collector.reset(token)
    return bucket[0]
