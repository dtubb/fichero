"""Batch application of the reversible image-node operations (#3557)."""

from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path

import pytest
from PIL import Image

from fichero_server.api.routes.workflow import batch as batch_routes
from fichero_server.models import DocType, Document, FileType
from fichero_server.execution.batch import BatchManager


@pytest.fixture(autouse=True)
def engine_temp_dir_is_this_tests_own(tmp_path_factory, monkeypatch):
    """The editor writes under `tempfile.gettempdir()/fichero-image-edits`; with TMPDIR unset that is the shared /tmp,
    where another user's copy of the folder makes the write a PermissionError (#7316)."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path_factory.mktemp("engine-tmp")))


def _image(db, folder: Document, name: str) -> Document:
    path = db.path.parent / "files" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (100, 80), "white").save(path, format="PNG")
    document = Document(
        name=name, parent_id=folder.id, path=str(path), file_type=FileType.image
    )
    db.save(document)
    return document


def _hash(document: Document) -> str:
    return hashlib.sha256(Path(document.path).read_bytes()).hexdigest()


@pytest.fixture
def batch_manager(tmp_path, monkeypatch, db):
    """Installed as the library's batch manager (`get_batch_manager(db)`, one per library, #5374)."""
    manager = BatchManager(str(tmp_path / "batch-apply.duckdb"))
    monkeypatch.setitem(batch_routes._batch_managers, str(db.path), manager)
    return manager


def test_batch_crop_creates_one_child_per_image_and_undo_restores_all(
    client, db, batch_manager
):
    folder = Document(name="Images", doc_type=DocType.folder)
    db.save(folder)
    sources = [_image(db, folder, "one.png"), _image(db, folder, "two.png")]
    source_rows = [db.get(Document, source.id).model_dump(mode="json") for source in sources]
    source_hashes = [_hash(source) for source in sources]

    applied = client.post(
        "/api/images/batch-apply",
        json={
            "folder_id": folder.id,
            "operation": "crop",
            "bbox": [10, 10, 50, 40],
        },
    )
    assert applied.status_code == 200
    payload = applied.json()
    assert payload["status"] == "completed"
    assert [item["status"] for item in payload["items"]] == ["completed", "completed"]
    child_ids = [item["inputs"]["child_ids"][0] for item in payload["items"]]
    assert {db.get(Document, child_id).derived_from for child_id in child_ids} == {
        source.id for source in sources
    }
    # ONE geometry since 2026-08-21: normalized fractions of the parent's
    # frame, not pixel ints. Source is 100x80, so (10,10,50,40) px is:
    assert all(
        db.get(Document, child_id).region_in_parent.rect == [0.1, 0.125, 0.5, 0.5]
        for child_id in child_ids
    )
    assert [db.get(Document, source.id).model_dump(mode="json") for source in sources] == source_rows
    assert [_hash(source) for source in sources] == source_hashes

    # The batch is taken back by the one undo, over the rows its own answer names; its old route is gone.
    assert client.post(f"/api/images/batch-apply/{payload['batch_id']}/undo").status_code in (404, 405)
    undone = client.post("/api/actions/audit/undo", json={"audit_ids": applied.headers["X-Fichero-Audit-Ids"].split(",")})
    assert undone.status_code == 200, undone.text
    assert all(db.get(Document, child_id).deleted_at is not None for child_id in child_ids)


def test_batch_split_dispatches_existing_split_primitive(client, db, batch_manager):
    folder = Document(name="Images", doc_type=DocType.folder)
    db.save(folder)
    source = _image(db, folder, "spread.png")

    applied = client.post(
        "/api/images/batch-apply",
        json={
            "folder_id": folder.id,
            "operation": "split",
            "bboxes": [[0, 0, 100, 80]],
        },
    )
    assert applied.status_code == 200
    child_id = applied.json()["items"][0]["inputs"]["child_ids"][0]
    assert db.get(Document, child_id).derived_from == source.id
    # Whole 100x80 source -> the child fills its parent's frame.
    assert db.get(Document, child_id).region_in_parent.rect == [0.0, 0.0, 1.0, 1.0]


def test_batch_item_failure_isolated_to_bad_image(client, db, batch_manager):
    folder = Document(name="Images", doc_type=DocType.folder)
    db.save(folder)
    good = _image(db, folder, "good.png")
    bad = Document(
        name="missing.png",
        parent_id=folder.id,
        path=str(db.path.parent / "files" / "missing.png"),
        file_type=FileType.image,
    )
    db.save(bad)

    applied = client.post(
        "/api/images/batch-apply",
        json={
            "folder_id": folder.id,
            "operation": "crop",
            "bbox": [10, 10, 50, 40],
        },
    )
    assert applied.status_code == 200
    items = applied.json()["items"]
    assert applied.json()["status"] == "partial_failure"
    completed = next(item for item in items if item["status"] == "completed")
    failed = next(item for item in items if item["status"] == "failed")
    assert failed["error"]
    assert db.get(Document, completed["inputs"]["child_ids"][0]).derived_from == good.id
