"""#8261: a lean (summary) listing and the audit log do not read the columns they drop."""
from __future__ import annotations

from datetime import timedelta

from fichero_server.db import Database
from fichero_server.models import ActionAudit, DocType, Document
from fichero_server.core.timeutil import utc_now


def _read_columns(monkeypatch) -> list[str]:
    seen: list[str] = []
    real = Database._read_fetch_with_columns

    def spy(self, sql, *a, **k):
        seen.append(sql)
        return real(self, sql, *a, **k)

    monkeypatch.setattr(Database, "_read_fetch_with_columns", spy)
    return seen


def _folder_with_pages(db) -> Document:
    parent = Document(name="F", doc_type=DocType.folder)
    db.save(parent)
    for n in range(3):
        db.save(Document(name=f"p{n}", doc_type=DocType.file, parent_id=parent.id, page_content="TEXT" * 50))
    return parent


def test_a_summary_children_listing_does_not_read_page_content(client, db, monkeypatch):
    parent = _folder_with_pages(db)
    sql = _read_columns(monkeypatch)
    r = client.get(f"/api/documents/{parent.id}/children", params={"summary": True})
    assert r.status_code == 200, r.text
    assert [i["name"] for i in r.json()["items"]] == ["p0", "p1", "p2"]
    assert any("EXCLUDE (page_content" in s for s in sql), sql
    assert "TEXT" not in r.text


def test_a_full_children_listing_still_reads_page_content(client, db, monkeypatch):
    parent = _folder_with_pages(db)
    sql = _read_columns(monkeypatch)
    r = client.get(f"/api/documents/{parent.id}/children")
    assert r.json()["items"][0]["page_content"].startswith("TEXT")
    assert not any("EXCLUDE" in s for s in sql)


def test_a_summary_document_list_does_not_read_page_content(client, db, monkeypatch):
    parent = _folder_with_pages(db)
    sql = _read_columns(monkeypatch)
    r = client.get("/api/documents", params={"summary": True, "parent_id": parent.id, "limit": 2})
    assert [i["name"] for i in r.json()["items"]] == ["p0", "p1"]
    assert any("EXCLUDE (page_content" in s for s in sql), sql


def test_the_audit_log_is_the_newest_page_read_without_its_payloads(client, db, monkeypatch):
    now = utc_now()
    for n in range(5):
        db.save(ActionAudit(action_name=f"a{n}", created_at=now + timedelta(seconds=n), before={"big": "x"}, after={"big": "y"}))
    seen: list[str] = []
    real = Database._execute_fetch_with_columns

    def spy(self, sql, *a, **k):
        seen.append(sql)
        return real(self, sql, *a, **k)

    monkeypatch.setattr(Database, "_execute_fetch_with_columns", spy)
    r = client.get("/api/actions/audit", params={"limit": 2})
    assert r.status_code == 200, r.text
    assert [i["action_name"] for i in r.json()["items"]] == ["a4", "a3"]
    assert any("LIMIT $limit" in s and "EXCLUDE (before, after)" in s for s in seen), seen
