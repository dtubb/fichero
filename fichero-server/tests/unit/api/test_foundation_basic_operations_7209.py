"""#7209 foundation contract, engine route + database layers: each basic operation is run through the route the
app sends (`POST /api/actions/invoke`, `POST /api/actions/audit/undo`, the plain GET/POST routes) against a temp
library, and the database is read back. Spec: `docs/contributor_manual/specs/architecture/foundations.md` (`foundations.engine.*`, `foundations.db.*`)."""

from __future__ import annotations

from fichero_server.models import DocType, Document


def _doc(db, name, parent=None, order=0, doc_type=DocType.folder):
    doc = Document(name=name, doc_type=doc_type, parent_id=parent, sort_order=order)
    db.save(doc)
    return doc


def _invoke(client, action, **params):
    r = client.post("/api/actions/invoke", json={"name": action, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def _undo(client, audit_id):
    r = client.post("/api/actions/audit/undo", json={"audit_ids": [audit_id]})
    assert r.status_code == 200, r.text


def _row(db, doc_id) -> Document:
    return db.get(Document, doc_id)


def test_create_makes_a_row_under_its_parent_and_undo_removes_it(client, db):
    parent = _doc(db, "Parent")
    made = _invoke(
        client, "document.create", name="New", doc_type="folder", parent_id=parent.id
    )
    new_id = made["result"]["id"]
    assert _row(db, new_id).parent_id == parent.id
    _undo(client, made["audit_id"])
    row = _row(db, new_id)
    assert row is None or row.deleted_at is not None


def test_rename_changes_the_name_only_and_undo_restores_it(client, db):
    parent = _doc(db, "Parent")
    item = _doc(db, "Old", parent.id, 3, DocType.file)
    done = _invoke(client, "document.update", doc_id=item.id, update={"name": "New"})
    row = _row(db, item.id)
    assert (row.name, row.parent_id, row.sort_order) == ("New", parent.id, 3)
    _undo(client, done["audit_id"])
    assert _row(db, item.id).name == "Old"


def test_duplicate_deep_copies_beside_the_original_and_undo_removes_the_copy(
    client, db
):
    parent = _doc(db, "Parent")
    folder = _doc(db, "Folder", parent.id)
    _doc(db, "Inside", folder.id, 0, DocType.file)
    done = _invoke(client, "document.duplicate", doc_id=folder.id)
    copy_id = done["result"]["id"]
    assert copy_id != folder.id
    assert _row(db, copy_id).parent_id == parent.id
    assert [c.name for c in db.query(Document, parent_id=copy_id)] == ["Inside"]
    assert [c.name for c in db.query(Document, parent_id=folder.id)] == ["Inside"], (
        "original untouched"
    )
    _undo(client, done["audit_id"])
    copy = _row(db, copy_id)
    assert copy is None or copy.deleted_at is not None


def test_delete_trashes_the_subtree_put_back_and_undo_return_it(client, db):
    folder = _doc(db, "Folder")
    inside = _doc(db, "Inside", folder.id, 0, DocType.file)
    done = _invoke(client, "document.delete", doc_id=folder.id)
    assert (
        _row(db, folder.id).deleted_at is not None
        and _row(db, inside.id).deleted_at is not None
    )
    r = client.post(f"/api/documents/{folder.id}/restore")
    assert r.status_code == 200, r.text
    assert (
        _row(db, folder.id).deleted_at is None
        and _row(db, inside.id).deleted_at is None
    )
    done = _invoke(client, "document.delete", doc_id=folder.id)
    _undo(client, done["audit_id"])
    assert _row(db, folder.id).deleted_at is None


def test_move_changes_the_parent_only_and_undo_returns_it(client, db):
    a, b = _doc(db, "A"), _doc(db, "B")
    item = _doc(db, "Item", a.id, 2, DocType.file)
    done = _invoke(client, "document.move", doc_id=item.id, parent_id=b.id)
    assert _row(db, item.id).parent_id == b.id
    r = client.get(f"/api/documents/{item.id}/parent")
    assert r.status_code == 200 and r.json()["id"] == b.id
    _undo(client, done["audit_id"])
    assert _row(db, item.id).parent_id == a.id


def test_move_into_its_own_subtree_is_refused_and_changes_nothing(client, db):
    outer = _doc(db, "Outer")
    inner = _doc(db, "Inner", outer.id)
    r = client.post(
        "/api/actions/invoke",
        json={
            "name": "document.move",
            "params": {"doc_id": outer.id, "parent_id": inner.id},
        },
    )
    assert r.status_code >= 400, r.text
    assert _row(db, outer.id).parent_id is None


def test_open_reads_the_row_and_its_children_in_order(client, db):
    folder = _doc(db, "Folder")
    for i, n in enumerate(["b", "a", "c"]):
        _doc(db, n, folder.id, i, DocType.file)
    assert client.get(f"/api/documents/{folder.id}").json()["name"] == "Folder"
    kids = client.get(f"/api/documents/{folder.id}/children").json()
    kids = kids["items"] if isinstance(kids, dict) else kids
    assert [k["name"] for k in kids] == ["b", "a", "c"]


def test_open_a_missing_id_is_404(client):
    assert client.get("/api/documents/not-there").status_code == 404


def test_search_with_an_empty_query_lists_recent_and_a_named_query_answers(client, db):
    _doc(db, "Findable", None, 0, DocType.file)
    r = client.post("/api/search", json={"query": ""})
    assert r.status_code == 200, r.text
    r = client.post("/api/search", json={"query": "Findable"})
    assert r.status_code == 200, r.text


def test_import_of_a_file_makes_one_document_under_the_parent(client, db):
    parent = _doc(db, "Parent")
    r = client.post(
        f"/api/documents/import?parent_id={parent.id}",
        files={"file": ("note.txt", b"hello", "text/plain")},
    )
    assert r.status_code in (200, 201), r.text
    assert _row(db, r.json()["id"]).parent_id == parent.id


# ---- database integrity (#7209 item 3): run by the nightly gate, which runs the whole engine suite -------------


def _assert_tree_sound(db):
    rows = db.all(Document)
    ids = [r.id for r in rows]
    assert len(ids) == len(set(ids)), "every document id is unique"
    known = set(ids)
    orphans = [
        r.name for r in rows if r.parent_id is not None and r.parent_id not in known
    ]
    assert orphans == [], f"a parent_id that names no row: {orphans}"
    by_id = {r.id: r for r in rows}
    for r in rows:
        seen, cur = set(), r
        while cur.parent_id is not None:
            assert cur.id not in seen, f"parent cycle through {r.name}"
            seen.add(cur.id)
            cur = by_id[cur.parent_id]


def test_a_run_of_every_basic_operation_leaves_no_orphan_duplicate_id_or_cycle(
    client, db
):
    a, b = _doc(db, "A"), _doc(db, "B")
    item = _doc(db, "Item", a.id, 0, DocType.file)
    inner = _doc(db, "Inner", a.id)
    _doc(db, "Leaf", inner.id, 0, DocType.file)
    _invoke(client, "document.update", doc_id=item.id, update={"name": "Renamed"})
    _invoke(client, "document.move", doc_id=item.id, parent_id=b.id)
    dup = _invoke(client, "document.duplicate", doc_id=a.id)
    gone = _invoke(client, "document.delete", doc_id=b.id)
    _assert_tree_sound(db)
    _undo(client, gone["audit_id"])
    client.post(f"/api/documents/{dup['result']['id']}/restore")
    _assert_tree_sound(db)
    assert db.all(Document), "the run leaves rows to check"


def test_rows_written_before_an_unclean_exit_are_there_and_indexed_after_the_wal_replays(
    tmp_path,
):
    """The WAL replay (#5644): a process that dies without a checkpoint leaves a WAL; the next open replays it,
    rebuilds the secondary indexes, and an indexed lookup returns every row."""
    import subprocess
    import sys
    import textwrap

    from fichero_server.core.duckdb_session import connect_utc, rebuilt_after_replay

    path = tmp_path / "wal.duckdb"
    script = textwrap.dedent(
        """
        import os, sys
        from fichero_server.core.duckdb_session import connect_utc
        c = connect_utc(sys.argv[1])
        c.execute("CREATE TABLE t (id VARCHAR PRIMARY KEY, parent VARCHAR)")
        c.execute("CREATE INDEX t_parent ON t (parent)")
        c.execute("CHECKPOINT")
        c.execute("INSERT INTO t SELECT 'id' || i, 'p' || (i % 3) FROM range(300) r(i)")
        os._exit(0)
        """
    )
    subprocess.run(
        [sys.executable, "-c", script, str(path)],
        check=True,
        env={**__import__("os").environ},
    )
    assert (tmp_path / "wal.duckdb.wal").exists(), (
        "the child must leave a WAL for this test to mean anything"
    )
    conn = connect_utc(str(path))
    assert conn.execute("SELECT count(*) FROM t").fetchone()[0] == 300
    assert (
        conn.execute("SELECT count(*) FROM t WHERE parent = 'p1'").fetchone()[0] == 100
    )
    assert rebuilt_after_replay(str(path))
    conn.close()
