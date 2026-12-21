"""source.recipe.every-step-draws-on-the-source (#8276): the whole-page read is built from the project's setup, so a page
in another language and script is never sent Spanish examples. Real pages from the public ground-truth sets."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fichero_server import llm
from fichero_server.llm import LLMConfig
from fichero_server.db import db_manager
from fichero_server.models import DocType, Document, FileType

SETS = Path("/Volumes/FicheroDev/fichero-gate/kraken-exp/gt/sets")
HTR = Path(__file__).parents[3] / "src/fichero_server/resources/default_workflows/transcribe_htr.json"
SPANISH_ONLY = ("Spanish", "Vmd", "dho/dha", "b/v instability", "[sin texto]", "[Rúbrica]")

# (the set, the project's answers for it)
PAGES = [
    ("arabic-maghrebi-manuscripts", {"languages": ["ar"], "scripts": ["Arab"], "directions": {"Arab": "rtl"}, "period": "1400"}),
    ("hebrew-biblia-medieval-bibles", {"languages": ["he"], "scripts": ["Hebr"], "directions": {"Hebr": "rtl"}, "period": "1200"}),
    ("syriac-vienna-cod-syr-1", {"languages": ["syr"], "scripts": ["Syrc"], "directions": {"Syrc": "rtl"}}),
    ("ottoman-turkish", {"languages": ["ota"], "scripts": ["Arab"], "directions": {"Arab": "rtl"}, "period": "1850"}),
    ("greek-polytonic-vienna-phil-gr-130", {"languages": ["grc"], "scripts": ["Grek"], "period": "1100"}),
    ("medieval-latin-clm-13027", {"languages": ["la"], "scripts": ["Latn"], "period": "1200", "place": "Bavaria"}),
    ("old-french-bnf-fr-412", {"languages": ["fro"], "scripts": ["Latn"], "period": "1250", "hand": "gothic bookhand"}),
]


def _first_page(name: str) -> Path:
    found = sorted((SETS / name).glob("*.jpg"))
    assert found, f"the ground-truth set {name} is not at {SETS}: this test needs it and does not skip"
    return found[0]


async def _asked(test_package, monkeypatch, image: Path, answers: dict) -> str:
    from fichero_server.recipes.project import write_project_setup
    from fichero_server.workflows.tools.sources import files_tool
    from fichero_server.workflows.tools.transcribe import transcribe

    seen: list[str] = []

    async def model(images, prompt, config, **_):
        seen.append(prompt)
        return "text"

    monkeypatch.setattr(llm, "vision", model)
    library = str(test_package)
    db = db_manager.get_database(library)
    write_project_setup(Path(db.path).parent, {"purposes": ["transcribe"], "materials": ["handwriting"], **answers}, None)
    doc = Document(name=image.name, doc_type=DocType.file, file_type=FileType.image, path=str(image))
    db.save(doc)
    config = LLMConfig(provider="omlx", model="mock")
    src = await files_tool(inputs={}, state={"selected_doc_ids": [doc.id], "library_path": library}, llm_config=config)
    shipped = json.loads(HTR.read_text(encoding="utf-8"))["nodes"][1]["config"]["prompt"]
    await transcribe(inputs={"files": src["files"], "documents": src["documents"], "vision_mode": "llm", "force_ocr": True,
                             "prompt": shipped}, state={"library_path": library}, llm_config=config)
    assert seen, "the model was never asked"
    return seen[0]


@pytest.mark.asyncio
@pytest.mark.parametrize("name,answers", PAGES, ids=[p[0] for p in PAGES])
async def test_a_page_in_another_language_is_sent_no_spanish_examples(test_package, monkeypatch, name, answers):
    prompt = await _asked(test_package, monkeypatch, _first_page(name), answers)
    assert [w for w in SPANISH_ONLY if w in prompt] == []
    assert "The project states:" in prompt and ("period" in prompt or "script" in prompt)  # its own facts are there instead


@pytest.mark.asyncio
async def test_a_spanish_page_is_told_it_is_spanish_and_its_period_and_place(test_package, monkeypatch):
    prompt = await _asked(test_package, monkeypatch, _first_page("spanish-early-modern-notarial-register"),
                          {"languages": ["es"], "scripts": ["Latn"], "period": "1650", "place": "Popayán", "hand": "procesal"})
    assert "language: Spanish" in prompt and "written about: 1650" in prompt and "place: Popayán" in prompt
    assert "hand: procesal" in prompt
