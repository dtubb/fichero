"""One record per research folder (`research.folder.one-record`, #6962)."""

from __future__ import annotations

from fichero_server.db import Database
from fichero_server.models import Conversation, DocType, Document
from fichero_server.models.research import ResearchProject

BASE = "/api/research"


def _legacy_row_count(db: Database) -> int:
    table = db._sql_table_name(ResearchProject)
    return db.execute_fetchone(f"SELECT COUNT(*) FROM {table}")[0]


def test_create_makes_one_folder_and_no_second_row(client, db):
    created = client.post(f"{BASE}/projects", json={"name": "Letters"}).json()

    folder = db.get(Document, created["id"])
    assert folder.doc_type == DocType.folder
    assert folder.prototype_key == "research_workspace"
    assert _legacy_row_count(db) == 0
    assert client.get(f"{BASE}/projects/{created['id']}").json()["name"] == "Letters"


def test_trash_takes_the_research_with_the_folder_and_put_back_returns_it(client, db):
    created = client.post(f"{BASE}/projects", json={"name": "Letters"}).json()
    pid = created["id"]
    plan = client.post(f"{BASE}/plans", json={"project_id": pid, "name": "Phase 1"}).json()

    assert client.delete(f"{BASE}/projects/{pid}").status_code == 200
    assert db.get(Document, pid).deleted_at is not None
    assert db.get(Document, plan["id"]).deleted_at is not None
    assert client.get(f"{BASE}/projects").json()["count"] == 0
    assert client.get(f"{BASE}/projects/{pid}").status_code == 404

    assert client.post(f"/api/documents/{pid}/restore").status_code == 200
    assert [p["id"] for p in client.get(f"{BASE}/projects").json()["items"]] == [pid]
    assert db.get(Document, plan["id"]).deleted_at is None


def test_chat_saved_folder_is_a_research_folder(client, db):
    db.save(Conversation(id="c-1", title="Chat", messages=[{"role": "user", "content": "Hi"}]))

    saved = client.post("/api/chat/conversations/c-1/workspace", json={}).json()

    folder = db.get(Document, saved["id"])
    assert folder.prototype_key == "research_workspace"
    assert folder.metadata["workspace_kind"] == "research"
    assert [p["id"] for p in client.get(f"{BASE}/projects").json()["items"]] == [saved["id"]]
    assert client.get("/api/documents/workspaces").json()["count"] == 0


def test_open_converts_older_rows_once_and_keeps_ids(tmp_path):
    path = tmp_path / "lib.duckdb"
    first = Database(path)
    legacy = ResearchProject(id="old-research", name="Old research")
    table = first._sql_table_name(ResearchProject)
    first._ensure_table(ResearchProject)
    data = first._dump_row(legacy)
    cols = list(data)
    first._execute(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('$' + c for c in cols)})", data
    )
    first.save(
        Document(
            id="old-agent",
            name="Old chat",
            doc_type=DocType.folder,
            node_kind="workspace",
            is_workspace=True,
            metadata={"workspace_kind": "agent", "message_history_ref": "c-9"},
        )
    )
    first.close()

    second = Database(path)
    try:
        converted = second.get(Document, "old-research")
        agent = second.get(Document, "old-agent")
        assert converted.prototype_key == "research_workspace"
        assert agent.prototype_key == "research_workspace"
        assert agent.metadata["workspace_kind"] == "research"
        assert agent.metadata["message_history_ref"] == "c-9"
        assert _legacy_row_count(second) == 0
        assert {p.id for p in second.all(ResearchProject)} == {"old-research", "old-agent"}

        second.save(ResearchProject(id="old-research", name="Renamed"))
        stamps = (second.get(Document, "old-research").updated_at, agent.updated_at)
    finally:
        second.close()

    third = Database(path)
    try:
        assert third.get(ResearchProject, "old-research").name == "Renamed"
        assert (third.get(Document, "old-research").updated_at, third.get(Document, "old-agent").updated_at) == stamps
    finally:
        third.close()


def test_folder_made_with_the_research_survives_reopen_with_no_second_row(tmp_path):
    path = tmp_path / "lib.duckdb"
    first = Database(path)
    first.save(ResearchProject(id="new-research", name="Letters"))
    first.close()

    second = Database(path)
    try:
        folder = second.get(Document, "new-research")
        assert folder.prototype_key == "research_workspace"
        assert _legacy_row_count(second) == 0
        assert second.get(ResearchProject, "new-research").name == "Letters"
        assert [p.id for p in second.all(ResearchProject)] == ["new-research"]
    finally:
        second.close()
