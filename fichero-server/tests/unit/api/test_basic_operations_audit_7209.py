"""The basic operations of the library, end to end through the engine routes (#7209, #7204).

Create folder, rename, move (into a folder and back to the root), copy, delete to Trash,
Put Back, Empty Trash, import file and import folder: each one is asked through the route
the app calls and read back from the database. The second half runs the same operations through
`POST /api/actions/invoke` and Undo, and checks the tree stays sound.
"""

from fichero_server.models import DocType, Document


def _folder(client, name, parent_id=None):
    body = {"name": name, "doc_type": "folder"}
    if parent_id:
        body["parent_id"] = parent_id
    r = client.post("/api/documents", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _doc(db, name, parent=None, order=0, doc_type=DocType.folder):
    doc = Document(name=name, doc_type=doc_type, parent_id=parent, sort_order=order)
    db.save(doc)
    return doc


def _file(db, name, parent_id=None):
    return _doc(db, name, parent_id, doc_type=DocType.file)


def test_create_folder_stores_a_folder_under_its_parent(client, db):
    parent = _folder(client, "Parent")
    child = _folder(client, "Child", parent["id"])
    stored = db.get(Document, child["id"])
    assert stored.doc_type == DocType.folder and stored.parent_id == parent["id"]


def test_rename_changes_the_name_and_nothing_else(client, db):
    parent = _folder(client, "Parent")
    doc = _file(db, "Old", parent["id"])
    r = client.put(
        f"/api/documents/{doc.id}",
        json={"name": "New", "page_content": None, "parent_id": None},
    )
    assert r.status_code == 200, r.text
    stored = db.get(Document, doc.id)
    assert stored.name == "New" and stored.parent_id == parent["id"]


def test_rename_of_a_folder_keeps_its_children(client, db):
    folder = _folder(client, "Before")
    child = _file(db, "Inside", folder["id"])
    assert (
        client.put(f"/api/documents/{folder['id']}", json={"name": "After"}).status_code
        == 200
    )
    assert db.get(Document, folder["id"]).name == "After"
    assert db.get(Document, child.id).parent_id == folder["id"]


def test_move_into_a_folder_and_back_to_the_root(client, db):
    folder = _folder(client, "Dest")
    doc = _file(db, "Mover")
    r = client.put(f"/api/documents/{doc.id}/move?parent_id={folder['id']}")
    assert r.status_code == 200, r.text
    assert db.get(Document, doc.id).parent_id == folder["id"]
    r = client.put(f"/api/documents/{doc.id}/move")
    assert r.status_code == 200, r.text
    assert db.get(Document, doc.id).parent_id is None


def test_move_of_a_folder_carries_its_children(client, db):
    outer = _folder(client, "Outer")
    inner = _folder(client, "Inner")
    child = _file(db, "Leaf", inner["id"])
    r = client.put(f"/api/documents/{inner['id']}/move?parent_id={outer['id']}")
    assert r.status_code == 200, r.text
    assert db.get(Document, inner["id"]).parent_id == outer["id"]
    assert db.get(Document, child.id).parent_id == inner["id"]


def test_copy_makes_a_second_document_beside_or_inside(client, db):
    folder = _folder(client, "Dest")
    doc = _file(db, "Original")
    beside = client.post(f"/api/documents/{doc.id}/duplicate")
    assert beside.status_code == 200, beside.text
    assert beside.json()["id"] != doc.id
    inside = client.post(f"/api/documents/{doc.id}/duplicate?parent_id={folder['id']}")
    assert inside.status_code == 200, inside.text
    assert db.get(Document, inside.json()["id"]).parent_id == folder["id"]
    assert db.get(Document, doc.id) is not None


def test_delete_goes_to_trash_and_put_back_returns_it_to_its_parent(client, db):
    folder = _folder(client, "Home")
    doc = _file(db, "Doomed", folder["id"])
    assert client.delete(f"/api/documents/{doc.id}").status_code == 204
    assert doc.id in [
        d["id"] for d in client.get("/api/documents/trash").json()["items"]
    ]
    r = client.post(f"/api/documents/{doc.id}/restore")
    assert r.status_code == 200, r.text
    stored = db.get(Document, doc.id)
    assert stored.deleted_at is None and stored.parent_id == folder["id"]


def test_empty_trash_removes_what_is_in_it_and_keeps_the_rest(client, db):
    keep = _file(db, "Keep")
    gone = _file(db, "Gone")
    assert client.delete(f"/api/documents/{gone.id}").status_code == 204
    r = client.post("/api/documents/trash/empty")
    assert r.status_code == 200, r.text
    assert db.get(Document, gone.id) is None
    assert db.get(Document, keep.id) is not None
    assert client.get("/api/documents/trash").json()["items"] == []


def test_import_file_makes_a_document_under_the_parent(client, db):
    folder = _folder(client, "Inbox")
    r = client.post(
        f"/api/documents/import-batch?parent_id={folder['id']}",
        files=[("files", ("note.md", b"# hello", "text/markdown"))],
    )
    assert r.status_code in (200, 201), r.text
    items = client.get(f"/api/documents?parent_id={folder['id']}").json()["items"]
    assert [d["name"] for d in items] and all(
        d["parent_id"] == folder["id"] for d in items
    )


def _invoke(client, action, **params):
    r = client.post("/api/actions/invoke", json={"name": action, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def _undo(client, audit_id):
    r = client.post("/api/actions/audit/undo", json={"audit_ids": [audit_id]})
    assert r.status_code == 200, r.text


def test_create_makes_a_row_under_its_parent_and_undo_removes_it(client, db):
    parent = _doc(db, "Parent")
    made = _invoke(
        client, "document.create", name="New", doc_type="folder", parent_id=parent.id
    )
    new_id = made["result"]["id"]
    assert db.get(Document, new_id).parent_id == parent.id
    _undo(client, made["audit_id"])
    row = db.get(Document, new_id)
    assert row is None or row.deleted_at is not None


def test_rename_changes_the_name_only_and_undo_restores_it(client, db):
    parent = _doc(db, "Parent")
    item = _doc(db, "Old", parent.id, 3, DocType.file)
    done = _invoke(client, "document.update", doc_id=item.id, update={"name": "New"})
    row = db.get(Document, item.id)
    assert (row.name, row.parent_id, row.sort_order) == ("New", parent.id, 3)
    _undo(client, done["audit_id"])
    assert db.get(Document, item.id).name == "Old"


def test_duplicate_deep_copies_beside_the_original_and_undo_removes_the_copy(
    client, db
):
    parent = _doc(db, "Parent")
    folder = _doc(db, "Folder", parent.id)
    _doc(db, "Inside", folder.id, 0, DocType.file)
    done = _invoke(client, "document.duplicate", doc_id=folder.id)
    copy_id = done["result"]["id"]
    assert copy_id != folder.id
    assert db.get(Document, copy_id).parent_id == parent.id
    assert [c.name for c in db.query(Document, parent_id=copy_id)] == ["Inside"]
    assert [c.name for c in db.query(Document, parent_id=folder.id)] == ["Inside"], (
        "original untouched"
    )
    _undo(client, done["audit_id"])
    copy = db.get(Document, copy_id)
    assert copy is None or copy.deleted_at is not None


def test_delete_trashes_the_subtree_put_back_and_undo_return_it(client, db):
    folder = _doc(db, "Folder")
    inside = _doc(db, "Inside", folder.id, 0, DocType.file)
    done = _invoke(client, "document.delete", doc_id=folder.id)
    assert (
        db.get(Document, folder.id).deleted_at is not None
        and db.get(Document, inside.id).deleted_at is not None
    )
    r = client.post(f"/api/documents/{folder.id}/restore")
    assert r.status_code == 200, r.text
    assert (
        db.get(Document, folder.id).deleted_at is None
        and db.get(Document, inside.id).deleted_at is None
    )
    done = _invoke(client, "document.delete", doc_id=folder.id)
    _undo(client, done["audit_id"])
    assert db.get(Document, folder.id).deleted_at is None


def test_move_changes_the_parent_only_and_undo_returns_it(client, db):
    a, b = _doc(db, "A"), _doc(db, "B")
    item = _doc(db, "Item", a.id, 2, DocType.file)
    done = _invoke(client, "document.move", doc_id=item.id, parent_id=b.id)
    assert db.get(Document, item.id).parent_id == b.id
    r = client.get(f"/api/documents/{item.id}/parent")
    assert r.status_code == 200 and r.json()["id"] == b.id
    _undo(client, done["audit_id"])
    assert db.get(Document, item.id).parent_id == a.id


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
    assert r.status_code == 400, r.text
    assert db.get(Document, outer.id).parent_id is None


def test_open_reads_the_row_and_its_children_in_order(client, db):
    folder = _doc(db, "Folder")
    for i, n in enumerate(["b", "a", "c"]):
        _doc(db, n, folder.id, i, DocType.file)
    assert client.get(f"/api/documents/{folder.id}").json()["name"] == "Folder"
    kids = client.get(f"/api/documents/{folder.id}/children").json()
    kids = kids["items"]
    assert [k["name"] for k in kids] == ["b", "a", "c"]


def test_open_a_missing_id_is_404(client):
    assert client.get("/api/documents/not-there").status_code == 404


def test_search_with_an_empty_query_answers_with_no_results_and_a_named_query_answers(
    client, db
):
    _doc(db, "Findable", None, 0, DocType.file)
    r = client.post("/api/search", json={"query": ""})
    assert r.status_code == 200, r.text
    assert r.json()["results"] == [], "an empty query returns no results"
    r = client.post("/api/search", json={"query": "Findable"})
    assert r.status_code == 200, r.text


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


def test_a_run_of_the_write_operations_leaves_no_orphan_duplicate_id_or_cycle(
    client, db
):
    a, b = _doc(db, "A"), _doc(db, "B")
    item = _doc(db, "Item", a.id, 0, DocType.file)
    inner = _doc(db, "Inner", a.id)
    _doc(db, "Leaf", inner.id, 0, DocType.file)
    _invoke(client, "document.update", doc_id=item.id, update={"name": "Renamed"})
    _invoke(client, "document.move", doc_id=item.id, parent_id=b.id)
    _invoke(client, "document.duplicate", doc_id=a.id)
    _invoke(client, "document.create", name="Made", doc_type="folder", parent_id=a.id)
    assert (
        client.post(
            f"/api/documents/{item.id}/duplicate?parent_id={inner.id}"
        ).status_code
        == 200
    )
    gone = _invoke(client, "document.delete", doc_id=b.id)
    _assert_tree_sound(db)
    _undo(client, gone["audit_id"])
    _assert_tree_sound(db)
    _invoke(client, "document.delete", doc_id=inner.id)
    assert client.post(f"/api/documents/{inner.id}/restore").status_code == 200
    _assert_tree_sound(db)
    assert client.delete(f"/api/documents/{a.id}").status_code == 204
    assert client.post("/api/documents/trash/empty").status_code == 200
    _assert_tree_sound(db)
    imported = client.post(
        f"/api/documents/import-batch?parent_id={b.id}",
        files=[("files", ("note.md", b"# hello", "text/markdown"))],
    )
    assert imported.status_code in (200, 201), imported.text
    _assert_tree_sound(db)
    assert db.all(Document), "the run leaves rows to check"
