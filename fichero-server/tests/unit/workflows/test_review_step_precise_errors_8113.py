"""#8113: a review step's vision call gets a real answer or a precise error, never "the model answered with nothing"
when the cause is ours (no key / empty image), and an empty answer carries the model's raw finish reason."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from fichero_server.llm import LLMConfig
from fichero_server.llm.read_guard import ModelText
from fichero_server.models import Artifact, DocType, Document, FileType
from fichero_server.workflows.tools.vision_base import (
    VISION_ERROR_KEY_REFUSED, VisionToolConfig, classify_vision_failure, process_vision,
)
from tests.unit.workflows.test_parallel_fanout_no_semaphore_deadlock import _fresh_vision_semaphore  # noqa: F401 -- autouse

MODULE = "fichero_server.workflows.tools.vision_base"


async def _read(tmp_path, vision, test_package, db, image_uri="data:image/png;base64,AAAA", kept=None):
    image = tmp_path / "page.png"
    image.write_bytes(b"\x89PNG stub")
    page = Document(name="page.png", doc_type=DocType.file, file_type=FileType.image, path=str(image),
                    page_content=kept)
    db.save(page)
    if kept:
        db.save(Artifact(document_id=page.id, artifact_type="transcription", content=kept))
    with (
        patch(f"{MODULE}.file_to_data_uri", return_value=image_uri),
        patch("fichero_server.llm.vision", new=vision),
    ):
        outcome = await process_vision(
            files=[str(image)], documents=[page.model_dump(mode="json")], prompt="Review.",
            llm_config=LLMConfig(provider="openrouter", model="vendor/model", api_key="k"), library_path=test_package,
            task_id=None,
            tool_config=VisionToolConfig(artifact_type="transcription", update_page_content=True,
                                         trigger_embedding=False, supports_apple_vision=True),
            vision_mode="llm")
    return outcome["results"][0], page


@pytest.mark.asyncio
async def test_an_auth_error_names_the_key(tmp_path, test_package, db):
    vision = AsyncMock(side_effect=RuntimeError("401 Unauthorized"))
    result, page = await _read(tmp_path, vision, test_package, db)
    assert "API key" in result["error"] and "401" in result["error"], result["error"]


@pytest.mark.asyncio
async def test_an_empty_image_is_refused_before_any_call(tmp_path, test_package, db):
    vision = AsyncMock(return_value="never")
    result, page = await _read(tmp_path, vision, test_package, db, image_uri="data:image/jpeg;base64,")
    assert vision.await_count == 0
    assert "empty (0 bytes)" in result["error"], result["error"]


@pytest.mark.asyncio
async def test_an_empty_answer_carries_the_raw_finish_reason(tmp_path, test_package, db):
    vision = AsyncMock(return_value=ModelText("", "content_filter"))
    result, page = await _read(tmp_path, vision, test_package, db)
    assert "finish reason: content_filter" in result["error"], result["error"]
    assert "vendor/model" in result["error"] and "openrouter" in result["error"]


@pytest.mark.asyncio
async def test_a_failed_review_step_leaves_the_prior_reading_reviewable(tmp_path, test_package, db):
    vision = AsyncMock(side_effect=RuntimeError("401 Unauthorized"))
    result, page = await _read(tmp_path, vision, test_package, db, kept="Yten dixo el testigo")
    assert result["error"] and not result["text"]
    page = db.get(Document, page.id)
    assert page.page_content == "Yten dixo el testigo"  # the reading the step before made is still the page's
    kept = [a for a in db.query(Artifact, document_id=page.id) if a.artifact_type == "transcription"]
    assert [a.content for a in kept] == ["Yten dixo el testigo"]


@pytest.mark.parametrize("exc", [RuntimeError("401 Unauthorized"), RuntimeError("Invalid API key provided")])
def test_classify_vision_failure_names_a_refused_key(exc):
    assert classify_vision_failure(exc) == VISION_ERROR_KEY_REFUSED


def test_classify_vision_failure_reads_the_status_code():
    exc = RuntimeError("nope")
    exc.status_code = 403
    assert classify_vision_failure(exc) == VISION_ERROR_KEY_REFUSED


@pytest.mark.asyncio
async def test_a_whole_pdf_page_that_renders_empty_is_refused_before_any_call(tmp_path, test_package, db):
    pdf = tmp_path / "book.pdf"
    pdf.write_bytes(b"%PDF-1.4 stub")
    doc = Document(name="book.pdf", doc_type=DocType.file, file_type=FileType.pdf, path=str(pdf))
    db.save(doc)
    vision = AsyncMock(return_value="never")
    with (
        patch(f"{MODULE}._pdf_page_to_data_uri_async", new=AsyncMock(return_value="data:image/jpeg;base64,")),
        patch("fichero_server.media.pdf_render.PdfPages") as pages,
        patch("fichero_server.llm.vision", new=vision),
    ):
        pages.return_value.__enter__.return_value.count = 1
        outcome = await process_vision(
            files=[str(pdf)], documents=[doc.model_dump(mode="json")], prompt="Review.",
            llm_config=LLMConfig(provider="openrouter", model="vendor/model", api_key="k"), library_path=test_package,
            task_id=None,
            tool_config=VisionToolConfig(artifact_type="transcription", update_page_content=True,
                                         trigger_embedding=False, supports_apple_vision=True),
            vision_mode="llm")
    assert vision.await_count == 0
    error = outcome["results"][0]["error"]
    assert "empty (0 bytes)" in error, error  # the refusal reaches the step, not "answered with nothing"


@pytest.mark.asyncio
async def test_a_content_filter_answer_is_one_call_and_a_typed_refusal(tmp_path, test_package, db):
    """#8268: an empty content_filter answer is a provider refusal: no retry, error_kind refusal, no artifact."""
    vision = AsyncMock(return_value=ModelText("", "content_filter"))
    result, page = await _read(tmp_path, vision, test_package, db, kept="Yten dixo el testigo")
    assert vision.await_count == 1
    assert result["error_kind"] == "refusal", result
    assert not result["text"]
    kept = [a for a in db.query(Artifact, document_id=page.id) if a.artifact_type == "transcription"]
    assert [a.content for a in kept] == ["Yten dixo el testigo"]


