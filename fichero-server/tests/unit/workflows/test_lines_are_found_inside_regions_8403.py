"""Find Lines on a page with regions a person drew gives the finder each region's cut picture and never the
page; lines are carried back to the whole picture, name their region, and a region with none is listed (#8403)."""

from __future__ import annotations

import pytest
from PIL import Image

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.db.manager import db_manager
from fichero_server.llm import kraken_runtime, region_lines
from fichero_server.llm.region_lines import person_regions
from fichero_server.models import DocType, Document
from fichero_server.models.anchors import SourceAnchor

PERSON = ActionContext(actor="person", run_id=None, library_path=None, is_bootstrap=True)


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "Lines.fichero"
    path.mkdir()
    db = db_manager.get_database(path)
    try:
        yield db
    finally:
        db_manager.close_database(path)


def _regions(db, rects):
    db.save(Document(id="doc-1", name="page.jpg", doc_type=DocType.file))
    pass_id = registry.invoke(db, "segment.pass_create", {"document_id": "doc-1", "name": "by hand"}, PERSON).result["id"]
    for rect in rects:
        registry.invoke(db, "segment.create", {"document_id": "doc-1", "pass_id": pass_id, "kind": "region",
                        "anchor": SourceAnchor(document_id="doc-1", rect=rect).model_dump(mode="json")}, PERSON)


def test_only_a_persons_regions_are_in_scope(db):
    _regions(db, [[0.0, 0.0, 0.5, 0.5]])
    assert [r["rect"] for r in person_regions(db, "doc-1")] == [[0.0, 0.0, 0.5, 0.5]]
    assert person_regions(db, "nobody") == []


def test_the_finder_is_called_once_per_region_and_lines_lie_inside(db, tmp_path, monkeypatch):
    _regions(db, [[0.0, 0.0, 0.5, 0.5], [0.5, 0.5, 0.5, 0.5], ])
    page = tmp_path / "page.png"
    Image.new("RGB", (200, 100), "white").save(page)
    seen = []

    def finder(cut, **_):
        size = Image.open(cut).size
        seen.append(size)
        line = {"polygon": [[1, 1], [size[0] - 1, 1], [size[0] - 1, 9], [1, 9]], "baseline": [[1, 8], [size[0] - 1, 8]]}
        # the second region (lower right) has no writing
        return {"width": size[0], "height": size[1], "lines": [line] if len(seen) == 1 else [], "regions": []}

    monkeypatch.setattr(kraken_runtime, "segment_lines", finder)
    result = region_lines.segment_to_geometry(page, regions=person_regions(db, "doc-1"))
    assert seen == [(100, 50), (100, 50)]  # each region's cut, never the 200x100 page
    lines = [b for b in result.boxes if b.level.value == "line"]
    assert len(lines) == 1
    x, y, w, h = lines[0].bbox
    assert 0 <= x and x + w <= 0.5 and 0 <= y and y + h <= 0.5  # inside the first region, in whole-page fractions
    assert len(result.metadata["regions_without_lines"]) == 1


def test_a_pdf_page_keeps_its_direction_and_gets_no_regions(db, tmp_path, monkeypatch):
    from fichero_server.db import db_manager as manager
    from fichero_server.workflows.tools import page_source

    _regions(db, [[0.0, 0.0, 0.5, 0.5]])
    monkeypatch.setattr(page_source, "page_direction", lambda library, doc: {"direction": "rtl"})
    monkeypatch.setattr(manager, "get_database", lambda library: db)
    assert page_source.page_finder_kw("lib", "doc-1", with_regions=False) == {"direction": "rtl"}
    onto_page = page_source.page_finder_kw("lib", "doc-1")
    assert onto_page["direction"] == "rtl" and [r["rect"] for r in onto_page["regions"]] == [[0.0, 0.0, 0.5, 0.5]]
