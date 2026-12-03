"""Run a step on selected segments or pages with a chosen model and input reading (`segment-actions.input-reading-is-chosen-and-says-what-it-read`,
`segment-actions.run-sheet-from-the-outline`, `runner.hand-run.run-on-pages-from-three-places`, #7112).

WHY: the run sheet sends `POST /api/recipes/project/start` with `segments` (or `documents`), `steps`, and now `model` and `input_reading`. A run on a
selection reads the reading the person chose, never another one in its place, and what it writes names the reading it was made from.
"""
# ruff: noqa: F811 -- pytest fixtures imported from the sibling tests are named as test arguments
from __future__ import annotations

import json

import pytest

from tests.unit.recipes.test_recipe_execution_to_spec import (  # noqa: F401  (fixtures)
    _recipe,
    _save,
    engine,
    pages,
)
from tests.unit.recipes.test_run_step_on_segments_6069 import _three_lines
from tests.unit.recipes.test_step_rerun_on_folder import STEPS


def _reading(db, segment, text, *, level=None, run_id=None, model=None):
    from fichero_server.models import ContentRepresentation
    from fichero_server.models.knowledge import ProvenanceKind

    row = ContentRepresentation(document_id=segment.document_id, segment_id=segment.id, kind="transcription", content=text,
                                level=level, source_anchor=segment.anchor, producer_run_id=run_id, producer_model=model,
                                provenance_kind=ProvenanceKind.workflow)
    db.save(row)
    return row


def _detail(db, job_id):
    from fichero_server.execution import jobs

    return json.loads(jobs.read_job(db, job_id)["detail"])


def _two_of_three_modernised(db, pages):
    first, second, third = _three_lines(db, pages)
    written = {s.id: _reading(db, s, f"as written {i}") for i, s in enumerate((first, second, third))}
    modern = {first.id: _reading(db, first, "modern 0", level="modernised", run_id="run-m"),
              third.id: _reading(db, third, "modern 2", level="modernised", run_id="run-m")}
    return (first, second, third), written, modern


def test_the_default_reads_each_segments_current_reading(db, pages):
    from fichero_server.workflows.input_reading import choose_readings

    (first, second, third), written, _ = _two_of_three_modernised(db, pages)

    chosen = choose_readings(db, [first, second, third], None)

    assert set(chosen) == {first.id, second.id, third.id}, "every segment has a reading that counts"
    assert chosen[second.id].id == written[second.id].id
    assert {sid: r.id for sid, r in choose_readings(db, [first, second, third], "current").items()} == {
        sid: r.id for sid, r in chosen.items()}


def test_a_level_reads_that_levels_reading_and_leaves_out_a_segment_without_it(db, pages):
    from fichero_server.workflows.input_reading import choose_readings

    (first, second, third), _, modern = _two_of_three_modernised(db, pages)

    chosen = choose_readings(db, [first, second, third], "modernised")

    assert {sid: r.id for sid, r in chosen.items()} == {first.id: modern[first.id].id, third.id: modern[third.id].id}
    assert second.id not in chosen, "the line with no modernised reading was read from another reading in its place"


def test_a_run_id_reads_what_that_run_made(db, pages):
    from fichero_server.workflows.input_reading import choose_readings

    (first, second, third), _, modern = _two_of_three_modernised(db, pages)

    assert set(choose_readings(db, [first, second, third], "run-m")) == {first.id, third.id}
    assert choose_readings(db, [first, second, third], modern[first.id].id).keys() == {first.id}


def test_work_units_carry_the_chosen_text_and_name_the_reading(db, pages, tmp_path):
    from fichero_server.workflows.tools.sources import segment_work_units

    (first, second, third), _, modern = _two_of_three_modernised(db, pages)

    _, documents = segment_work_units(db, [first.id, second.id, third.id], str(tmp_path), input_reading="modernised")

    targets = [d["segment_target"] for d in documents]
    assert [t["segment_id"] for t in targets] == [first.id, third.id]
    assert [t["text"] for t in targets] == ["modern 0", "modern 2"]
    assert [t["input_reading_id"] for t in targets] == [modern[first.id].id, modern[third.id].id]


def test_a_run_whose_segments_none_have_the_reading_is_refused_in_words(db, pages, tmp_path):
    from fichero_server.workflows.selection import SelectionRefused
    from fichero_server.workflows.tools.sources import segment_work_units

    first, _, _ = _three_lines(db, pages)
    _reading(db, first, "as written")

    with pytest.raises(SelectionRefused, match="none of the 1 line have a modernised reading"):
        segment_work_units(db, [first.id], str(tmp_path), input_reading="modernised")


