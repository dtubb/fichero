"""Unit tests for PDF batch-render optimisation. (#2247)

Before the fix, _apple_ocr_pdf_pages called _render_pdf_page_to_cgimage once
per page — O(N) CGPDFDocumentCreateWithURL opens for an N-page PDF.

After the fix, a new _batch_render_pdf_pages_to_cgimages helper opens the
document exactly once and yields all CGImages in one pass. This test verifies
the 1-open invariant at the _apple_ocr_pdf_pages call boundary by patching
_batch_render_pdf_pages_to_cgimages directly.
"""
from __future__ import annotations

from types import ModuleType, SimpleNamespace

import pytest
from unittest.mock import MagicMock, patch


@pytest.mark.parametrize("num_pages", [1, 3, 10])
def test_apple_ocr_opens_pdf_exactly_once(num_pages: int):
    """#2247: _apple_ocr_pdf_pages must call _batch_render_pdf_pages_to_cgimages exactly once.

    Previously _render_pdf_page_to_cgimage was called num_pages times (one full
    CGPDFDocumentCreateWithURL parse per page). After the fix the batch helper
    is called once; its output is iterated in-process without re-opening the doc.
    """
    from fichero_server.workflows.tools.vision_base import VisionOCRResult

    fake_images = [MagicMock(name=f"cg_image_{i}") for i in range(num_pages)]

    # #4309: the per-page OCR core is the geometry-preserving call.
    def fake_ocr(cg_image, language, *, page_index=None):
        idx = fake_images.index(cg_image)
        return VisionOCRResult(text=f"page {idx} text", line_boxes=[], word_boxes=[])

    with (
        patch(
            "fichero_server.workflows.tools.vision_base._batch_render_pdf_pages_to_cgimages",
            return_value=(fake_images, num_pages),
        ) as mock_batch,
        patch(
            "fichero_server.workflows.tools.vision_base._vision_ocr_cgimage_with_geometry",
            side_effect=fake_ocr,
        ),
    ):
        from fichero_server.workflows.tools.vision_base import _apple_ocr_pdf_pages

        result = _apple_ocr_pdf_pages("/fake/path/doc.pdf", language="en")

    # The document must be opened exactly once, regardless of page count.
    assert mock_batch.call_count == 1, (
        f"#2247: _batch_render_pdf_pages_to_cgimages must be called exactly "
        f"once for a {num_pages}-page PDF, got {mock_batch.call_count}"
    )
    assert len(result) == num_pages, (
        f"Expected {num_pages} page results, got {len(result)}"
    )
    assert result == [f"page {i} text" for i in range(num_pages)], (
        "OCR text must match per-page fake_ocr output in order"
    )


def test_apple_ocr_none_image_returns_empty_string():
    """#2247: a None CGImage (failed render for one page) must yield '' not crash."""
    from fichero_server.workflows.tools.vision_base import VisionOCRResult

    images = [MagicMock(name="good"), None, MagicMock(name="good2")]

    call_log: list[str] = []

    def fake_ocr(cg_image, language, *, page_index=None):
        call_log.append("called")
        return VisionOCRResult(text="text", line_boxes=[], word_boxes=[])

    with (
        patch(
            "fichero_server.workflows.tools.vision_base._batch_render_pdf_pages_to_cgimages",
            return_value=(images, 3),
        ),
        patch(
            "fichero_server.workflows.tools.vision_base._vision_ocr_cgimage_with_geometry",
            side_effect=fake_ocr,
        ),
    ):
        from fichero_server.workflows.tools.vision_base import _apple_ocr_pdf_pages

        result = _apple_ocr_pdf_pages("/fake/path/doc.pdf")

    assert result[1] == "", "None CGImage must produce an empty page string"
    assert result[0] == "text"
    assert result[2] == "text"
    # OCR must not be called for the None page
    assert len(call_log) == 2, "OCR must be skipped for the None-image page"


def test_apple_ocr_batch_render_error_returns_empty_list():
    """#2247: if _batch_render_pdf_pages_to_cgimages raises, return []."""
    with patch(
        "fichero_server.workflows.tools.vision_base._batch_render_pdf_pages_to_cgimages",
        side_effect=ValueError("Cannot open PDF"),
    ):
        from fichero_server.workflows.tools.vision_base import _apple_ocr_pdf_pages

        result = _apple_ocr_pdf_pages("/bad/path.pdf")

    assert result == [], "A failed batch render must return an empty list, not raise"


