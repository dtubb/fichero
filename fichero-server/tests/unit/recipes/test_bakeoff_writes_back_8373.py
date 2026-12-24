"""#8373: a bake-off's measured result is kept on the reader's Hub card for each script the bake-off ran for.

The evaluation job scores every candidate on the project's pages; `bakeoff.write_back` takes those scores after the job
and keeps each measured reader's CER per script and material on its card (`record_measurement`), so the next search
for that script ranks the card by its measurement. A candidate the job did not measure keeps nothing, and a record kept
before scripts were recorded keeps nothing (no script to file the result under).
"""
from __future__ import annotations

import pytest

from fichero_server.recipes import bakeoff, discovery
from fichero_server.recipes.discovery import Card
from fichero_server.workflows.transcription_accuracy import DEFAULT_POLICY_NAME
from tests.unit.recipes.test_recipe_execution_to_spec import engine  # noqa: F401  (fixture)

YI = frozenset({"yi"})
READ = discovery.READER_JOBS
DATE = "2026-12-24"


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))
    monkeypatch.setattr(discovery, "_harvest", lambda: {})


@pytest.fixture
def library(tmp_path):
    return tmp_path / "library.fichero"


def _hub(name: str) -> Card:
    return Card(id=f"mlx:hf/{name}@main", pin={"hf": name, "revision": "main"}, jobs=READ, languages=YI,
                scripts=None, material=frozenset({"print"}), source="hugging-face", note=name, size_gb=2.0,
                licence="apache-2.0")


def _record(job_id: str, card: Card, scripts: list[str] | None) -> dict:
    rec = {"id": job_id, "job_id": job_id, "step": bakeoff.STEP, "started_at": "2026-12-24T09:00:00",
           "material": "print", "volume": 10, "pages": [], "left_out": [], "lines": 0,
           "candidates": [{"card": card.id, "model": card.pin["hf"], "reader": "mlx", "not_scored": None,
                           "pin": card.pin, "runs_on": card.runs_on, "name": card.note}]}
    if scripts is not None:
        rec["scripts"] = scripts
    return rec


def _scored(model: str, cer: float, pages: int = 5, measured: bool = True) -> dict:
    return {"model": model, "reader": "mlx", "measured": measured, "pages_read": pages,
            "scores": {DEFAULT_POLICY_NAME: {"cer": cer if measured else None}}}


def _measured_rows(repo: str) -> list[dict]:
    return discovery.cached_hub()[repo].get("measured") or []


def test_a_measured_candidate_is_kept_on_its_card_for_each_script_the_bakeoff_ran_for(store, library):
    card = _hub("acme/general-vlm")
    discovery.keep_hub([card], YI)
    bakeoff.write_record(library, _record("job-1", card, ["Mong", "Yiii"]))

    kept = bakeoff.write_back(library, "job-1", [_scored("acme/general-vlm", 0.04)], date=DATE)

    assert kept == 2
    rows = sorted(_measured_rows("acme/general-vlm"), key=lambda m: m["script"])
    assert [(m["script"], m["material"], m["cer"], m["date"], m["pages"]) for m in rows] == [
        ("Mong", "print", 0.04, DATE, 5), ("Yiii", "print", 0.04, DATE, 5)]


def test_a_second_bakeoff_replaces_the_measurement_for_the_same_script(store, library):
    card = _hub("acme/general-vlm")
    discovery.keep_hub([card], YI)
    bakeoff.write_record(library, _record("job-1", card, ["Yiii"]))
    bakeoff.write_back(library, "job-1", [_scored("acme/general-vlm", 0.04)], date=DATE)
    bakeoff.write_record(library, _record("job-2", card, ["Yiii"]))

    bakeoff.write_back(library, "job-2", [_scored("acme/general-vlm", 0.11, pages=7)], date="2026-12-25")

    assert _measured_rows("acme/general-vlm") == [
        {"script": "Yiii", "material": "print", "cer": 0.11, "date": "2026-12-25", "pages": 7}]


def test_a_candidate_the_job_did_not_measure_keeps_nothing(store, library):
    card = _hub("acme/general-vlm")
    discovery.keep_hub([card], YI)
    bakeoff.write_record(library, _record("job-1", card, ["Yiii"]))

    assert bakeoff.write_back(library, "job-1", [_scored("acme/general-vlm", 0.0, measured=False)], date=DATE) == 0
    assert _measured_rows("acme/general-vlm") == []


def test_a_record_without_scripts_keeps_nothing(store, library):
    # A bake-off kept before scripts were recorded has no script to file its result under.
    card = _hub("acme/general-vlm")
    discovery.keep_hub([card], YI)
    bakeoff.write_record(library, _record("job-1", card, None))

    assert bakeoff.write_back(library, "job-1", [_scored("acme/general-vlm", 0.04)], date=DATE) == 0
    assert _measured_rows("acme/general-vlm") == []


def test_a_job_that_is_not_a_bakeoff_keeps_nothing(store, library):
    card = _hub("acme/general-vlm")
    discovery.keep_hub([card], YI)

    assert bakeoff.write_back(library, "no-such-job", [_scored("acme/general-vlm", 0.04)], date=DATE) == 0