def test_a_reading_a_step_writes_records_the_reading_it_was_made_from(db, pages, monkeypatch):
    from fichero_server.workflows.tools import llm_base

    first, _, _ = _three_lines(db, pages)
    seen = {}
    monkeypatch.setattr("fichero_server.llm.working_lines.write_readings", lambda *a, **k: seen.update(k) or [])
    config = llm_base.LLMToolConfig(artifact_type="translation", reading_kind="translation")

    llm_base._write_segment_reading(db, {"segment_id": first.id, "level": "line", "input_reading_id": "rep-1"},
                                    "texto", None, config, first.document_id, "art-1", "run-1", "/lib")

    assert seen["derived_from"] == {first.id: "rep-1"}


def test_start_keeps_only_the_segments_with_the_reading_and_counts_the_rest(client, db, pages, tmp_path, engine):
    (first, second, third), _, _ = _two_of_three_modernised(db, pages)
    _save(client, _recipe(tmp_path, *STEPS))

    r = client.post("/api/recipes/project/start", json={"steps": ["read"], "segments": [first.id, second.id, third.id],
                                                         "input_reading": "modernised"})

    assert r.status_code == 200, r.text
    detail = _detail(db, r.json()["started"]["job_id"])
    assert {tuple(card["segment_ids"]) for card in detail["runs"]} == {(first.id, third.id)}
    assert {card["input_reading"] for card in detail["runs"]} == {"modernised"}
    assert detail["skipped_segments"] == [second.id]


def test_start_refuses_in_words_when_no_selected_segment_has_the_reading(client, db, pages, tmp_path):
    first, _, _ = _three_lines(db, pages)
    _save(client, _recipe(tmp_path, *STEPS))

    r = client.post("/api/recipes/project/start", json={"steps": ["read"], "segments": [first.id], "input_reading": "modernised"})

    assert r.status_code == 422 and "modernised reading" in r.text, r.text


def test_an_input_reading_needs_segments(client, db, pages, tmp_path):
    _save(client, _recipe(tmp_path, *STEPS))

    r = client.post("/api/recipes/project/start", json={"steps": ["read"], "documents": [pages[0].id], "input_reading": "modernised"})

    assert r.status_code == 422 and "input reading" in r.text, r.text


def test_a_run_on_selected_segments_uses_the_chosen_model(client, db, pages, tmp_path, engine):
    first, _, _ = _three_lines(db, pages)
    _save(client, _recipe(tmp_path, *STEPS))

    r = client.post("/api/recipes/project/start", json={"steps": ["read"], "segments": [first.id], "model": "omlx/some-reader"})

    assert r.status_code == 200, r.text
    [card] = _detail(db, r.json()["started"]["job_id"])["runs"]
    assert (card["provider_override"], card["model_override"]) == ("omlx", "some-reader")


def test_a_run_on_pages_is_scoped_to_them_and_uses_the_chosen_model(client, db, pages, tmp_path, engine):
    _save(client, _recipe(tmp_path, *STEPS))

    r = client.post("/api/recipes/project/start", json={"steps": ["read"], "documents": [pages[0].id], "model": "omlx/some-reader"})

    assert r.status_code == 200, r.text
    detail = _detail(db, r.json()["started"]["job_id"])
    assert detail["documents"] == [pages[0].id]
    assert {(c["provider_override"], c["model_override"]) for c in detail["runs"]} == {("omlx", "some-reader")}


def test_a_model_that_is_not_provider_slash_name_is_refused_before_any_work(client, db, pages, tmp_path):
    _save(client, _recipe(tmp_path, *STEPS))

    r = client.post("/api/recipes/project/start", json={"steps": ["read"], "documents": [pages[0].id], "model": "just-a-name"})

    assert r.status_code == 422 and "model" in r.text, r.text


def test_the_selection_and_start_params_bound_the_input_reading_and_model():
    from pydantic import ValidationError

    from fichero_server.api.routes.system.recipes import StartParams
    from fichero_server.workflows.selection import SelectionKind, WorkflowSelection

    with pytest.raises(ValidationError):
        WorkflowSelection(kind=SelectionKind.segments, ids=["a"], input_reading="x" * 201)
    with pytest.raises(ValidationError):
        StartParams(input_reading="x" * 201)
    with pytest.raises(ValidationError):
        StartParams(model="no-slash")


def test_a_level_reads_the_reading_that_counts_at_that_level_not_the_newest(db, pages):
    """A person's choice at the modernised level beats a newer machine modernised reading (`source.reading.counts-per-level`)."""
    from fichero_server.models.readings import ReadingChoice
    from fichero_server.workflows.input_reading import choose_readings

    first, _, _ = _three_lines(db, pages)
    mine = _reading(db, first, "modern by a person", level="modernised", run_id="run-person")
    _reading(db, first, "modern by a machine, newer", level="modernised", run_id="run-machine")
    db.save(ReadingChoice(document_id=first.document_id, segment_id=first.id, kind="transcription",
                          representation_id=mine.id, chosen_by="person"))

    assert choose_readings(db, [first], "modernised")[first.id].id == mine.id
