"""Enhance runs on this image, the selection or the folder through the one `image.enhance` action (#6436).

`prep.enhance-lives-in-the-edit-pane-and-runs-on-the-selection`, `prep.enhance-default-scope-is-this-image`: the engine needs
no new action. One page is one `image.enhance` invoke; N pages are N invokes taken back whole by `undo_set`; the folder is
`POST /api/images/batch-apply`, previewed first with `?preview=3`, which writes nothing. Fixtures are drawn here; no real page.
"""
from __future__ import annotations

import tempfile

import pytest
from PIL import Image

import fichero_server.api.routes.ingest.image_editing  # noqa: F401  (registers the image.* actions)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.actions.undo import undo_set
from fichero_server.models import ActionAudit, DocType, Document, FileType, ImageEditChain

CTX = ActionContext(actor="ui", library_path="/lib/test.fichero")


@pytest.fixture(autouse=True)
def engine_temp_dir_is_this_tests_own(tmp_path_factory, monkeypatch):
    """The editor writes under `tempfile.gettempdir()/fichero-image-edits`; with TMPDIR unset that is the shared /tmp,
    where another user's copy of the folder makes the write a PermissionError (#7316)."""
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path_factory.mktemp("engine-tmp")))


def _folder(db, pages: int) -> tuple[Document, list[Document]]:
    folder = Document(name="Folder", doc_type=DocType.folder)
    db.save(folder)
    docs = []
    for i in range(pages):
        path = db.path.parent / "files" / f"p{i}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (120 + i, 90), (230, 225, 210)).save(path)
        doc = Document(name=f"p{i}.png", parent_id=folder.id, path=str(path), file_type=FileType.image, metadata={})
        db.save(doc)
        docs.append(doc)
    return folder, docs


def _ops(db, doc: Document) -> list[str]:
    rows = list(db.query(ImageEditChain, document_id=doc.id))
    return [op["op"] for op in rows[0].operations] if rows else []


def _enhance(db, doc: Document):
    return registry.invoke(db, "image.enhance", {"document_id": doc.id, "method": "clahe"}, CTX)


def test_enhance_on_the_page_in_view_enhances_that_page_alone(db):
    _folder_doc, docs = _folder(db, 3)
    result = _enhance(db, docs[1])
    assert [_ops(db, d) for d in docs] == [[], ["enhance"], []]
    audits = [a for a in db.query(ActionAudit) if a.action_name == "image.enhance"]
    assert [a.id for a in audits] == [result.audit_id], "one page is one audited action"


def test_three_selected_pages_are_enhanced_and_taken_back_as_one_set(db):
    _folder_doc, docs = _folder(db, 4)
    selection = docs[:3]
    audit_ids = [_enhance(db, d).audit_id for d in selection]
    assert [_ops(db, d) for d in docs] == [["enhance"], ["enhance"], ["enhance"], []]

    done = undo_set(db, audit_ids, CTX)
    assert len(done.audit_ids) == 3
    assert [_ops(db, d) for d in docs] == [[], [], [], []], "one undo takes back the three"


def test_the_folder_is_previewed_first_and_the_preview_writes_nothing(db, client):
    folder, docs = _folder(db, 5)
    got = client.post("/api/images/batch-apply?preview=3", json={"folder_id": folder.id, "operation": "enhance", "params": {"method": "clahe"}})
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["pages"] == 5 and len(body["previews"]) == 3
    assert all(_ops(db, d) == [] for d in docs), "a preview writes no row"
