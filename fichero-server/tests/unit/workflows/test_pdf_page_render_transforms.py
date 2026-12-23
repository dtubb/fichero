"""A PDF page the LLM vision path rasterises keeps its content (#8268).

Quartz drew every page with a scale-only transform: a page with an offset CropBox was clipped or shifted and a
rotated page was drawn unrotated. The Quartz tests are `macos_only`: the macOS job runs them, the Linux runners say why they skip. When Quartz fails,
the fallback draws the requested page through pdfium (it used to open the file with Pillow, which returns no page
or the wrong one)."""

from __future__ import annotations

import base64
import io
from unittest.mock import patch

import pytest
from PIL import Image

from fichero_server.workflows.tools import vision_base
from tests.pdf_writer import PdfPage, write_pdf

RED, GREEN, BLUE, BLACK = (1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, 0)
SIZE = 40  # a corner marker's side in points


def _markers(box):
    """Four coloured squares inside ``box`` = (x0, y0, x1, y1), from the top-left corner."""
    x0, y0, x1, y1 = box
    return [
        (x0, y0, x0 + SIZE, y0 + SIZE, RED),
        (x1 - SIZE, y0, x1, y0 + SIZE, GREEN),
        (x0, y1 - SIZE, x0 + SIZE, y1, BLUE),
        (x1 - SIZE, y1 - SIZE, x1, y1, BLACK),
    ]


def _pages(tmp_path):
    return write_pdf(tmp_path / "mixed.pdf", [
        PdfPage(size=(300, 400), rects=_markers((0, 0, 300, 400))),
        PdfPage(size=(500, 300), rects=_markers((0, 0, 500, 300))),
        PdfPage(size=(300, 500), rotation=90, rects=_markers((0, 0, 300, 500))),
        PdfPage(size=(400, 400), crop=(100, 60, 340, 360), rects=_markers((100, 60, 340, 360))),
    ])


def _corners(img: Image.Image) -> list[tuple[int, ...]]:
    """The pixel a quarter-marker in from each corner: top-left, top-right, bottom-left, bottom-right."""
    img = img.convert("RGB")
    inset = max(2, img.width // 20)
    return [img.getpixel(point) for point in (
        (inset, inset), (img.width - 1 - inset, inset), (inset, img.height - 1 - inset),
        (img.width - 1 - inset, img.height - 1 - inset),
    )]


def _near(pixel, colour) -> bool:
    return all(abs(got - want * 255) < 60 for got, want in zip(pixel, colour))


def _decode(uri: str) -> Image.Image:
    assert uri.startswith("data:image/jpeg;base64,")
    return Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))).convert("RGB")


@pytest.mark.macos_only
def test_quartz_keeps_all_four_corner_markers_of_mixed_rotated_and_cropped_pages(tmp_path):
    path = _pages(tmp_path)
    # Displayed size in points: the rotated page is turned, the cropped one is its CropBox.
    displayed = [(300, 400), (500, 300), (500, 300), (240, 300)]
    for index, (width, height) in enumerate(displayed):
        cg_image, count = vision_base._render_pdf_page_to_cgimage(str(path), index, dpi=72)
        assert count == 4
        img = vision_base._cgimage_to_pil_image(cg_image).convert("RGB")
        assert img.size == (width, height), f"page {index}"
        corners = _corners(img)
        if index == 2:  # a 90 degree turn: the page's top-left marker lands at the top-right
            expected = [BLUE, RED, BLACK, GREEN]
        else:
            expected = [RED, GREEN, BLUE, BLACK]
        for pixel, colour in zip(corners, expected):
            assert _near(pixel, colour), f"page {index}: {corners}"


def test_forced_quartz_failure_decodes_page_two_through_pdfium(tmp_path):
    path = _pages(tmp_path)
    with patch.object(vision_base, "_render_pdf_page_to_cgimage", side_effect=RuntimeError("no Quartz")):
        uri = vision_base._pdf_page_to_data_uri(str(path), 1, max_dimension=2048)
    img = _decode(uri)
    # Page two is 500 x 300 points, drawn at 300 dpi: 2083 x 1250, bounded to 2048 on its long side.
    assert img.width == 2048 and abs(img.height - 1229) <= 1, img.size
    for pixel, colour in zip(_corners(img), [RED, GREEN, BLUE, BLACK]):
        assert _near(pixel, colour), _corners(img)


@pytest.mark.macos_only
def test_the_fallback_and_quartz_send_the_same_pixel_size(tmp_path):
    path = _pages(tmp_path)
    quartz = _decode(vision_base._pdf_page_to_data_uri(str(path), 3, max_dimension=1000))
    with patch.object(vision_base, "_render_pdf_page_to_cgimage", side_effect=RuntimeError("no Quartz")):
        fallback = _decode(vision_base._pdf_page_to_data_uri(str(path), 3, max_dimension=1000))
    assert abs(quartz.width - fallback.width) <= 1 and abs(quartz.height - fallback.height) <= 1
