"""reading.script-matches-tag (#8430), through the real Transcribe tool on a Bali-tagged page: a reading whose letters are
half Balinese and half Myanmar is marked `wrong_script` and is not failed (the 0.8 page failure of #8187 is not reached);
a pure Myanmar read still fails the page; a Balinese read carries no mark."""
from __future__ import annotations

import pytest

from fichero_server.db.manager import db_manager
from fichero_server.llm.read_guard import ModelText

pytestmark = pytest.mark.usefixtures("cloud_call_project")

BALINESE = "".join(chr(0x1B05 + i) for i in range(32))
MYANMAR = "".join(chr(0x1000 + i) for i in range(33))
EARLIER = "ᬅᬓ᭄ᬭ ᬲᬂ ᬩᬲ"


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
async def test_a_half_and_half_read_of_a_bali_page_is_marked_and_not_failed(test_package, tmp_path, monkeypatch):
    library = str(test_package)
    db = db_manager.get_database(library)
    doc = _page(db, tmp_path, "Bali")
    _model_answers(monkeypatch, ModelText(BALINESE[:16] + MYANMAR[:16], "stop"))

    result = await _transcribe(library, doc)

    page = result["results"][0]
    assert not page.get("error"), page
    flag = page["read_flag"]
    assert flag["kind"] == "wrong_script" and flag["measure"]["script_share"] == 0.5
    assert flag["measure"]["top_other"] == "Mymr"


@pytest.mark.asyncio
async def test_a_pure_myanmar_read_of_a_bali_page_still_fails_the_page(test_package, tmp_path, monkeypatch):
    library = str(test_package)
    db = db_manager.get_database(library)
    doc = _page(db, tmp_path, "Bali")
    _model_answers(monkeypatch, ModelText(MYANMAR, "stop"))

    result = await _transcribe(library, doc)

    assert result["results"][0].get("error_kind") == "wrong-script", result["results"][0]


@pytest.mark.asyncio
async def test_a_balinese_read_of_a_bali_page_carries_no_mark(test_package, tmp_path, monkeypatch):
    library = str(test_package)
    db = db_manager.get_database(library)
    doc = _page(db, tmp_path, "Bali")
    _model_answers(monkeypatch, ModelText(BALINESE, "stop"))

    result = await _transcribe(library, doc)

    page = result["results"][0]
    assert not page.get("error") and "read_flag" not in page, page
