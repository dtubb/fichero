"""A rotated line's crop is turned upright before a model sees it (`source.segment.text-orientation`, #7108),
and a baseline proposed for it follows the turn."""

from __future__ import annotations

import pytest
from PIL import Image, ImageDraw

from fichero_server.api.routes.document.segments import proposed_baseline
from fichero_server.llm.line_cut import crop_line

RED, BLUE, PAPER = (220, 20, 20), (20, 20, 220), (255, 255, 255)


def _spine_page(turn: int) -> tuple[Image.Image, list]:
    """A page with one line whose text starts RED at its left and ends BLUE, turned `turn` degrees clockwise."""
    upright = Image.new("RGB", (100, 20), PAPER)
    draw = ImageDraw.Draw(upright)
    draw.rectangle([0, 0, 49, 19], fill=RED)
    draw.rectangle([50, 0, 99, 19], fill=BLUE)
    turned = upright.rotate(-turn, expand=True, fillcolor=PAPER)  # PIL turns counter-clockwise
    page = Image.new("RGB", (300, 300), PAPER)
    page.paste(turned, (100, 100))
    w, h = turned.size
    return page, [[100, 100], [100 + w, 100], [100 + w, 100 + h], [100, 100 + h]]


def _colour_at(crop: Image.Image, fx: float, fy: float) -> tuple[int, int, int]:
    return crop.getpixel((round(crop.width * fx), round(crop.height * fy)))


@pytest.mark.parametrize("turn", [90, 180, 270])
def test_a_turned_lines_crop_reads_left_to_right_again(turn):
    page, polygon = _spine_page(turn)
    crop = crop_line(page, polygon, orientation=turn)
    assert crop.width > crop.height
    left, right = _colour_at(crop, 0.35, 0.5), _colour_at(crop, 0.65, 0.5)
    assert left[0] > 150 and left[2] < 100, left
    assert right[2] > 150 and right[0] < 100, right


def test_no_orientation_leaves_the_crop_as_it_was():
    page, polygon = _spine_page(0)
    assert crop_line(page, polygon, orientation=None).size == crop_line(page, polygon).size
    assert crop_line(page, polygon, orientation=0).size == crop_line(page, polygon).size


def test_a_proposed_baseline_for_a_line_turned_90_runs_down_the_page():
    # A tall narrow box on a square page: the text runs top to bottom, standing on the box's LEFT edge side
    # (a quarter in from the side the letters' feet point to).
    baseline = proposed_baseline([0.4, 0.2, 0.1, 0.6], "ltr", orientation=90)
    (x0, y0), (x1, y1) = baseline
    assert x0 == pytest.approx(x1) and y1 > y0
    assert x0 == pytest.approx(0.4 + 0.1 * 0.25)


def test_a_proposed_baseline_for_a_line_turned_270_runs_up_the_page_on_the_right():
    (x0, y0), (x1, y1) = proposed_baseline([0.4, 0.2, 0.1, 0.6], "ltr", orientation=270)
    assert x0 == pytest.approx(x1) and y1 < y0
    assert x0 == pytest.approx(0.4 + 0.1 * 0.75)


def test_a_proposed_baseline_for_a_line_turned_180_runs_right_to_left_along_the_top():
    (x0, y0), (x1, y1) = proposed_baseline([0.1, 0.4, 0.6, 0.1], "ltr", orientation=180)
    assert y0 == pytest.approx(y1) and x1 < x0
    assert y0 == pytest.approx(0.4 + 0.1 * 0.25)


def test_with_no_orientation_the_baseline_is_as_before():
    assert proposed_baseline([0.1, 0.4, 0.6, 0.1], "ltr") == proposed_baseline([0.1, 0.4, 0.6, 0.1], "ltr", orientation=0)
