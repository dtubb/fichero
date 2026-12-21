"""#8297: a model asked to read the page's lines that leaves lines unwritten reports it (lines read of lines found), and one
that answers for no line fails the page: it saves no reading under its name, and the lines keep the text they had.

Measured 2026-12-20: openrouter/google/gemini-4-hydrogen read 1 of 123 lines (its reasoning took each call's whole ceiling),
the step ended "1/1 succeeded", and the page's lines showed the earlier Kraken text under the new model's name.
"""
from __future__ import annotations

import json

import pytest

from tests.unit.workflows.test_one_line_pass_read_many import (  # noqa: F401  (`page` is the shared fixture)
    TEACHER, _counting, _kraken_reads, _lines, _passes, page,
)


async def _model_reads(page, monkeypatch, answer):  # noqa: F811
    import fichero_server.llm as llm
    from fichero_server.llm import LLMConfig
    from fichero_server.workflows.tools.sources import files_tool
    from fichero_server.workflows.tools.transcribe import transcribe

    async def teacher(images, prompt, config, **_):
        return answer(len(images))

    monkeypatch.setattr(llm, "vision", teacher)
    library, doc = page["library"], page["doc"]
    src = await files_tool(inputs={}, state={"selected_doc_ids": [doc.id], "library_path": library},
                           llm_config=LLMConfig(provider="", model=""))
    return await transcribe(
        inputs={"files": src["files"], "documents": src["documents"], "vision_mode": "kraken", "regions_first": False,
                "lines_read_by": "model"},
        state={"library_path": library, "task_id": None}, llm_config=LLMConfig(provider=TEACHER[0], model=TEACHER[1]))


async def _kraken_read_first(page, monkeypatch):  # noqa: F811
    from tests.unit.workflows.test_one_line_pass_read_many import _transcribe

    await _transcribe(page)  # Kraken finds the lines: the page's one line pass
    (lines_pass,) = _passes(page)
    _kraken_reads(monkeypatch, ["kraken uno", "kraken dos", "kraken tres"])
    await _transcribe(page, kraken_model="kraken-mccatmus")
    return lines_pass


@pytest.mark.asyncio
async def test_a_model_that_answers_for_no_line_fails_the_page_and_the_lines_keep_their_text(page, monkeypatch):  # noqa: F811
    from fichero_server.models import Artifact

    lines_pass = await _kraken_read_first(page, monkeypatch)
    before = {a.id for a in page["db"].query(Artifact, document_id=page["doc"].id)}
    result = await _model_reads(page, monkeypatch, lambda n: "")
    error = result.get("error") or result["results"][0].get("error")
    assert error and f"{TEACHER[1]} read 0 of 3 lines: 3 got no answer" in error, result
    made = [a for a in page["db"].query(Artifact, document_id=page["doc"].id) if a.id not in before]
    assert not [a for a in made if a.model == TEACHER[1]], "no reading is saved under the name of a model that wrote nothing"
    assert _counting(page, _lines(page, lines_pass.id)) == ["kraken uno", "kraken dos", "kraken tres"]
    assert [p.id for p in _passes(page)] == [lines_pass.id]


@pytest.mark.asyncio
async def test_a_model_that_leaves_a_line_unwritten_says_lines_read_of_lines_found(page, monkeypatch):  # noqa: F811
    lines_pass = await _kraken_read_first(page, monkeypatch)
    singles = iter(['["modelo uno"]', "", '["modelo tres"]'])
    result = await _model_reads(page, monkeypatch, lambda n: "not json" if n > 1 else next(singles))
    assert not result.get("error"), result.get("error")
    said = json.dumps(result.get("notes"))
    assert f"{TEACHER[1]} read 2 of 3 lines: 1 got no answer" in said, said
    # Each line holds the text of the reader that wrote it: the unwritten line is still Kraken's.
    assert _counting(page, _lines(page, lines_pass.id)) == ["modelo uno", "kraken dos", "modelo tres"]
