"""`sharing.account-changes-are-audited` (#5792): the audit-verification route reports the app chain beside the library chain."""
from __future__ import annotations

from fichero_server.models import ActionAudit


def _three_account_changes(app_db):
    for n in range(3):
        app_db.save_chained_account_audit(ActionAudit(
            action_name="user.update", actor="bootstrap", target_ids=[f"u{n}"], params={"n": n},
        ))


def test_the_audit_route_reports_the_app_chain_beside_the_library_chain(app_db, client):
    _three_account_changes(app_db)
    response = client.get("/api/actions/audit/verify")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True
    assert body["app"]["ok"] is True and body["app"]["checked"] == 3
    assert body["library"]["ok"] is True
    victim = app_db.list_action_audits()[0]
    app_db.conn.execute("UPDATE actionaudits SET actor = 'x' WHERE id = ?", [victim.id])
    app_db.conn.commit()
    body = client.get("/api/actions/audit/verify").json()
    assert body["ok"] is False and body["app"]["status"] == "tampered" and body["library"]["ok"] is True
