"""A page-reading step sends the page at the longest side its recipe names, and the run stores it (#9541)."""

import base64
import io
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from PIL import Image

from fichero_server.llm import LLMConfig
from fichero_server.workflows.tools.vision_base import VisionToolConfig, process_vision


def _tool_config() -> VisionToolConfig:
    return VisionToolConfig(artifact_type="transcription", update_page_content=False, trigger_embedding=False)


def _sent_longest_side(images: list[str]) -> int:
    raw = base64.b64decode(images[0].split(",", 1)[1])
    return max(Image.open(io.BytesIO(raw)).size)


async def _read(page: Path, library: Path, **extra) -> tuple[int, dict]:
    sent: list[str] = []

    async def _vision(*args, **kwargs):
        sent.extend(kwargs.get("images") or [])
        return "words"

    save = AsyncMock(return_value="artifact-1")
    with (
        patch("fichero_server.workflows.tools.vision_base.save_artifact", new=save),
        patch("fichero_server.llm.vision", new=_vision),
    ):
        await process_vision(
            files=[str(page)],
            documents=[],
            prompt="Transcribe this page.",
            llm_config=LLMConfig(provider="mock", model="mock-vl"),
            library_path=str(library),
            task_id=None,
            tool_config=_tool_config(),
            vision_mode="llm",
            **extra,
        )
    return _sent_longest_side(sent), save.await_args.kwargs["data"]


@pytest.mark.asyncio
async def test_one_page_read_at_two_set_sizes_stores_both_sizes(tmp_path: Path) -> None:
    page = tmp_path / "page.png"
    Image.new("RGB", (3000, 2000), "white").save(page)
    library = tmp_path / "lib.fichero"
    library.mkdir()

    small, small_data = await _read(page, library, max_image_dimension=1000)
    large, large_data = await _read(page, library, max_image_dimension=2500)

    assert (small, large) == (1000, 2500)
    assert small_data["image_max_dimension"] == 1000
    assert large_data["image_max_dimension"] == 2500


@pytest.mark.asyncio
async def test_zero_sends_the_source_at_its_own_size(tmp_path: Path) -> None:
    page = tmp_path / "page.png"
    Image.new("RGB", (3000, 2000), "white").save(page)
    library = tmp_path / "lib.fichero"
    library.mkdir()

    sent, data = await _read(page, library, max_image_dimension=0)

    assert sent == 3000
    assert data["image_max_dimension"] == 0


def test_transcribe_recipe_writes_the_default_the_step_sends() -> None:
    from fichero_server.workflows.tools.transcribe import TRANSCRIBE_CONFIG

    assert TRANSCRIBE_CONFIG["max_image_dimension"]["default"] == 2048
