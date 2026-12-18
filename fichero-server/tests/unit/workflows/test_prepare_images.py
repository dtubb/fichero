"""Tests for the prepare_images workflow tool (#1390)."""

from __future__ import annotations

import pytest

pytest.importorskip("PIL")

from PIL import Image

from fichero_server.workflows.registry import get_tool, get_tool_def
from fichero_server.workflows.tools.prepare_images import prepare_image_file


def _save_oriented_jpeg(path, orientation: int) -> None:
    image = Image.new("RGB", (10, 20), color="white")
    exif = Image.Exif()
    exif[274] = orientation
    image.save(path, format="JPEG", exif=exif)


def test_prepare_image_file_applies_exif_orientation_without_touching_source(tmp_path):
    source = tmp_path / "scan.jpg"
    output_dir = tmp_path / "prepared"
    _save_oriented_jpeg(source, orientation=6)

    before_bytes = source.read_bytes()

    result = prepare_image_file(
        source,
        output_dir,
        output_format="png",
        compression_quality=90,
        grayscale=False,
        autocontrast=False,
    )

    assert source.read_bytes() == before_bytes
    assert result["error"] is None
    assert result["outputs"] == [str(output_dir / "scan.png")]
    assert result["details"]["total_pages"] == 1
    assert result["details"]["pages"][0]["original_size"] == [10, 20]
    assert result["details"]["pages"][0]["prepared_size"] == [20, 10]
    assert result["details"]["pages"][0]["rotation_applied"]["applied"] is True

    with Image.open(result["outputs"][0]) as prepared:
        assert prepared.size == (20, 10)


def test_prepare_images_tool_is_registered():
    tool = get_tool("prepare_images")
    tool_def = get_tool_def("prepare_images")

    assert tool is not None
    assert tool_def is not None
    assert tool_def.name == "prepare_images"
    assert tool_def.uses_llm is False


def test_a_prepare_images_run_reports_one_file_row_per_page_with_progress_7328(tmp_path):
    """#7328: Activity shows Prepare Images as Run > Step > File: each page starts and completes with its place in the
    run (index of total) and says in words what was found; a page that fails is a file_error carrying the reason."""
    import asyncio

    good = []
    for n in (1, 2):
        path = tmp_path / f"p{n}.jpg"
        _save_oriented_jpeg(path, orientation=6 if n == 1 else 1)
        good.append(str(path))
    bad = tmp_path / "broken.jpg"
    bad.write_bytes(b"not an image")
    events: list[tuple[str, dict]] = []

    async def callback(event_type, payload):
        events.append((event_type, payload))

    tool = get_tool("prepare_images")
    asyncio.run(tool({"files": good + [str(bad)], "output_dir": str(tmp_path / "out"), "__progress_callback": callback},
                     {}, None))

    starts = [p for t, p in events if t == "file_start"]
    done = [p for t, p in events if t == "file_complete"]
    errors = [p for t, p in events if t == "file_error"]
    assert [(p["file_index"], p["file_total"]) for p in starts] == [(1, 3), (2, 3), (3, 3)]
    assert [p["file_path"] for p in starts] == good + [str(bad)]
    assert [p["file_index"] for p in done] == [1, 2], "done count rises with each page"
    assert "turned" in done[0]["message"] and "turned" not in done[1]["message"], [p["message"] for p in done]
    assert len(errors) == 1 and errors[0]["file_path"] == str(bad) and errors[0]["error"], errors
