"""#8499: a reading step never sends a model more line pictures in one prompt than the model accepts.

The limit is the model card's (`line_reader.MODEL_IMAGE_LIMITS`), 20 when the model states none. A page's lines are split into
batches under it, in reading order, and the answers merged line by line. A provider 400 that names an image limit splits the
batch to that size and asks each part once more; a second refusal is not split again."""
from __future__ import annotations

import asyncio
import json

import pytest
from PIL import Image, ImageDraw

from fichero_server import llm
from fichero_server.llm import LLMConfig, line_reader
from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryLevel, OCRGeometryResult

LINE_H = 45
KNOWN = "x"
UNKNOWN = "unknown-model-8499"


def _text(i: int) -> str:
    return f"linha {i:02d}"


def _page(tmp_path, n: int):
    path = tmp_path / "p.png"
    height = LINE_H * n + 20
    image = Image.new("RGB", (400, height), "white")
    draw = ImageDraw.Draw(image)
    boxes = []
    for i in range(n):
        y = 10 + LINE_H * i
        draw.rectangle([10, y, 390, y + 30], fill=((i * 5) % 256, 20, 200))  # a picture of its own for every line
        poly = [[10, y], [390, y], [390, y + 30], [10, y + 30]]
        boxes.append(OCRGeometryBox(text="", bbox=[0.025, y / height, 0.95, 30 / height], level=OCRGeometryLevel.LINE, provider="kraken",
                                    model="m", source="working-pass",
                                    metadata={"segment_id": f"s{i}", "polygon_px": poly,
                                              "baseline_px": [[10, y + 25], [390, y + 25]],
                                              "pixel_frame": {"width": 400, "height": height}}))
    image.save(path)
    return str(path), OCRGeometryResult(text="", provider="kraken", model="m", boxes=boxes, source="working-pass", metadata={})


def _run(monkeypatch, tmp_path, n: int, *, model: str = KNOWN, granularity: str | None = "page", page_context: bool = False,
         refuse_over: int | None = None, named: int | None = None, limit: int | None = None):
    """Read an n-line page through the real line reader with only the model faked; return (lines read in order, images per call).
    `refuse_over`: the provider refuses any call with more pictures than this, and names `named` (default: the same) as the limit."""
    if limit is not None:
        monkeypatch.setattr(line_reader, "MODEL_IMAGE_LIMITS", {KNOWN: limit})
    path, geometry = _page(tmp_path, n)
    page = Image.open(path)
    by_picture = {line_reader._crop_data_uri(page, b.metadata["polygon_px"]): _text(i) for i, b in enumerate(geometry.boxes)}
    asked: list[int] = []

    async def model_call(images, prompt, config, **_):
        asked.append(len(images))
        if refuse_over is not None and len(images) > refuse_over:
            raise RuntimeError(f"Error code: 400 - {{'error': {{'message': 'At most {named or refuse_over} image(s) may be provided "
                               f"in one prompt. (parameter=image)'}}}}")
        shown = [by_picture[i] for i in images if i in by_picture]  # the page picture, if it rides, is not one of the lines
        return json.dumps(shown)

    monkeypatch.setattr(llm, "vision", model_call)
    out = asyncio.run(line_reader.read_lines(path, geometry, LLMConfig(provider="openrouter", model=model), granularity=granularity,
                                             page_context=page_context))
    read = [b.text for b in out.boxes if b.level == OCRGeometryLevel.LINE]
    return read, asked


def test_a_45_line_page_with_a_model_limit_of_30_makes_two_calls_of_30_and_15_in_line_order(monkeypatch, tmp_path):
    read, asked = _run(monkeypatch, tmp_path, 45, limit=30)
    assert asked == [30, 15]
    assert read == [_text(i) for i in range(45)]


def test_a_model_that_states_no_limit_is_asked_at_most_20_images_at_once(monkeypatch, tmp_path):
    assert line_reader.images_per_call(UNKNOWN) == 20
    read, asked = _run(monkeypatch, tmp_path, 25, model=UNKNOWN)
    assert asked == [20, 5]
    assert read == [_text(i) for i in range(25)]


def test_with_the_page_beside_the_lines_no_call_carries_more_than_the_limit(monkeypatch, tmp_path):
    read, asked = _run(monkeypatch, tmp_path, 45, limit=30, page_context=True)
    assert max(asked) <= 30, asked
    assert read == [_text(i) for i in range(45)]


def test_a_provider_400_naming_an_image_limit_splits_the_batch_and_retries_once(monkeypatch, tmp_path):
    read, asked = _run(monkeypatch, tmp_path, 4, refuse_over=2)
    assert asked == [4, 2, 2]
    assert read == [_text(i) for i in range(4)]


def test_a_second_400_naming_the_limit_is_not_split_again(monkeypatch, tmp_path):
    with pytest.raises(RuntimeError, match="At most 2 image"):
        _run(monkeypatch, tmp_path, 4, refuse_over=1, named=2)
