"""Coverage for derived-store rebuild routes.

#4982: the KG reset route (`POST /kg/reset`, `reset_kg`) and its ONLY test
(`test_reset_deletes_all_knowledge_graph_rows`, against a `FakeDB` whose
`delete(model, row_id)` faked a two-argument signature `Database.delete`
never actually had) are both deleted, not repaired — see
`test_routes_kg_reset_removed.py` for what replaces them.
"""

from __future__ import annotations

import asyncio

import pytest

from fichero_server.api.routes.kg import rebuild as routes
from fichero_server.models import ActionAudit

STATS = {"entities": 1, "claims": 2, "entity_vectors_indexed": 1, "claim_vectors_indexed": 2, "triples_written": 3}


def _started(db, action_name: str) -> list[ActionAudit]:
    return [row for row in db.all(ActionAudit) if row.action_name == action_name]


def test_rebuild_uses_default_options(db, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "fichero_server.knowledge.rebuild.rebuild_kg",
        lambda db, *, vectors, triples: calls.append((db, vectors, triples)) or STATS)

    response = asyncio.run(routes.rebuild_kg(request=None, db=db, actor="alice"))

    assert calls == [(db, True, True)]
    assert response.entities == 1
    assert response.triples_written == 3


def test_rebuild_forwards_disabled_stages(db, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "fichero_server.knowledge.rebuild.rebuild_kg",
        lambda db, *, vectors, triples: calls.append((db, vectors, triples)) or STATS)

    asyncio.run(routes.rebuild_kg(routes.RebuildRequest(vectors=False, triples=True), db=db, actor="alice"))

    assert calls == [(db, False, True)]


def test_a_rebuild_is_a_job_whose_start_is_one_audit_row(db, monkeypatch):
    """audit.every-mutating-route-uses-the-registry (#4831): the action records the start and the job id; the
    rebuild runs after that row is written, on a job row that is running, and the row ends done."""
    seen = []

    def fake_rebuild(db, *, vectors, triples):
        row = _started(db, "kg.rebuild")[0]
        seen.append(db.execute_fetchone("SELECT state, kind FROM jobs WHERE id = ?", [row.after["job_id"]]))
        return STATS

    monkeypatch.setattr("fichero_server.knowledge.rebuild.rebuild_kg", fake_rebuild)

    asyncio.run(routes.rebuild_kg(routes.RebuildRequest(vectors=False, triples=True), db=db, actor="alice"))

    rows = _started(db, "kg.rebuild")
    assert len(rows) == 1 and rows[0].actor == "alice"
    assert rows[0].after["request"] == {"vectors": False, "triples": True}
    assert seen == [("running", "kg-rebuild")]
    assert db.execute_fetchone("SELECT state FROM jobs WHERE id = ?", [rows[0].after["job_id"]]) == ("done",)


def test_a_rebuild_that_raises_ends_its_job_failed(db, monkeypatch):
    def broken(db, *, vectors, triples):
        raise RuntimeError("the vector store is gone")

    monkeypatch.setattr("fichero_server.knowledge.rebuild.rebuild_kg", broken)

    with pytest.raises(RuntimeError):
        asyncio.run(routes.rebuild_kg(request=None, db=db, actor="alice"))

    job_id = _started(db, "kg.rebuild")[0].after["job_id"]
    state, reason = db.execute_fetchone("SELECT state, reason FROM jobs WHERE id = ?", [job_id])
    assert state == "failed" and reason


@pytest.mark.parametrize("name, params", [
    ("kg.rebuild", {}),
    ("pykeen.train", {}),
    ("kg.predictions.apply", {"run_id": "run-1"}),
])
def test_a_job_start_action_run_from_another_door_is_refused_and_leaves_no_row(db, client, monkeypatch, tmp_path, name, params):
    """The action only records the start of work its own route does. Invoked through `POST /api/actions/invoke`
    (the door MCP and AppleScript use too) it answers 409 and writes no job row and no audit row."""
    import os

    import fichero_server.api.routes.kg.predictions  # noqa: F401  (registers kg.predictions.apply)
    import fichero_server.api.routes.kg.pykeen  # noqa: F401  (registers pykeen.train)
    from fichero_server.execution import jobs

    roots = [os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", ""), str(tmp_path), str(tmp_path.resolve())]
    monkeypatch.setenv("FICHERO_LIBRARY_ALLOWED_ROOTS", os.pathsep.join(r for r in roots if r))
    jobs._ensure(db)

    response = client.post("/api/actions/invoke", json={"name": name, "params": params})

    assert response.status_code == 409, response.text
    assert db.execute_fetchone("SELECT count(*) FROM jobs") == (0,)
    assert not _started(db, name)