def test_pdf_page_to_data_uri_reuses_one_batch_render_for_multiple_pages(tmp_path):
    """#2622: two per-page PDF renders must reuse the same batch open.

    The page fan-out path calls _pdf_page_to_data_uri once per page task. After
    the cache fix, those calls should reuse the same opened PDF instead of
    reopening it for every page.
    """
    import pathlib
    import sys

    from fichero_server.workflows.tools.vision_base import (
        _batch_render_pdf_pages_to_cgimages,
        _pdf_page_to_data_uri,
    )

    _batch_render_pdf_pages_to_cgimages.cache_clear()

    open_calls: list[str] = []
    page_sequence = iter(
        [SimpleNamespace(name="cg0"), SimpleNamespace(name="cg1")]
    )

    quartz = ModuleType("Quartz")
    quartz.CGPDFDocumentCreateWithURL = lambda url: open_calls.append(url) or object()
    quartz.CGPDFDocumentGetNumberOfPages = lambda _doc: 2
    quartz.CGPDFDocumentGetPage = lambda _doc, page_number: SimpleNamespace(
        page_number=page_number
    )
    quartz.CGPDFPageGetBoxRect = lambda _page, _box: SimpleNamespace(
        size=SimpleNamespace(width=1, height=1)
    )
    quartz.CGColorSpaceCreateWithName = lambda _name: object()
    # A real file on disk: _pdf_page_to_data_uri now refuses a source it
    # cannot read before it renders anything, so a path that never existed no
    # longer reaches the renderer this test is about.
    pdf_path = str(tmp_path / "doc.pdf")
    pathlib.Path(pdf_path).write_bytes(b"%PDF-1.4 stub")

    quartz.CGBitmapContextCreate = lambda *args, **kwargs: object()
    quartz.CGContextSetRGBFillColor = lambda *args, **kwargs: None
    quartz.CGContextFillRect = lambda *args, **kwargs: None
    quartz.CGContextScaleCTM = lambda *args, **kwargs: None
    quartz.CGContextDrawPDFPage = lambda *args, **kwargs: None
    quartz.CGBitmapContextCreateImage = lambda _ctx: next(page_sequence)
    quartz.kCGColorSpaceGenericRGB = object()
    quartz.kCGImageAlphaPremultipliedLast = object()
    quartz.kCGPDFMediaBox = object()
    quartz.CGRectMake = lambda *args: args

    foundation = ModuleType("Foundation")
    foundation.NSURL = SimpleNamespace(fileURLWithPath_=lambda path: path)

    try:
        with (
            patch.dict(sys.modules, {"Quartz": quartz, "Foundation": foundation}),
            patch(
                "fichero_server.workflows.tools.vision_base._cgimage_to_data_uri",
                side_effect=lambda cg_image, max_dimension=2048: f"data:{cg_image.name}",
            ),
        ):
            first = _pdf_page_to_data_uri(pdf_path, page_index=0)
            second = _pdf_page_to_data_uri(pdf_path, page_index=1)

        assert open_calls == [pdf_path], (
            "#2622: the source PDF should be opened once and reused for each page task"
        )
        assert first == "data:cg0"
        assert second == "data:cg1"
    finally:
        _batch_render_pdf_pages_to_cgimages.cache_clear()


# ---- #7243: a PDF page becomes a picture through pypdfium2, never PyMuPDF ---------------------------------------


def _write_pdf(path, *, rotation=0, encrypted=False, pages=2):
    """A test PDF: page 1 is 200x100 pt (landscape) with a filled box, later pages are 100x200 pt."""
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, NumberObject, StreamObject

    writer = PdfWriter()
    for index in range(pages):
        page = writer.add_blank_page(200 if index == 0 else 100, 100 if index == 0 else 200)
        stream = StreamObject()
        # a red box 50x30 at the top-left (PDF y runs up from the bottom)
        stream.set_data(b"1 0 0 rg 10 %d 50 30 re f" % ((100 if index == 0 else 200) - 40))
        page[NameObject("/Contents")] = writer._add_object(stream)
        page[NameObject("/Resources")] = DictionaryObject()
        if rotation and index == 0:
            page[NameObject("/Rotate")] = NumberObject(rotation)
    if encrypted:
        writer.encrypt("", "owner", algorithm="AES-256")
    with open(path, "wb") as handle:
        writer.write(handle)
    return path


def _fitz_size(path, index, scale):
    """The page's size in pixels at `scale`: its /Rotate-d size in points times the scale, rounded as a renderer does."""
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if reader.is_encrypted:
        reader.decrypt("")
    page = reader.pages[index]
    width, height = float(page.mediabox.width), float(page.mediabox.height)
    if int(page.get("/Rotate", 0) or 0) % 180:
        width, height = height, width
    return round(width * scale), round(height * scale)


@pytest.mark.parametrize("rotation,encrypted", [(0, False), (90, False), (270, False), (0, True)])
def test_a_page_renders_through_pdfium_at_the_size_and_orientation_pymupdf_gave(tmp_path, rotation, encrypted):
    from fichero_server.media.pdf_render import PdfPages

    pdf = _write_pdf(tmp_path / "doc.pdf", rotation=rotation, encrypted=encrypted)
    with PdfPages(pdf) as pages:
        assert pages.count == 2
        for index in range(2):
            image = pages.render(index, 2.0)
            want = _fitz_size(pdf, index, 2.0)
            assert image.mode == "RGB"
            assert abs(image.width - want[0]) <= 1 and abs(image.height - want[1]) <= 1
            assert (image.width > image.height) == (want[0] > want[1])
    # the red box is drawn: the page is not blank
    assert min(image.getdata())[1:] != (255, 255)


