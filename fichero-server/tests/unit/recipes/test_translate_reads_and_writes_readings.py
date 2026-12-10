"""`designer.translate.reads-the-chosen-reading` and `one-reading-per-language` (#6052): the step sends text, never the picture,
and each language asked leaves the page one reading that says its language and the reading it came from."""
from __future__ import annotations

import pytest

from fichero_server import llm
from fichero_server.llm.working_lines import write_readings, working_lines
from fichero_server.models import Artifact, ContentRepresentation, DocType, Document, FileType, Status
import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.maintenance.project_conversion import convert_new_results
from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult
from fichero_server.recipes import translate_step

pytestmark = pytest.mark.source_model

LINES = 20


def _page(db) -> Document:
    page = Document(name="p1.jpg", doc_type=DocType.file, file_type=FileType.image, path="/demo/p1.jpg", status=Status.completed)
    db.save(page)
    boxes = [OCRGeometryBox(text=f"linea {i}", bbox=[0.1, 0.02 + i * 0.04, 0.8, 0.03], level="line", confidence=0.9,
                            provider="kraken", model="blla") for i in range(LINES)]
    db.save(Artifact(document_id=page.id, artifact_type="regions", provider="kraken", model="blla", content="",
                     ocr_geometry=OCRGeometryResult(provider="kraken", text="", boxes=boxes)))
    assert convert_new_results(db, page.id, run_id="r0") == "converted"
    return page


@pytest.fixture
def asked(monkeypatch):
    """The model, faked at `llm.chat`: every request it was sent, answering "<language> translation"."""
    sent: list[dict] = []

    async def chat(prompt, config, **kw):
        sent.append({"prompt": prompt, "config": config, **kw})
        return f"translated {len(sent)}"

    monkeypatch.setattr(llm, "chat", chat)
    return sent


def _translate(db, page, *, languages, level=None):
    return translate_step.translate_pages(db, [page.id], provider="anthropic", model="claude-haiku-5-5", languages=languages,
                                          source_level=level, run_id="r1")


def test_translate_reads_the_chosen_reading(db, asked):
    page = _page(db)
    lines = working_lines(db, page.id).lines
    assert len(lines) == LINES
    write_readings(db, document_id=page.id, run_id="r0", artifact_id=None, level="modernised",
                   readings=[(line.id, f"línea moderna {i}") for i, line in enumerate(lines[:18])])
    account = _translate(db, page, languages=["en"], level="modernised")
    [request] = asked
    assert all(f"línea moderna {i}" in request["prompt"] for i in range(18))
    assert "linea 0" not in request["prompt"] and "línea moderna 18" not in request["prompt"]
    assert isinstance(request["prompt"], str)  # text only: no image reaches the model
    assert account["lines_skipped"] == 2 and account["translated"] == 1


def test_a_translation_says_its_language(db, asked):
    page = _page(db)
    before = {r.id for r in db.query(ContentRepresentation, document_id=page.id)}
    account = _translate(db, page, languages=["en", "fr"])
    made = [r for r in db.query(ContentRepresentation, document_id=page.id) if r.kind == "translation"]
    assert sorted(r.language for r in made) == ["en", "fr"] and account["translated"] == 2
    assert all(r.derived_from_representation_id in before for r in made)  # each names the reading it was made from
    assert all((r.producer_model or "").endswith("claude-haiku-5-5") for r in made)
    assert before <= {r.id for r in db.query(ContentRepresentation, document_id=page.id)}  # nothing overwritten
    assert [r for r in db.query(ContentRepresentation, document_id=page.id) if r.id in before and r.kind == "translation"] == []


def test_a_page_is_done_per_language(db, asked):
    page = _page(db)
    _translate(db, page, languages=["en"])
    assert translate_step.is_translated(db, page.id, ["en"], "claude-haiku-5-5")
    assert not translate_step.is_translated(db, page.id, ["en", "fr"], "claude-haiku-5-5")
    assert not translate_step.is_translated(db, page.id, ["en"], "another-model")
    again = _translate(db, page, languages=["en"])
    assert again["translated"] == 0 and len(asked) == 1  # a language already on the page is not asked again


def test_a_recipe_run_translates_to_a_reading(db, asked):
    """The run's own entry for the step: pages in, one reading per language out, the step done."""
    from fichero_server.recipes import runner

    pages = [_page(db) for _ in range(3)]
    card = {"card": "translate", "provider": "anthropic", "model": "claude-haiku-5-5", "languages": ["en"], "source_level": None}
    step: dict = {}
    child, state, why = runner._run_translate(db, card, [p.id for p in pages], "r-run", step)
    assert (child, state, why) == (None, "done", None)
    assert step["translate"]["translated"] == 3
    for page in pages:
        made = [r for r in db.query(ContentRepresentation, document_id=page.id) if r.kind == "translation"]
        assert [r.language for r in made] == ["en"]