@pytest.mark.asyncio
async def test_a_declined_middle_page_keeps_two_successes_and_one_actionable_failure(tmp_path, test_package, db):
    """#8268: three pages, the middle answer filtered: the result keeps both readings, names page 2 and says what to do."""
    pdf = tmp_path / "book.pdf"
    pdf.write_bytes(b"%PDF-1.4 stub")
    doc = Document(name="book.pdf", doc_type=DocType.file, file_type=FileType.pdf, path=str(pdf))
    db.save(doc)
    vision = AsyncMock(side_effect=[ModelText("first page", "stop"), ModelText("", "content_filter"), ModelText("third page", "stop")])
    with (
        patch(f"{MODULE}._pdf_page_to_data_uri_async", new=AsyncMock(return_value="data:image/png;base64,AAAA")),
        patch("fichero_server.media.pdf_render.PdfPages") as pages,
        patch("fichero_server.llm.vision", new=vision),
    ):
        pages.return_value.__enter__.return_value.count = 3
        outcome = await process_vision(
            files=[str(pdf)], documents=[doc.model_dump(mode="json")], prompt="Review.",
            llm_config=LLMConfig(provider="openrouter", model="vendor/model", api_key="k"), library_path=test_package,
            task_id=None,
            tool_config=VisionToolConfig(artifact_type="transcription", update_page_content=True,
                                         trigger_embedding=False, supports_apple_vision=True),
            vision_mode="llm")
    result = outcome["results"][0]
    assert vision.await_count == 3
    assert "first page" in result["text"] and "third page" in result["text"]
    assert [(f["page"], f["error_kind"]) for f in result["page_failures"]] == [(2, "refusal")]
    assert "another model" in result["page_failures"][0]["error"] and "page 2" in result["page_failures"][0]["error"]
    assert "error" not in result
