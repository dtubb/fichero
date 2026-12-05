"""An edited page keeps one cached picture, made off the request and bounded (#6834).

Spec: docs/contributor_manual/specs/importer/importer.md -- `importer.scale.edited-image-cache-is-bounded`.
"""

from __future__ import annotations

import os
from datetime import timedelta

from PIL import Image

from fichero_server.api.routes.document.documents import delete_document_impl, purge_document_impl
from fichero_server.db import storage
from fichero_server.db.storage import ensure_thumbnail, resolve_edited_source
from fichero_server.execution import jobs
from fichero_server.importers import derivatives
from fichero_server.models import Document, FileType, ImageEditChain


def _crop(width: int) -> list[dict]:
    return [{"op": "crop", "page": 1, "params": {"left": 0, "top": 0, "width": width, "height": 10}}]


def _page(db, mode: str = "RGB") -> Document:
    source = db.path.parent / "files" / "source.png"
    source.parent.mkdir(exist_ok=True)
    Image.new(mode, (20, 10), "red").save(source)
    doc = Document(name="source.png", path=str(source), file_type=FileType.image)
    db.save(doc)
    return doc


def _edit(db, doc: Document, width: int) -> None:
    rows = list(db.query(ImageEditChain, document_id=doc.id))
    if rows:
        rows[0].operations = _crop(width)
        rows[0].updated_at = rows[0].updated_at + timedelta(seconds=width)
        db.save(rows[0])
    else:
        db.save(ImageEditChain(document_id=doc.id, operations=_crop(width)))


def _cached(db, doc: Document) -> list:
    return sorted((db.path.parent / "storage" / "edited" / doc.id[:2]).glob(f"{doc.id}__*"))


def test_three_edits_leave_one_cached_file(db):
    doc = _page(db)
    for width in (8, 6, 4):
        _edit(db, doc, width)
        made = resolve_edited_source(doc, db)
        assert Image.open(made).size == (width, 10)
    assert _cached(db, doc) == [made]


def test_the_picture_is_a_full_size_jpeg_at_quality_90(db, monkeypatch):
    doc = _page(db, "RGBA")
    saved = []
    real = storage.save_image_atomically
    monkeypatch.setattr(storage, "save_image_atomically", lambda image, dest, fmt, **kw: (saved.append((fmt, kw)), real(image, dest, fmt, **kw)))
    _edit(db, doc, 8)
    made = resolve_edited_source(doc, db)
    assert made.suffix == ".jpg"
    assert Image.open(made).format == "JPEG" and Image.open(made).size == (8, 10)
    assert saved == [("JPEG", {"quality": 90})]


def test_saving_an_edit_removes_the_earlier_picture_at_once(db):
    doc = _page(db)
    _edit(db, doc, 8)
    assert len(_cached(db, doc)) == 0
    first = resolve_edited_source(doc, db)
    assert _cached(db, doc) == [first]
    _edit(db, doc, 6)
    assert _cached(db, doc) == []


def test_clearing_the_edits_removes_the_picture(db):
    doc = _page(db)
    _edit(db, doc, 8)
    resolve_edited_source(doc, db)
    db.delete(list(db.query(ImageEditChain, document_id=doc.id))[0])
    assert _cached(db, doc) == []


def test_a_thumbnail_request_serves_the_original_and_queues_the_picture_then_the_job_makes_it(db):
    doc = _page(db)
    _edit(db, doc, 8)
    queued = db.execute_fetchall("SELECT subject FROM jobs WHERE kind = ?", [derivatives.EDITED_KIND])
    assert queued == [(doc.id,)]

    assert Image.open(ensure_thumbnail(doc, package_path=db.path.parent, db=db)).size == (20, 10)
    assert _cached(db, doc) == []  # the request made no edited picture

    derivatives._edited_picture_job(db, doc.id)
    assert len(_cached(db, doc)) == 1
    assert Image.open(ensure_thumbnail(doc, package_path=db.path.parent, db=db)).size == (8, 10)


def test_the_job_kind_is_registered_and_runs_the_job(db):
    derivatives.register_job_kinds()
    assert jobs.KINDS[derivatives.EDITED_KIND].run is derivatives._edited_picture_job


def test_deleting_a_page_removes_its_picture(db):
    doc = _page(db)
    _edit(db, doc, 8)
    resolve_edited_source(doc, db)
    delete_document_impl(db, doc.id, actor="test")
    assert _cached(db, doc) == []


def test_purging_a_page_removes_its_picture(db):
    doc = _page(db)
    _edit(db, doc, 8)
    resolve_edited_source(doc, db)
    purge_document_impl(db, doc.id)
    assert _cached(db, doc) == []


def test_past_the_cap_the_least_recently_used_picture_goes_first(db, monkeypatch):
    pages = [_page(db) for _ in range(3)]
    for doc in pages:
        _edit(db, doc, 8)
    first, second, third = pages
    one = resolve_edited_source(first, db)
    two = resolve_edited_source(second, db)
    os.utime(one, (1, 1))
    os.utime(two, (2, 2))
    monkeypatch.setattr(storage, "EDITED_CACHE_CAP_BYTES", one.stat().st_size + two.stat().st_size + 1)
    resolve_edited_source(third, db)
    assert not one.exists() and two.exists()
    assert len(_cached(db, third)) == 1


def test_reading_a_picture_marks_it_used(db, monkeypatch):
    first, second, third = (_page(db) for _ in range(3))
    for doc in (first, second, third):
        _edit(db, doc, 8)
    one = resolve_edited_source(first, db)
    two = resolve_edited_source(second, db)
    os.utime(one, (1, 1))
    os.utime(two, (2, 2))
    resolve_edited_source(first, db)  # used again: now newer than the second
    monkeypatch.setattr(storage, "EDITED_CACHE_CAP_BYTES", one.stat().st_size + two.stat().st_size + 1)
    resolve_edited_source(third, db)
    assert one.exists() and not two.exists()
