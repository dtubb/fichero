"""A model's write is allowed, held or refused inside `registry.invoke`, and the decision is on its audit row (#7230).

Spec: `audit.agent-write-policy-is-one-gate` in docs/contributor_manual/specs/harness/audited-action-layer.md.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ActionRegistration, ChangeSpec, PolicyHeld, registry
from fichero_server.llm.orchestration_policy import PolicyAction, PolicyEngine, PolicyRule
from fichero_server.models import ActionAudit


class _P(BaseModel):
    value: str


@pytest.fixture
def claim_write():
    ran: list[str] = []

    def _execute(db, params, ctx):
        ran.append(params.value)
        return {"ok": True}, ChangeSpec(domains=["claim"], target_ids=["c-1"], before={"v": 0}, after={"v": 1})

    registry.register(ActionRegistration(name="test.policy_gate", params_model=_P, execute=_execute, domains=["claim"], undoable=False))
    yield ran
    registry._actions.pop("test.policy_gate", None)


def _engine(action: PolicyAction) -> PolicyEngine:
    engine = PolicyEngine()
    for rule in list(engine.get_rules(active_only=False)):
        engine.delete_rule(rule.id)
    engine.add_rule(PolicyRule(name="Claims", entity_type="claims", action=action, priority=1))
    return engine


def _invoke(db, via_mcp: bool):
    return registry.invoke(db, "test.policy_gate", {"value": "x"}, ActionContext(actor="owner", via_mcp=via_mcp))


def test_a_rule_that_holds_stops_a_models_write_and_the_row_says_held(db, claim_write):
    with patch("fichero_server.llm.orchestration_policy.get_policy_engine", return_value=_engine(PolicyAction.require_approval)):
        with pytest.raises(PolicyHeld):
            _invoke(db, via_mcp=True)
    assert claim_write == []
    (row,) = db.query(ActionAudit, action_name="test.policy_gate")
    assert row.policy_decision == "held" and row.policy_rule_id


def test_a_rule_that_denies_is_refused_on_the_row(db, claim_write):
    with patch("fichero_server.llm.orchestration_policy.get_policy_engine", return_value=_engine(PolicyAction.deny)):
        with pytest.raises(PolicyHeld):
            _invoke(db, via_mcp=True)
    (row,) = db.query(ActionAudit, action_name="test.policy_gate")
    assert row.policy_decision == "refused"


def test_an_allowed_write_runs_and_its_row_says_allowed(db, claim_write):
    with patch("fichero_server.llm.orchestration_policy.get_policy_engine", return_value=_engine(PolicyAction.auto_approve)):
        _invoke(db, via_mcp=True)
    assert claim_write == ["x"]
    (row,) = db.query(ActionAudit, action_name="test.policy_gate")
    assert row.policy_decision == "allowed"


def test_a_persons_write_is_not_gated(db, claim_write):
    with patch("fichero_server.llm.orchestration_policy.get_policy_engine", return_value=_engine(PolicyAction.deny)):
        _invoke(db, via_mcp=False)
    assert claim_write == ["x"]
    (row,) = db.query(ActionAudit, action_name="test.policy_gate")
    assert row.policy_decision is None


def test_the_submit_approve_and_audit_routes_are_gone():
    from fichero_server.api.main import app

    assert not [r.path for r in app.routes if getattr(r, "path", "").startswith("/api/agents/write")]


def test_a_deletion_rule_saved_before_operation_existed_holds_deletions_only(tmp_path):
    import json

    from fichero_server.db.app import AppDatabase
    from fichero_server.llm.orchestration_policy import DELETION_RULE_NAME, RULES_SEEDED_SETTING

    store = AppDatabase(path=tmp_path / "app.duckdb")
    old = PolicyRule(name=DELETION_RULE_NAME, entity_type="entities", action=PolicyAction.require_approval, priority=10)
    definition = json.loads(old.model_dump_json())
    definition.pop("operation")
    store.save_orchestration_rule(old.id, name=old.name, definition=json.dumps(definition), enabled=True, created_at=old.created_at)
    store.set_setting(RULES_SEEDED_SETTING, "1")

    engine = PolicyEngine(store)
    assert engine.decide_action("entity.update", ["entity"])[0] is PolicyAction.auto_approve
    assert engine.decide_action("entity.delete", ["entity"])[0] is PolicyAction.require_approval
    assert PolicyEngine(store).get_rule(old.id).operation == "delete"  # stored, so it holds after a restart
