"""#6752: a page that comes back near Kraken's ~200-line cap says so (kraken-scripts-eval finding 4). Fakes, no Kraken."""
from __future__ import annotations

from fichero_server.execution import jobs
from fichero_server.llm import kraken_runtime as kr


def test_the_cap_warning_names_the_count_and_the_fix(monkeypatch):
    said: list[str] = []
    monkeypatch.setattr(jobs, "note_call_log", said.append)
    kr._say_line_cap(202)
    assert len(said) == 1 and "202 lines" in said[0] and "200" in said[0] and "regions" in said[0]


def test_the_threshold_sits_under_the_lowest_capped_count_measured():
    assert kr.LINE_CAP_NEAR <= 181


def _segment_page_finding(monkeypatch, tmp_path, count):
    import sys
    from types import SimpleNamespace

    from PIL import Image

    page = tmp_path / "p.png"
    Image.new("RGB", (40, 40), "white").save(page)
    lines = [SimpleNamespace(baseline=[(0, i), (10, i)], boundary=[(0, 0), (10, 0), (10, 5)], regions=[]) for i in range(count)]
    fake = SimpleNamespace(segment=lambda image, model=None, **kw: SimpleNamespace(lines=lines, regions={}))
    import numpy

    segmentation = SimpleNamespace(np=numpy)  # where the op puts its 2-D cross first (#6750)
    monkeypatch.setitem(sys.modules, "kraken", SimpleNamespace(blla=fake, lib=SimpleNamespace(segmentation=segmentation)))
    monkeypatch.setitem(sys.modules, "kraken.blla", fake)
    monkeypatch.setitem(sys.modules, "kraken.lib", sys.modules["kraken"].lib)
    monkeypatch.setitem(sys.modules, "kraken.lib.segmentation", segmentation)
    monkeypatch.setattr(kr, "_segmenter", lambda: object())
    monkeypatch.setattr(kr, "_page_is", lambda path: None)
    said: list[str] = []
    monkeypatch.setattr(jobs, "note_call_log", said.append)
    found = kr._segment_raw(page, None)
    return said, found


def test_a_segmented_page_near_the_cap_writes_the_note_and_keeps_its_lines(monkeypatch, tmp_path):
    said, found = _segment_page_finding(monkeypatch, tmp_path, 190)
    assert len(found["lines"]) == 190 and len(said) == 1 and "190 lines" in said[0]


def test_a_segmented_page_under_the_cap_says_nothing(monkeypatch, tmp_path):
    said, found = _segment_page_finding(monkeypatch, tmp_path, 40)
    assert len(found["lines"]) == 40 and said == []
