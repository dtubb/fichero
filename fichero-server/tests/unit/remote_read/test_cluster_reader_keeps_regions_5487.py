"""The cluster reader keeps Kraken's regions (`source.model.one-line-pass`, #5487): a model's regions stay the parents of
the lines found in them, read where the job runs as on the Mac (`llm/kraken_runtime.py`, `_raw_regions`)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from fichero_server.models import Document, Segment, SegmentPass
from fichero_server.remote_read import job as read_job
from fichero_server.remote_read import runner
from tests.unit.remote_read import test_read_at_scale_job as at_scale
from tests.unit.remote_read.test_read_at_scale_job import FakeHub, _start, archive, isolated  # noqa: F401 (fixtures)

pytestmark = pytest.mark.usefixtures("project_says_yes")


def _box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def test_kraken_s_segmentation_gives_each_line_the_region_it_sits_in():
    column = SimpleNamespace(id="c1", boundary=[(10, 10), (60, 10), (60, 90), (10, 90)])
    segmentation = SimpleNamespace(
        regions={"text": [column]},
        lines=[SimpleNamespace(baseline=[(12, 30), (58, 30)], boundary=[(12, 20), (58, 20), (58, 32), (12, 32)],
                               regions=["c1"]),
               SimpleNamespace(baseline=[(70, 95), (90, 95)], boundary=[(70, 90), (90, 90), (90, 97), (70, 97)],
                               regions=[])])
    lines = runner._raw_lines(segmentation)
    assert lines[0]["region"] == {"id": "c1", "type": "text", "polygon": [[10.0, 10.0], [60.0, 10.0], [60.0, 90.0],
                                                                         [10.0, 90.0]]}
    assert lines[1]["region"] is None


def test_a_page_read_on_the_far_side_lands_with_its_regions_as_the_parents_of_their_lines(db, archive, monkeypatch):  # noqa: F811
    def reader(image):
        w, h = image.size
        margin = {"id": "m1", "type": "marginalia", "polygon": _box(w * 0.05, h * 0.1, w * 0.3, h * 0.9)}
        line = lambda y, text, region: {"polygon": _box(w * 0.07, h * y, w * 0.28, h * (y + 0.04)),  # noqa: E731
                                        "baseline": [[w * 0.07, h * (y + 0.04)], [w * 0.28, h * (y + 0.04)]],
                                        "text": text, "region": region}
        return [line(0.2, "Al margen", margin), line(0.3, "una nota", margin), line(0.95, "f. 4", None)]

    monkeypatch.setattr(at_scale, "fake_reader", reader)
    _job_id, subject = _start(db, archive)
    read_job.run(db, subject, target=FakeHub(), sleep=lambda s: None)
    page = next(d for d in db.query(Document, parent_id=archive.id) if d.name == "f. 4")
    pass_row = db.query(SegmentPass, document_id=page.id)[0]
    live = {s.id: s for s in db.query(Segment, pass_id=pass_row.id) if s.deleted_at is None}
    lines = {s.id: s for s in live.values() if s.kind == "line"}
    assert len(lines) == 3
    in_margin = [s for s in lines.values() if s.bbox_y < 0.5]
    parents = {s.parent_segment_id for s in in_margin}
    assert len(parents) == 1, "the two lines found in the margin have one parent"
    margin = live[parents.pop()]
    assert margin.kind == "region" and margin.bbox_x == pytest.approx(0.05, abs=0.003), "Kraken's region, not the page"
    assert margin.bbox_w == pytest.approx(0.25, abs=0.003) and margin.bbox_h == pytest.approx(0.8, abs=0.003)
    assert margin.kind_raw == "marginalia", "the region's kind is kept"
    folio = next(s for s in lines.values() if s.bbox_y > 0.9)
    assert folio.parent_segment_id != margin.id, "a line Kraken put in no region is not in the margin"
