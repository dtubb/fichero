"""A reading's cache key follows what changed the answer: the page's language, script and direction,
and the person's regions (#8403). Before, the key was the image file alone, so redrawing regions or
setting the script re-ran as a silent cache hit and kept the old reading."""

from __future__ import annotations

import pytest

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.db.manager import db_manager
from fichero_server.models import DocType, Document
from fichero_server.models.anchors import SourceAnchor
from fichero_server.workflows.cache import compute_cache_key, page_settings_fingerprint

PERSON = ActionContext(actor="person", run_id=None, library_path=None, is_bootstrap=True)


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "Settings.fichero"
    path.mkdir()
    db = db_manager.get_database(path)
    try:
        yield db
    finally:
        db_manager.close_database(path)


def _key(image, fp):
    return compute_cache_key(
        workflow_id="wf", node_id="n", tool="transcribe", config={}, provider="p", model="m",
        file_path=str(image), document_id="doc-1", page_fingerprint=fp,
    )


def _page(db, tmp_path):
    image = tmp_path / "page.jpg"
    image.write_bytes(b"jpg")
    db.save(Document(id="doc-1", name="page.jpg", doc_type=DocType.file))
    return image


def _region(db, rect):
    pass_id = registry.invoke(db, "segment.pass_create", {"document_id": "doc-1", "name": "by hand"}, PERSON).result["id"]
    body = {"document_id": "doc-1", "pass_id": pass_id, "kind": "region",
            "anchor": SourceAnchor(document_id="doc-1", rect=rect).model_dump(mode="json")}
    return registry.invoke(db, "segment.create", body, PERSON).result["segment_ids"][0]


def test_same_inputs_same_key(db, tmp_path):
    image = _page(db, tmp_path)
    assert _key(image, page_settings_fingerprint(db, "doc-1")) == _key(image, page_settings_fingerprint(db, "doc-1"))


def test_setting_the_script_misses(db, tmp_path):
    image = _page(db, tmp_path)
    before = _key(image, page_settings_fingerprint(db, "doc-1"))
    doc = db.get(Document, "doc-1")
    doc.script = "Bali"
    db.save(doc)
    assert _key(image, page_settings_fingerprint(db, "doc-1")) != before


def test_setting_the_language_or_direction_misses(db, tmp_path):
    image = _page(db, tmp_path)
    before = _key(image, page_settings_fingerprint(db, "doc-1"))
    doc = db.get(Document, "doc-1")
    doc.language = "kaw"
    db.save(doc)
    after_language = _key(image, page_settings_fingerprint(db, "doc-1"))
    assert after_language != before
    doc.direction = "rtl"
    db.save(doc)
    assert _key(image, page_settings_fingerprint(db, "doc-1")) != after_language


def test_drawing_and_editing_a_region_misses(db, tmp_path):
    image = _page(db, tmp_path)
    before = _key(image, page_settings_fingerprint(db, "doc-1"))
    region = _region(db, [0.1, 0.1, 0.5, 0.3])
    drawn = _key(image, page_settings_fingerprint(db, "doc-1"))
    assert drawn != before
    registry.invoke(db, "segment.update", {"segment_id": region, "expected_version": 1, "anchor": SourceAnchor(
        document_id="doc-1", rect=[0.1, 0.1, 0.6, 0.3]).model_dump(mode="json")}, PERSON)
    assert _key(image, page_settings_fingerprint(db, "doc-1")) != drawn


def test_a_reuse_says_when_the_reading_was_made():
    from datetime import datetime

    from fichero_server.workflows.cache import reuse_note

    assert reuse_note(datetime(2026, 12, 21, 15, 8)) == "reused the reading from 15:08: nothing changed"
