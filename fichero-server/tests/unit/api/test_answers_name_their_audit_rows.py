"""Every answer names its row (`undo.one-path.every-answer-names-its-row`, #5658).

A mutating route that ran audited actions answers the ids of the rows they wrote in the
`X-Fichero-Audit-Ids` response header, in the order written, so the app's one undo helper can
register the step without the response body changing. A route that wrote no row sends no header.
An answer with more rows than `answered_rows.MAX_NAMED_ROWS` names none and sends their count in
`X-Fichero-Audit-Ids-Omitted`.
"""
from __future__ import annotations

from fichero_server.actions import answered_rows
from fichero_server.models import ActionAudit, DocType, Document, Workflow

HEADER = "X-Fichero-Audit-Ids"
OMITTED_HEADER = "X-Fichero-Audit-Ids-Omitted"


def _doc(db, name: str) -> Document:
    doc = Document(name=name, doc_type=DocType.file)
    db.save(doc)
    return doc


def _audit_ids(db) -> set[str]:
    return {row.id for row in db.query(ActionAudit)}


def test_a_silent_audited_route_names_the_row_it_wrote_and_the_row_undoes(client, db):
    doc = _doc(db, "Before")
    before = _audit_ids(db)

    answer = client.put(f"/api/documents/{doc.id}", json={"name": "After"})

    assert answer.status_code == 200, answer.text
    assert "audit_id" not in answer.json(), "the body stays the document; the header carries the row"
    written = _audit_ids(db) - before
    assert written, "the rename is audited"
    named = answer.headers[HEADER].split(",")
    assert set(named) == written
    undone = client.post("/api/actions/audit/undo", json={"audit_ids": named})
    assert undone.status_code == 200, undone.text
    assert db.get(Document, doc.id).name == "Before"


def _delete_a_folder_of_workflows(client, db, count: int):
    """One request, one audited `workflow.delete` per item (`document/folders.py`, `delete_folder`)."""
    for n in range(count):
        db.save(Workflow(name=f"w{n}", folder_path="/to-delete"))
    before = _audit_ids(db)
    answer = client.delete("/api/folders/workflow/folders", params={"folder_path": "/to-delete", "delete_contents": True})
    assert answer.status_code == 200, answer.text
    assert answer.json()["deleted_count"] == count
    rows = [row for row in db.query(ActionAudit) if row.id not in before]
    return answer, [row.id for row in sorted(rows, key=lambda row: row.chain_seq)]


def test_a_route_that_writes_several_rows_names_each_in_the_order_written(client, db):
    answer, written = _delete_a_folder_of_workflows(client, db, 3)

    assert len(written) == 3, "one audit row per deleted workflow"
    assert answer.headers[HEADER].split(",") == written
    assert OMITTED_HEADER not in answer.headers


def test_an_answer_at_the_limit_names_every_row(client, db, monkeypatch):
    monkeypatch.setattr(answered_rows, "MAX_NAMED_ROWS", 3)

    answer, written = _delete_a_folder_of_workflows(client, db, 3)

    assert answer.headers[HEADER].split(",") == written


def test_an_answer_over_the_limit_names_no_row_and_says_how_many_it_left_out(client, db, monkeypatch):
    monkeypatch.setattr(answered_rows, "MAX_NAMED_ROWS", 2)

    answer, written = _delete_a_folder_of_workflows(client, db, 3)

    assert len(written) == 3
    assert HEADER not in answer.headers
    assert answer.headers[OMITTED_HEADER] == "3"


def test_the_undo_route_names_the_row_its_reversal_wrote(client, db):
    doc = _doc(db, "Before")
    renamed = client.put(f"/api/documents/{doc.id}", json={"name": "After"})
    before = _audit_ids(db)

    undone = client.post("/api/actions/audit/undo", json={"audit_ids": renamed.headers[HEADER].split(",")})

    assert undone.status_code == 200, undone.text
    assert set(undone.headers[HEADER].split(",")) == _audit_ids(db) - before == set(undone.json()["audit_ids"])


def test_a_read_and_a_refused_change_send_no_header(client, db):
    doc = _doc(db, "Kept")

    assert HEADER not in client.get(f"/api/documents/{doc.id}").headers
    refused = client.put("/api/documents/no-such-document", json={"name": "After"})
    assert refused.status_code == 404
    assert HEADER not in refused.headers


def test_a_browser_may_read_the_header():
    from fichero_server.api.main import app
    from starlette.middleware.cors import CORSMiddleware

    cors = next(m for m in app.user_middleware if m.cls is CORSMiddleware)
    assert {HEADER, OMITTED_HEADER} <= set(cors.kwargs["expose_headers"])


def test_the_contract_declares_both_headers_on_every_changing_operation():
    from fichero_server.api.main import app

    schema = app.openapi()
    missing = []
    checked = 0
    for path, item in schema["paths"].items():
        for method, operation in item.items():
            if method.upper() not in answered_rows.MUTATING_METHODS:
                continue
            for status, response in operation["responses"].items():
                if not status.startswith("2"):
                    continue
                checked += 1
                headers = response.get("headers", {})
                if HEADER not in headers or OMITTED_HEADER not in headers:
                    missing.append(f"{method.upper()} {path} {status}")
    assert checked > 100, "the walk found the changing operations"
    assert not missing, f"{len(missing)} changing answers do not declare the audit-row headers: {missing[:10]}"


def test_a_read_declares_neither_header():
    from fichero_server.api.main import app

    for path, item in app.openapi()["paths"].items():
        get = item.get("get")
        if get:
            for response in get["responses"].values():
                assert HEADER not in response.get("headers", {}), path
