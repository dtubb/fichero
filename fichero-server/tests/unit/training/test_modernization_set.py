"""`correct.truth.one-reader-per-step`, `measure.heldout.unit-is-declared` (#8125): the modernization set pairs a
source reading with the checked reading of one target, and leaves out unchecked, stale and wrong-target pairs."""
from __future__ import annotations

import json

import pytest

from fichero_server.models import ContentRepresentation, DocType, Document, FileType, Status
from fichero_server.models.anchors import SourceAnchor
from fichero_server.core.timeutil import utc_now
from fichero_server.training.modernization_set import build_modernization_set, write_modernization_set


def _page(db, name):
    doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, status=Status.completed)
    db.save(doc)
    return doc


def _reading(db, doc, content, *, level="as_written", kind="transcription", language=None, source=None,
             checked=False, retracted=False, corrects=None):
    row = ContentRepresentation(
        document_id=doc.id, kind=kind, content=content, level=level, language=language,
        source_anchor=SourceAnchor(document_id=doc.id), derived_from_representation_id=source,
        corrects_representation_id=corrects,
        ground_truth_at=utc_now() if checked else None, ground_truth_by="historian" if checked else None,
        retracted_at=utc_now() if retracted else None)
    db.save(row)
    return row


def test_only_checked_current_pairs_of_the_target_are_in(db):
    page = _page(db, "p1")
    src = _reading(db, page, "dha cosa")
    good = _reading(db, page, "dicha cosa", level="modernised", source=src.id, checked=True)
    _reading(db, page, "dicha cosa?", level="modernised", source=src.id)  # unchecked
    _reading(db, page, "dicha cosa", level="regularised", source=src.id, checked=True)  # wrong target
    _reading(db, page, "that thing", kind="translation", language="en", source=src.id, checked=True)  # wrong target
    stale_page = _page(db, "p2")
    old = _reading(db, stale_page, "uno")
    _reading(db, stale_page, "1", level="modernised", source=old.id, checked=True)
    _reading(db, stale_page, "uno!", corrects=old.id)  # the source was corrected since
    _reading(db, _page(db, "p3"), "sin fuente", level="modernised", checked=True)  # no source
    _reading(db, page, "withdrawn", level="modernised", source=src.id, checked=True, retracted=True)

    pairs, manifest = build_modernization_set(db, "modernised")

    assert [(p["reading_id"], p["page"], p["target"], p["source"], p["text"]) for p in pairs] == [
        (good.id, page.id, "modernised", "dha cosa", "dicha cosa")]
    assert manifest["left_out"] == {"unchecked": 1, "wrong_target": 2, "no_source": 1, "stale": 1, "retracted": 1}
    assert manifest["pairs"] == 1


def test_a_translation_target_and_a_second_identical_build(db, tmp_path):
    page = _page(db, "p1")
    src = _reading(db, page, "dha cosa")
    _reading(db, page, "that thing", kind="translation", language="EN", source=src.id, checked=True)
    _reading(db, page, "dicha cosa", level="modernised", source=src.id, checked=True)

    first = write_modernization_set(db, "translation:en", tmp_path / "a")
    write_modernization_set(db, "translation:en", tmp_path / "b")

    assert (tmp_path / "a" / "modernization.jsonl").read_bytes() == (tmp_path / "b" / "modernization.jsonl").read_bytes()
    (line,) = (tmp_path / "a" / "modernization.jsonl").read_text().splitlines()
    assert json.loads(line)["text"] == "that thing" and first["pairs"] == 1


def test_the_page_is_the_unit_and_as_written_is_no_target(db, monkeypatch):
    page = _page(db, "p1")
    src = _reading(db, page, "a")
    _reading(db, page, "b", level="modernised", source=src.id, checked=True)
    monkeypatch.setattr("fichero_server.training.held_out.is_held_out", lambda _db, pid: pid == page.id)

    (pair,), _m = build_modernization_set(db, "modernised")

    assert pair["split"] == "held_out"
    with pytest.raises(ValueError):
        build_modernization_set(db, "as_written")
