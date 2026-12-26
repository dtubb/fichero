"""`designer.check.script-sanity` as a recipe step (#4948): over a page's line readings it flags what drifted out of the
project's scripts, keeps the flags by line on the step's account, counts them with the penalty step 3's scoring takes, and
changes no reading."""
from __future__ import annotations

from fichero_server.models import ContentRepresentation
from fichero_server.recipes import script_sanity_step as step
from tests.unit.training.test_kraken_training_set import _page, notebook  # noqa: F401  (the fixture)


def _fake_lines(monkeypatch, pages):
    monkeypatch.setattr(step, "_page_lines", lambda db, doc_id: pages[doc_id])


def test_a_real_pages_counting_readings_are_read_and_clean_spanish_is_not_flagged(db, tmp_path, notebook, monkeypatch):  # noqa: F811
    monkeypatch.setattr(step, "_project_scripts", lambda db: ["Latn"])
    page = _page(db, tmp_path, "P1", notebook)
    before = sorted(r.content for r in db.query(ContentRepresentation, document_id=page.id))
    assert len(step._page_lines(db, page.id)) > 10
    account = step.check_pages(db, [page.id])
    assert (account["pages"], account["scripts_from"]) == (1, "project")
    assert account["share"] <= 0.05  # the teacher's own `$^e$` transcription marks may be flagged; nothing near a drift
    assert sorted(r.content for r in db.query(ContentRepresentation, document_id=page.id)) == before


def test_flags_by_line_with_the_penalty_and_the_readings_untouched(db, monkeypatch):
    monkeypatch.setattr(step, "_project_scripts", lambda db: ["Cyrl"])
    _fake_lines(monkeypatch, {"p": [("a", "Mосква город"), ("b", "чисто"), ("c", "ясно�")]})
    account = step.check_pages(db, ["p"])
    assert account["scripts"] == ["Cyrl"] and set(account["lines"]) == {"a", "c"}
    assert {f["kind"] for f in account["lines"]["a"]} == {"outside-script", "mixed-script-word"}
    assert account["counts"]["replacement"] == 1 and account["share"] > 0 and "characters flagged" in account["reason"]


def test_the_step_ends_done_and_keeps_its_account_and_timing_on_the_step(db, monkeypatch):
    monkeypatch.setattr(step, "_project_scripts", lambda db: ["Latn"])
    _fake_lines(monkeypatch, {"p": [("a", "ſeñor"), ("b", "ya")]})
    plain, allowed = {}, {"pua_sets": ["mufi"]}
    assert step.run_step(db, ["p"], "run-1", plain) == (None, "done", None)
    assert plain["script_sanity"]["counts"] == {"private-use": 1} and plain["spans"][0][2] == 1
    step.run_step(db, ["p"], "run-1", allowed)
    assert allowed["script_sanity"]["flagged_lines"] == 0


def test_scripts_found_in_the_readings_stand_in_when_the_project_names_none(db, monkeypatch):
    monkeypatch.setattr(step, "_project_scripts", lambda db: [])
    _fake_lines(monkeypatch, {"p": [("a", "Москва город"), ("b", "ясно Mосква")]})
    account = step.check_pages(db, ["p"])
    assert (account["scripts"], account["scripts_from"]) == (["Cyrl"], "found in the readings")
    assert set(account["lines"]) == {"b"}


def test_a_stopped_run_says_so(db, monkeypatch):
    _fake_lines(monkeypatch, {"p": []})
    assert step.run_step(db, ["p"], "run-1", {}, stop=lambda: True) == (None, "cancelled", "Stopped by you")


def test_the_routes_module_wires_the_counting_reading_hook_instead_of_the_engine_importing_the_api():
    import fichero_server.api.routes.system.recipe_cloud_cap  # noqa: F401
    from fichero_server.recipes import script_sanity_step

    assert script_sanity_step.COUNTING_TEXTS is not None
