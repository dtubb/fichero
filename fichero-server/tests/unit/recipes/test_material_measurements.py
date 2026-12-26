"""`source.try.test-on-your-material`, piece 3c (#2116): a run's result is kept as the model's measurement for the project's
language and script, outranks the coverage band, a newer run replaces the older, and `GET /api/recipes/candidates` serves it."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path


from fichero_server.recipes import material_measurements as mm
from fichero_server.recipes.assemble import Answers, Card, _choose
from fichero_server.recipes.material_test import Result

A = Answers(purposes=("transcribe",), languages=frozenset({"ru"}), scripts=frozenset({"Cyrl"}), materials=("print",),
            material="print", cloud_allowed=True)
CARD = Card(id="m", pin={"hf": "org/m"}, jobs=frozenset({"read-a-page"}), scripts=None, languages=None, material=frozenset({"print"}))


def _result(card_id, score, cer=None, **kw):
    return Result(card_id, score if cer is None else cer, kw.get("penalty", 0.0), kw.get("reason", ""), score, 3, 0.02, 4.5, "corrected")


def test_a_run_is_kept_and_overlaid_as_the_measurement_on_the_projects_pages(tmp_path):
    mm.record(tmp_path, [_result("m", 0.07, cer=0.05, penalty=0.02, reason="2 characters flagged")], A, "print", "2026-12-24")
    (card,) = mm.overlay([CARD], tmp_path, A, "print")
    assert card.cer_measured_here == 0.07 and card.measured[0].script == "Cyrl" and card.measured[0].pages == 3
    row = mm.measurement_for(tmp_path, "m", A, "print")
    assert (row["cer"], row["penalty_reason"], row["cost_per_page"], row["seconds_per_page"]) == (0.05, "2 characters flagged", 0.02, 4.5)


def test_another_language_script_or_material_does_not_apply_and_a_newer_run_replaces_the_older(tmp_path):
    mm.record(tmp_path, [_result("m", 0.3)], A, "print", "2026-12-01")
    mm.record(tmp_path, [_result("m", 0.1)], A, "print", "2026-12-24")
    assert mm.measurement_for(tmp_path, "m", A, "print")["score"] == 0.1 and len(mm._read(tmp_path)) == 1
    assert mm.measurement_for(tmp_path, "m", replace(A, languages=frozenset({"uk"})), "print") is None
    assert mm.measurement_for(tmp_path, "m", replace(A, scripts=frozenset({"Grek"})), "print") is None
    assert mm.measurement_for(tmp_path, "m", A, "handwriting") is None
    assert mm.measurement_for(None, "m", A, "print") is None
    assert mm.overlay([CARD], tmp_path, replace(A, languages=frozenset({"uk"})), "print") == [CARD]


def test_a_measurement_outranks_a_better_coverage_band(tmp_path):
    covered = replace(CARD, id="covered", coverage="covered", coverage_source="loove")
    poor = replace(CARD, id="poor", coverage="poor", coverage_source="loove")
    mm.record(tmp_path, [_result("poor", 0.04)], A, "print", "2026-12-24")
    cards = mm.overlay([covered, poor], tmp_path, A, "print")
    assert _choose("read-a-page", cards, A).card.id == "poor"


def test_the_candidates_route_serves_the_measurement_with_its_cost_and_seconds(client, db, monkeypatch, tmp_path):
    from fichero_server.recipes import discovery
    from tests.unit.recipes.test_recipe_execution_to_spec import pages, engine  # noqa: F401

    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))
    monkeypatch.setattr(discovery, "_harvest", lambda: {})
    card = Card(id="mlx:hf/acme/hands@main", pin={"hf": "acme/hands", "revision": "main"}, jobs=discovery.READER_JOBS,
                languages=frozenset({"ru"}), scripts=None, material=frozenset({"print"}), source="hugging-face", note="acme/hands", size_gb=2.0)
    discovery.keep_hub([card], frozenset({"ru"}))
    mm.record(Path(db.path).parent, [_result(card.id, 0.08, cer=0.06, penalty=0.02, reason="1 character flagged")], A, "print", "2026-12-24")
    r = client.get("/api/recipes/candidates", params={"scripts": "Cyrl", "languages": "ru", "material": "print"})
    assert r.status_code == 200, r.text
    item = next(c for c in r.json()["items"] if c["id"] == card.id)
    m = item["measurement"]
    assert (m["score"], m["cer"], m["penalty_reason"], m["cost_per_page"], m["seconds_per_page"], m["pages"]) == (0.08, 0.06, "1 character flagged", 0.02, 4.5, 3)
    assert item["cer_measured_here"] == 0.08 and "0.08" not in item["measured"] and "8.0%" in item["measured"]
    other = client.get("/api/recipes/candidates", params={"scripts": "Cyrl", "languages": "ru", "material": "handwriting"}).json()["items"]
    assert next(c for c in other if c["id"] == card.id)["measurement"] is None
