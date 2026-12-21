"""processing.checks.wrong-script-fails-the-page (#8187): through the real Transcribe tool, a read in a confidently wrong
script fails its page (an error, the page's text kept, nothing downstream); a read in the page's script, and a loop's
ordinary warning, do not."""
from __future__ import annotations

import pytest

from fichero_server.db.manager import db_manager
from fichero_server.llm.read_guard import ModelText

pytestmark = pytest.mark.usefixtures("cloud_call_project")

ARABIC = "بسم الله الرحمن الرحيم والحمد لله رب العالمين"
LATIN = "In principio creavit Deus caelum et terram, terra autem erat inanis"
EARLIER = "النص السابق لهذه الصفحة، مراجع باليد."


def _page(db, tmp_path, script):
    from PIL import Image

    from fichero_server.models import DocType, Document, FileType

    path = tmp_path / "page_007.png"
    Image.new("RGB", (32, 32), "white").save(path)
    doc = Document(name=path.name, doc_type=DocType.file, file_type=FileType.image, path=str(path),
                   page_content=EARLIER, script=script)
    db.save(doc)
    return doc


async def _transcribe(library, doc):
    from fichero_server.llm import LLMConfig
    from fichero_server.workflows.tools.sources import files_tool
    from fichero_server.workflows.tools.transcribe import transcribe

    config = LLMConfig(provider="omlx", model="Qwen2.5-VL-3B")
    src = await files_tool(inputs={}, state={"selected_doc_ids": [doc.id], "library_path": library}, llm_config=config)
    return await transcribe(inputs={"files": src["files"], "documents": src["documents"], "vision_mode": "llm",
                                    "force_ocr": True}, state={"library_path": library}, llm_config=config)


def _model_answers(monkeypatch, answer):
    import fichero_server.llm as llm

    async def model(images, prompt, config, **_):
        return answer

    monkeypatch.setattr(llm, "vision", model)


@pytest.mark.asyncio
async def test_a_latin_read_of_an_arabic_page_fails_the_page_and_keeps_its_text(test_package, tmp_path, monkeypatch):
    from fichero_server.models import Document

    library = str(test_package)
    db = db_manager.get_database(library)
    doc = _page(db, tmp_path, "Arab")
    _model_answers(monkeypatch, ModelText(LATIN, "stop"))

    result = await _transcribe(library, doc)

    page = result["results"][0]
    assert page.get("error_kind") == "wrong-script" and "script" in page["error"], page
    assert db.get(Document, doc.id).page_content == EARLIER
    assert result["records"] == []


@pytest.mark.asyncio
async def test_an_arabic_read_of_an_arabic_page_is_not_failed(test_package, tmp_path, monkeypatch):
    library = str(test_package)
    db = db_manager.get_database(library)
    doc = _page(db, tmp_path, "Arab")
    _model_answers(monkeypatch, ModelText(ARABIC, "stop"))

    result = await _transcribe(library, doc)

    assert not result["results"][0].get("error"), result["results"][0]


@pytest.mark.asyncio
async def test_a_page_with_no_stated_script_is_not_failed_for_its_reading(test_package, tmp_path, monkeypatch):
    library = str(test_package)
    db = db_manager.get_database(library)
    doc = _page(db, tmp_path, None)
    _model_answers(monkeypatch, ModelText(LATIN, "stop"))

    result = await _transcribe(library, doc)

    assert not result["results"][0].get("error"), result["results"][0]
