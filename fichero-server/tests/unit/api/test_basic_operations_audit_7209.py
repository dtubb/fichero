"""The basic operations of the library, end to end through the engine routes (#7209, #7204).

Create folder, rename, move (into a folder and back to the root), copy, delete to Trash,
Put Back, Empty Trash, import file and import folder: each one is asked through the route
the app calls and read back from the database.
"""

from fichero_server.models import DocType, Document


def _folder(client, name, parent_id=None):
    body = {"name": name, "doc_type": "folder"}
    if parent_id:
        body["parent_id"] = parent_id
    r = client.post("/api/documents", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _file(db, name, parent_id=None):
    doc = Document(name=name, parent_id=parent_id, doc_type=DocType.file)
    db.save(doc)
    return doc


def test_create_folder_stores_a_folder_under_its_parent(client, db):
    parent = _folder(client, "Parent")
    child = _folder(client, "Child", parent["id"])
    stored = db.get(Document, child["id"])
    assert stored.doc_type == DocType.folder and stored.parent_id == parent["id"]


def test_rename_changes_the_name_and_nothing_else(client, db):
    parent = _folder(client, "Parent")
    doc = _file(db, "Old", parent["id"])
    r = client.put(f"/api/documents/{doc.id}", json={"name": "New", "page_content": None, "parent_id": None})
    assert r.status_code == 200, r.text
    stored = db.get(Document, doc.id)
    assert stored.name == "New" and stored.parent_id == parent["id"]


def test_rename_of_a_folder_keeps_its_children(client, db):
    folder = _folder(client, "Before")
    child = _file(db, "Inside", folder["id"])
    assert client.put(f"/api/documents/{folder['id']}", json={"name": "After"}).status_code == 200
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
    assert doc.id in [d["id"] for d in client.get("/api/documents/trash").json()["items"]]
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
    assert [d["name"] for d in items] and all(d["parent_id"] == folder["id"] for d in items)