def test_a_rotated_page_reports_its_rotated_size(tmp_path):
    from fichero_server.media.pdf_render import PdfPages

    pdf = _write_pdf(tmp_path / "doc.pdf", rotation=90)
    with PdfPages(pdf) as pages:
        assert pages.size(0) == (100.0, 200.0)


def test_a_pdf_that_needs_a_password_fails_loudly(tmp_path):
    from fichero_server.media.pdf_render import PdfPages, PdfRenderError
    from tests.pdf_builder import make_pdf

    path = make_pdf(tmp_path / "locked.pdf", 1, user_password="user")
    with pytest.raises(PdfRenderError):
        PdfPages(path)


def _block_pymupdf(monkeypatch):
    """Make `import fitz` / `import pymupdf` raise ImportError for the rest of the test."""
    import sys

    monkeypatch.setitem(sys.modules, "fitz", None)
    monkeypatch.setitem(sys.modules, "pymupdf", None)


def test_the_render_sites_work_with_pymupdf_unimportable(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from fichero_server.api.routes.ingest.image_editing import _load_source_image
    from fichero_server.db.storage import _generate_pdf_image
    from fichero_server.workflows.tools._annotation_input import crop_pdf_page
    from fichero_server.workflows.tools.prepare_images import _load_pages
    from fichero_server.workflows.tools.split_images import _split_pdf_pages

    pdf = _write_pdf(tmp_path / "doc.pdf")
    _block_pymupdf(monkeypatch)

    pages, info = _load_pages(pdf, pdf_dpi=144)
    assert info["total_pages"] == 2 and pages[0].size == (400, 200)

    outputs, parts = _split_pdf_pages(pdf, tmp_path, pdf_dpi=144, output_format="png", compression_quality=90)
    assert len(outputs) == 2 and parts[0]["source_size"] == [400, 200]

    assert _load_source_image(pdf, page=2).size == (200, 400)

    dest = tmp_path / "out" / "page.jpg"
    assert _generate_pdf_image(pdf, 0, dest, (100, 100)) == dest and dest.exists()

    annotation = SimpleNamespace(page_index=0, page_label=None, anchor=None, id="a")
    png = crop_pdf_page(pdf, annotation, dpi=72)
    assert png is not None and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_a_clip_of_a_page_is_cut_from_the_rendered_page(tmp_path, monkeypatch):
    import io

    from PIL import Image

    from fichero_server.models.anchors import AnchorSpace
    from fichero_server.workflows.tools._annotation_input import crop_pdf_page

    pdf = _write_pdf(tmp_path / "doc.pdf")
    _block_pymupdf(monkeypatch)
    anchor = SimpleNamespace(space=AnchorSpace.normalized, rect=[0.0, 0.0, 0.5, 0.5])
    annotation = SimpleNamespace(page_index=0, page_label=None, anchor=anchor, id="a")
    png = crop_pdf_page(pdf, annotation, dpi=72)
    assert Image.open(io.BytesIO(png)).size == (100, 50)


@pytest.mark.parametrize("rotation", [0, 90, 270])
def test_a_region_render_draws_only_the_region_and_matches_the_cut_full_render(tmp_path, rotation):
    from PIL import ImageChops

    from fichero_server.media.pdf_render import PdfPages

    pdf = _write_pdf(tmp_path / "doc.pdf", rotation=rotation)
    region = (0.25, 0.1, 0.5, 0.4)
    with PdfPages(pdf) as pages:
        full = pages.render(0, 2.0)
        part = pages.render(0, 2.0, region=region)
    x, y, w, h = region
    box = (round(x * full.width), round(y * full.height), round((x + w) * full.width), round((y + h) * full.height))
    want = full.crop(box)
    assert abs(part.width - want.width) <= 1 and abs(part.height - want.height) <= 1
    assert part.width < full.width and part.height < full.height
    common = (min(part.width, want.width), min(part.height, want.height))
    diff = ImageChops.difference(part.crop((0, 0, *common)), want.crop((0, 0, *common)))
    assert max(sum(px) for px in diff.getdata()) < 60


def test_split_pdf_pages_closes_the_pdf_when_a_save_fails(tmp_path, monkeypatch):
    from fichero_server.media import pdf_render
    from fichero_server.workflows.tools import split_images

    pdf = _write_pdf(tmp_path / "doc.pdf")
    closed = []
    real_close = pdf_render.PdfPages.close
    monkeypatch.setattr(pdf_render.PdfPages, "close", lambda self: (closed.append(1), real_close(self))[1])

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(split_images, "_save_image", boom)
    with pytest.raises(OSError):
        split_images._split_pdf_pages(pdf, tmp_path, pdf_dpi=72, output_format="png", compression_quality=90)
    assert closed == [1]
