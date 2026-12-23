"""`training-window.trend.from-kept-evaluations` (#7713): a step's trend is its kept evaluations in time order, each with
its model, date, pages and range, and the switches of the step's model; an evaluation on a different held-out set starts a
new line and says so. Through the route, over cards written the way an evaluation writes them."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_server.recipes.cards import kraken_reader_for
from fichero_server.recipes.project import write_project_setup
from fichero_server.training.evaluation import record_on_card
from fichero_server.workflows.transcription_accuracy import DEFAULT_POLICY_NAME as POLICY
from tests.unit.training.test_trained_model_cycle import NEW, RECIPE, _ctx, _evaluated, _project, cycle

OLD = kraken_reader_for(RECIPE["steps"][0]["model"])
READS_NEW = {**RECIPE, "steps": [{**RECIPE["steps"][0], "model": {"trained": NEW}}]}


@pytest.fixture(autouse=True)
def homes(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_KRAKEN_DATA_DIR", str(tmp_path / "kraken-data"))


def _kept(model: str, at: str, cer: float, pages: list[str], *, measured: bool = True, per_page: list | None = None) -> None:
    record_on_card(model, "kraken", {"job_id": f"job-{at}", "measured_at": at, "pages": pages, "measured": measured,
                                     "scores": {POLICY: {"cer": cer}}, "per_page": per_page or [], "lines": 40})


def _trend(client, step: str = "read"):
    return client.get(f"/api/training/steps/{step}/trend")


def _pages(n: int, prefix: str = "p") -> list[str]:
    return [f"{prefix}{i}" for i in range(n)]


def test_a_changed_held_out_set_starts_a_new_line(client, db):
    write_project_setup(Path(db.path).parent, {"purposes": ["transcribe"]}, READS_NEW)
    _kept(NEW, "2026-12-01T10:00:00+00:00", 0.09, _pages(20))
    _kept(NEW, "2026-12-03T10:00:00+00:00", 0.07, list(reversed(_pages(20))))  # the same pages, in another order
    _kept(NEW, "2026-12-05T10:00:00+00:00", 0.06, _pages(12, "q"))  # other pages
    r = _trend(client)
    assert r.status_code == 200, r.text
    trend = r.json()
    first, second = trend["lines"]
    assert [p["error_per_step"] for p in first["points"]] == [0.09, 0.07] and first["new_because"] is None
    assert [p["error_per_step"] for p in second["points"]] == [0.06] and "different held-out set" in second["new_because"]
    assert first["held_out_set"] != second["held_out_set"] and trend["points"] == 3
    assert all(p["model"] == NEW and p["pages"] in (20, 12) and p["at"] for ln in trend["lines"] for p in ln["points"])


def test_a_point_without_a_measure_is_not_drawn_and_a_range_needs_pages(client, db):
    write_project_setup(Path(db.path).parent, {"purposes": ["transcribe"]}, READS_NEW)
    _kept(NEW, "2026-12-01T10:00:00+00:00", 0.09, _pages(20), measured=False)
    _kept(NEW, "2026-12-02T10:00:00+00:00", 0.08, _pages(20))
    per_page = [{"read": True, "scores": {POLICY: {"cer": 0.1 if i % 3 else 0.05, "reference_chars": 100,
                                                    "distance": 10 if i % 3 else 5}}} for i in range(18)]
    _kept(NEW, "2026-12-03T10:00:00+00:00", 0.07, _pages(20), per_page=per_page)
    points = _trend(client).json()["lines"][0]["points"]
    assert [p["error_per_step"] for p in points] == [0.08, 0.07]
    assert points[0]["range"] is None and len(points[1]["range"]) == 2 and points[1]["range"][0] < 0.07 < points[1]["range"][1]


def test_the_trend_follows_the_step_across_a_switch_and_marks_it(client, db):
    library = _project(db)
    _kept(OLD, "2026-12-01T10:00:00+00:00", 0.08, _pages(20))
    _evaluated(db, 0.05, 0.08)
    cycle.take_offer(db, step_id="read", model=NEW, ctx=_ctx(library))
    _kept(NEW, "2026-12-09T10:00:00+00:00", 0.05, _pages(20))
    trend = _trend(client).json()
    [line] = trend["lines"]  # both models were measured on the same pages: one line
    assert [p["model"] for p in line["points"]] == [OLD, NEW]
    [switch] = trend["switches"]
    assert switch["kind"] == "switch" and switch["to"] == {"trained": NEW} and (switch["from_cer"], switch["to_cer"]) == (0.08, 0.05)


def test_a_step_that_is_not_in_the_recipe_is_not_found(client, db):
    _project(db)
    assert _trend(client, "nope").status_code == 404
