"""A page whose original is missing fails its thumbnail job in words and the job ends (#5818).

WHY: the owner's 'Demo Test Small' left its pages in place; four originals were gone. Their thumbnail jobs ended
'done' with nothing said, so the run behind them never learned a page had failed. The job must fail with the
sentence #5811 gives a try, naming the file.
"""

from __future__ import annotations

import pytest

from fichero_server.importers import derivatives
from fichero_server.models import DocType, Document, FileType


def _gone(db, tmp_path) -> Document:
    path = tmp_path / "away" / "LFH_IMG_001.jpg"
    doc = Document(name=path.name, doc_type=DocType.file, file_type=FileType.image, path=str(path),
                   metadata={"ingest_mode": "link", "source_path": str(path)})
    db.save(doc)
    return doc


def test_a_missing_original_says_where_to_look(db, tmp_path):
    doc = _gone(db, tmp_path)
    said = derivatives._source_error(doc, db, str(db.path.parent))
    assert said == "LFH_IMG_001.jpg isn't where it was imported from: Locate Originals…"


def test_the_thumbnail_job_fails_with_that_sentence(db, tmp_path):
    doc = _gone(db, tmp_path)
    with pytest.raises(derivatives.SourceMissing, match="LFH_IMG_001.jpg isn't where it was imported from"):
        derivatives._thumbnail_job(db, doc.id)
    assert "isn't where" in db.get(Document, doc.id).metadata["derivative_error"]


def test_a_direct_stage_call_still_just_returns_none(db, tmp_path):
    doc = _gone(db, tmp_path)
    assert derivatives._thumbnail_stage(doc.id, str(db.path.parent)) is None


def test_a_copy_intake_whose_copy_fails_records_no_page(db, tmp_path, monkeypatch):
    from fichero_server.importers import ingest

    source = tmp_path / "in" / "LFH_IMG_002.jpg"
    source.parent.mkdir()
    source.write_bytes(b"not really a jpeg")

    def refuse(src, package_path=None):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(ingest, "_copy_to_library", refuse)
    with pytest.raises(OSError):
        ingest.ingest_file(source, mode=ingest.IngestMode.COPY, db=db, package_path=db.path.parent)

    assert db.query(Document) == []


def test_a_leave_in_place_intake_of_a_file_that_is_not_there_records_no_page(db, tmp_path):
    from fichero_server.importers import ingest

    with pytest.raises(Exception):
        ingest.ingest_file(tmp_path / "gone" / "LFH_IMG_003.jpg", mode=ingest.IngestMode.LINK, db=db,
                           package_path=db.path.parent)

    assert db.query(Document) == []


def test_a_copied_page_resumed_after_a_restart_has_its_thumbnail_made_from_the_copy_in_the_project(db, tmp_path):
    from PIL import Image

    package = db.path.parent
    kept = package / "files" / "nc" / "abc_LFH_IMG_004.png"
    kept.parent.mkdir(parents=True)
    Image.new("RGB", (40, 30), "white").save(kept)
    doc = Document(name="LFH_IMG_004.png", doc_type=DocType.file, file_type=FileType.image,
                   path=str(kept.relative_to(package)), metadata={"ingest_mode": "copy"})
    db.save(doc)

    assert derivatives._source_error(doc, db, str(package)) is None
    assert derivatives._thumbnail_stage(doc.id, str(package)) is not None
    kept.unlink()
    assert derivatives._source_error(doc, db, str(package)) == "LFH_IMG_004.png isn't where it was imported from: Locate Originals…"
