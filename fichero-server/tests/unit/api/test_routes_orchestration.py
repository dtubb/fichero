"""Tests for orchestration policy routes.

Orchestration routes manage agent write policies (auto-approve, require
approval, deny) and audit logs. The policy engine is one per process, stored in
the app database; these tests mock get_policy_engine() and check the routes'
shapes only (the stored behaviour: test_agent_write_policy_is_durable.py). Routes use full /api/policies/... paths (mounted at root "").
"""

from unittest.mock import MagicMock, patch

from fichero_server.llm.orchestration_policy import (
    PolicyRule,
    EntityTypeScope,
    PolicyAction,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_rule(
    rule_id: str = "rule-1",
    name: str = "Require approval for claims",
    action: PolicyAction = PolicyAction.require_approval,
) -> PolicyRule:
    return PolicyRule(
        id=rule_id,
        name=name,
        entity_type=EntityTypeScope.claims,
        action=action,
    )


def _make_engine(rules: list | None = None) -> MagicMock:
    engine = MagicMock()
    engine.get_rules.return_value = rules or []
    engine.get_records.return_value = []
    engine._records = {}
    return engine


# ---------------------------------------------------------------------------
# GET /api/policies/orchestration
# ---------------------------------------------------------------------------


class TestListPolicyRules:
    def test_returns_empty_list(self, client):
        engine = _make_engine()
        with patch("fichero_server.api.routes.workflow.orchestration.get_policy_engine", return_value=engine):
            r = client.get("/api/policies/orchestration")
        assert r.status_code == 200
        data = r.json()
        assert "rules" in data
        assert "total" in data
        assert data["total"] == 0

    def test_returns_rules(self, client):
        rule = _make_rule()
        engine = _make_engine([rule])
        with patch("fichero_server.api.routes.workflow.orchestration.get_policy_engine", return_value=engine):
            r = client.get("/api/policies/orchestration")
        assert r.status_code == 200
        assert r.json()["total"] == 1


# ---------------------------------------------------------------------------
# POST /api/policies/orchestration
# ---------------------------------------------------------------------------


class TestCreatePolicyRule:
    def test_create_rule(self, client):
        rule = _make_rule("r-new", "New rule")
        engine = MagicMock()
        engine.add_rule.return_value = rule

        with patch("fichero_server.api.routes.workflow.orchestration.get_policy_engine", return_value=engine):
            r = client.post("/api/policies/orchestration", json={
                "name": "New rule",
                "entity_type": "claims",
                "action": "require_approval",
            })
        assert r.status_code == 201
