"""#8504 (`step.correct.page-image-is-resolved`): the review step reads each page from its stored image, as the reading steps
do, not from the relative `files/<folder>/<hash>_...` path the run hands it. A page whose image is missing fails that page
only, with a message that says so; the other pages still run.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from PIL import Image, ImageDraw

from fichero_server.llm import LLMConfig
from fichero_server.models import DocType, Document, FileType
from fichero_server.workflows.tools.vision_base import VisionToolConfig, process_vision
from tests.unit.workflows.test_every_step_sends_the_edited_image_6296 import _size_of_uri

REVIEW = VisionToolConfig(artifact_type="transcription_review", supports_apple_vision=False, update_page_content=False,
                          trigger_embedding=False, skip_if_artifact_exists=False)


def _stored_page(db, library: str, folder: str, name: str, size: tuple[int, int]) -> Document:
    """A page the way an import stores it: its image under the package's `files/<folder>/`, an absolute path in the row."""
    path = Path(library) / "files" / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", size, "white")
    ImageDraw.Draw(image).rectangle([12, 14, 60, 20], fill=(0, 0, 0))
    image.save(path)
    doc = Document(name=name, doc_type=DocType.file, file_type=FileType.image, path=str(path))
    db.save(doc)
    return doc


async def _review(library: str, docs: list[Document], files: list[str], monkeypatch):
    import fichero_server.llm as llm

    sent = []

    async def model(images, prompt, config, **_):
        sent.extend(_size_of_uri(i) for i in images)
        return "una hoja rayada"

    monkeypatch.setattr(llm, "vision", model)
    result = await process_vision(
        files=files, documents=[d.model_dump(mode="json") for d in docs], prompt="p", library_path=library,
        llm_config=LLMConfig(provider="openrouter", model="m"), task_id="t", tool_config=REVIEW, vision_mode="llm",
        save_to_db=True)
    return result, sent


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_a_review_over_four_pages_in_a_folder_named_with_digits_reads_all_four(test_package, monkeypatch):
    """The #8504 run: the review gets `files/4_/<hash>_...` paths that do not exist; each page is read from its stored image."""
    from fichero_server.db import db_manager

    library = str(test_package)
    db = db_manager.get_database(library)
    docs = [_stored_page(db, library, "4_", f"{i:032x}_4_Hoja_{i}_Verso.JPG", (120 + i, 90)) for i in range(4)]
    files = [f"files/4_/{i:032x}_4_Hoja_{i}_Verso.JPG" for i in range(4)]

    result, sent = _run(_review(library, docs, files, monkeypatch))

    assert not result.get("error"), result.get("error")
    assert [r.get("error") for r in result["results"]] == [None] * 4
    assert sent == [Image.open(d.path).size for d in docs]


def test_a_missing_image_fails_that_page_only_and_the_others_still_run(test_package, monkeypatch):
    from fichero_server.db import db_manager

    library = str(test_package)
    db = db_manager.get_database(library)
    good = _stored_page(db, library, "4_", "aaaa_4_Hoja_1_Verso.JPG", (100, 80))
    gone = _stored_page(db, library, "4_", "bbbb_4_Hoja_2_Verso.JPG", (100, 80))
    Path(gone.path).unlink()  # the stored image is no longer on disk
    files = ["files/4_/aaaa_4_Hoja_1_Verso.JPG", "files/4_/bbbb_4_Hoja_2_Verso.JPG"]

    result, sent = _run(_review(library, [good, gone], files, monkeypatch))

    assert result["results"][0].get("error") is None and result["results"][0].get("text"), result["results"][0]
    failed = result["results"][1]
    assert failed.get("error") and "missing image" in str(failed["error"]).lower(), failed
    assert sent == [Image.open(good.path).size], "the good page was not reviewed"
