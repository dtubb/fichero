"""The agent-write policy engine keeps its rules and its audit trail across an engine restart (#4161).

Spec: `audit.write-policy-durable` in docs/contributor_manual/specs/harness/audited-action-layer.md.
Every case goes through the real routes; a restart is the app database closed and opened again at the
same path, with the process-wide engine dropped.
"""

import fichero_server.db.app as app_db_module
import fichero_server.llm.orchestration_policy as policy_module
from fichero_server.db.app import AppDatabase

FACTORY_RULES = {"High Confidence Auto-Approve", "Medium Confidence Review", "Entity Deletion Protection"}

WRITE = {
    "agent_id": "agent-7",
    "agent_name": "Reader",
    "operation": "delete",
    "entity_type": "entities",
    "entity_id": "e-1",
    "justification": "a duplicate",
}


def _restart(app_db) -> AppDatabase:
    """Close the app database and open it again at the same path, as an engine restart does."""
    path = app_db.path
    app_db.close()
    reopened = AppDatabase(path=path)
    app_db_module._app_db = reopened
    policy_module._policy_engine = None
    return reopened


def _rule_names(client) -> list[str]:
    r = client.get("/api/policies/orchestration", params={"active_only": False})
    assert r.status_code == 200, r.text
    return [rule["name"] for rule in r.json()["rules"]]


def test_a_created_rule_is_there_after_a_restart(client, app_db):
    r = client.post("/api/policies/orchestration", json={"name": "Deny claim writes", "entity_type": "claims", "action": "deny", "priority": 5})
    assert r.status_code == 201, r.text
    rule_id = r.json()["id"]

    reopened = _restart(app_db)
    try:
        r = client.get(f"/api/policies/orchestration/{rule_id}")
        assert r.status_code == 200, r.text
        assert r.json()["name"] == "Deny claim writes"
        assert r.json()["action"] == "deny"
        # The stored rule decides, not only lists: a claim write is denied by it.
        r = client.post("/api/policies/orchestration/evaluate", json={"entity_type": "claims"})
        assert r.json()["rule_id"] == rule_id
    finally:
        reopened.close()


def test_the_factory_rules_are_seeded_once_and_a_deleted_one_stays_deleted(client, app_db):
    names = _rule_names(client)
    assert set(names) == FACTORY_RULES
    rules = client.get("/api/policies/orchestration").json()["rules"]
    gone = next(rule for rule in rules if rule["name"] == "Medium Confidence Review")
    assert client.delete(f"/api/policies/orchestration/{gone['id']}").status_code == 204

    reopened = _restart(app_db)
    try:
        names = _rule_names(client)
        assert sorted(names) == sorted(FACTORY_RULES - {"Medium Confidence Review"})
    finally:
        reopened.close()


def test_an_updated_rule_keeps_its_change_after_a_restart(client, app_db):
    rules = client.get("/api/policies/orchestration").json()["rules"]
    rule = next(rule for rule in rules if rule["name"] == "Entity Deletion Protection")
    r = client.patch(f"/api/policies/orchestration/{rule['id']}", json={"is_active": False})
    assert r.status_code == 200, r.text

    reopened = _restart(app_db)
    try:
        r = client.get(f"/api/policies/orchestration/{rule['id']}")
        assert r.status_code == 200, r.text
        assert r.json()["is_active"] is False
    finally:
        reopened.close()


def test_a_write_request_and_its_decision_are_in_the_audit_after_a_restart(client, app_db):
    r = client.post("/api/agents/write", json=WRITE)
    assert r.status_code == 200, r.text
    record_id = r.json()["record_id"]
    assert r.json()["state"] == "pending"
    r = client.post("/api/agents/write/approve", params={"record_id": record_id}, json={"approved": False, "reason": "not a duplicate", "approved_by": "owner"})
    assert r.status_code == 200, r.text

    reopened = _restart(app_db)
    try:
        r = client.get(f"/api/agents/write/audit/{record_id}")
        assert r.status_code == 200, r.text
        record = r.json()
        assert record["agent_id"] == "agent-7"
        assert record["operation"] == "delete"
        assert record["state"] == "rejected"
        assert record["approved_by"] == "owner"
        assert record["approval_reason"] == "not a duplicate"
        listing = client.get("/api/agents/write/audit").json()
        assert listing["total"] == 1
        assert listing["rejected_count"] == 1
        # The row itself, not only the engine's copy of it.
        row = reopened.conn.execute("SELECT actor, action, decision, rule_id FROM agent_write_audit WHERE id = ?", [record_id]).fetchone()
        assert row[:3] == ("agent-7", "delete", "rejected")
        assert row[3] == record["policy_rule_id"]
    finally:
        reopened.close()
