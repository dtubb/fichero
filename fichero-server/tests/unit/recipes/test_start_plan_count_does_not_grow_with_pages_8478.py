"""Planning cost does not grow with pages (#8478, `recipes.start-plan.cost-does-not-grow-with-pages`).

Start planning counts the project's corrected lines for the training offer. It used to export and reparse every
person-made page's PAGE XML to count them (411 s over 21 calls on a real project, and a page whose export fails was
left out, #8471). The count is now read from the stored lines and readings in a fixed number of queries.
"""
from __future__ import annotations

from PIL import Image

from fichero_server.models import ContentRepresentation, DocType, Document, FileType
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import Segment, SegmentPass, bbox_and_tile_from_anchor
from fichero_server.recipes import bakeoff

CORRECTED = ("uno", "dos", "tres")
NOT_COUNTED = ("", "  ", "null")  # a line with no words, and the placeholder: neither teaches


def _pages(db, tmp_path, n: int) -> list[str]:
    photo = tmp_path / "page.jpg"
    Image.new("RGB", (40, 30), (220, 220, 210)).save(photo)
    ids = []
    for _ in range(n):
        doc = Document(name="p.jpg", doc_type=DocType.file, file_type=FileType.image, path=str(photo))
        db.save(doc)
        made = SegmentPass(document_id=doc.id, name="by hand", provenance_kind=ProvenanceKind.human)
        db.save(made)
        texts = CORRECTED + NOT_COUNTED
        for i, text in enumerate(texts):
            anchor = SourceAnchor(document_id=doc.id, rect=[0.1, 0.9 * i / len(texts), 0.6, 0.05])
            x, y, w, h, tile = bbox_and_tile_from_anchor(anchor)
            seg = Segment(document_id=doc.id, pass_id=made.id, kind="line", anchor=anchor, bbox_x=x, bbox_y=y,
                          bbox_w=w, bbox_h=h, tile=tile, doc_kind=f"{doc.id}:line", provenance_kind=ProvenanceKind.human)
            db.save(seg)
            db.save(ContentRepresentation(document_id=doc.id, segment_id=seg.id, kind="transcription", content=text,
                                          source_anchor=anchor, provenance_kind=ProvenanceKind.human))
        ids.append(doc.id)
    return ids


def _no_export(monkeypatch) -> None:
    from fichero_server import page_export

    def refused(*a, **k):
        raise AssertionError("planning exported a page")

    monkeypatch.setattr(page_export, "export_page", refused)


def _count_queries(db, monkeypatch) -> list[str]:
    seen: list[str] = []
    for name in ("_execute", "_fields_fetch"):
        real = getattr(db, name)
        monkeypatch.setattr(db, name, lambda *a, _real=real, _n=name, **k: (seen.append(_n), _real(*a, **k))[1])
    return seen


def test_the_count_equals_the_export_based_one(db, tmp_path):
    from fichero_server.training import evaluation

    ids = _pages(db, tmp_path, 3)
    old = sum(len(evaluation.reference_page(db, pid, None)[0]["lines"]) for pid in ids)
    pages, left_out = bakeoff.ground_truth(db, None)

    assert old == 3 * len(CORRECTED)
    assert (sum(p["lines"] for p in pages), left_out) == (old, [])
    assert {p["document_id"] for p in pages} == set(ids)


def test_planning_exports_nothing_and_a_page_whose_export_fails_is_still_counted(db, tmp_path, monkeypatch):
    ids = _pages(db, tmp_path, 4)
    _no_export(monkeypatch)

    pages, left_out = bakeoff.ground_truth(db, None)

    assert (sum(p["lines"] for p in pages), left_out) == (4 * len(CORRECTED), [])
    assert {p["document_id"] for p in pages} == set(ids)


def test_planning_makes_the_same_number_of_queries_over_10_and_over_1000_pages(db, tmp_path, monkeypatch):
    _no_export(monkeypatch)
    _pages(db, tmp_path, 10)
    seen = _count_queries(db, monkeypatch)
    bakeoff.ground_truth(db, None)
    small = len(seen)

    _pages(db, tmp_path, 990)
    seen.clear()
    pages, _ = bakeoff.ground_truth(db, None)

    assert sum(p["lines"] for p in pages) == 1000 * len(CORRECTED)
    assert len(seen) == small
    assert small <= 8
