"""observable.one-refresh-route (#7232): the engine's `source_setting.changed` event names every page below the node.

A direction stated on a folder reaches the pages under it. The app reads the change stream only, so the event
carries those pages' ids and a window that shows one of them re-reads it.
"""

from __future__ import annotations

import pytest

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import Document, DocType, FileType, Status
import fichero_server.api.routes.document.source_settings  # noqa: F401


def _doc(db, name: str, doc_type=DocType.file, parent_id=None) -> Document:
    doc = Document(
        name=name, doc_type=doc_type, file_type=FileType.image, path=f"/path/{name}",
        status=Status.completed, parent_id=parent_id,
    )
    db.save(doc)
    return doc


@pytest.fixture
def emitted(monkeypatch):
    sent: list[dict] = []
    monkeypatch.setattr(
        "fichero_server.api.change_stream.emit_change", lambda library, **kwargs: sent.append(kwargs)
    )
    return sent


def _ctx(tmp_path) -> ActionContext:
    return ActionContext(actor="historian", is_bootstrap=True, library_path=str(tmp_path))


@pytest.mark.parametrize("name,params", [
    ("source_setting.set", {"value": "rtl"}),
    ("source_setting.clear", {}),
])
def test_a_direction_on_a_folder_names_the_folder_and_every_page_below(db, tmp_path, emitted, name, params):
    folder = _doc(db, "box", DocType.folder)
    sub = _doc(db, "sub", DocType.folder, parent_id=folder.id)
    page = _doc(db, "p1.jpg", parent_id=sub.id)
    other = _doc(db, "elsewhere.jpg")

    registry.invoke(
        db, name, {"level": "node", "key": "direction", "target_id": folder.id, **params}, _ctx(tmp_path)
    )

    (event,) = emitted
    assert event["type"] == "source_setting.changed"
    assert set(event["document_ids"]) == {folder.id, sub.id, page.id}
    assert other.id not in event["document_ids"]
