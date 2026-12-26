"""`source.try.test-on-your-material`, piece 3e (#2116): the job refuses before any call, reads with each cloud candidate, keeps
the measurement and says which models were skipped and why. The page reader is injected: nothing here reaches the network."""
from __future__ import annotations

import pytest

from fichero_server.recipes import material_job, material_measurements
from fichero_server.recipes.assemble import Answers, Card
from fichero_server.recipes.material_job import MaterialTestRequest, prepare, run_prepared
from fichero_server.recipes.material_test import NotTestable, Reading

A = Answers(purposes=("transcribe",), languages=frozenset({"ru"}), scripts=frozenset({"Cyrl"}), materials=("print",),
            material="print", cloud_allowed=True)


def _cloud(model, cost=0.01, **kw):
    return Card(id=f"or:{model}", pin={"cloud": "openrouter", "model": model}, jobs=frozenset({"read-a-page"}), scripts=None,
                languages=None, material=frozenset({"print"}), runs_on="cloud:openrouter", cost_per_page=cost, **kw)


PAGE = {"photo": "p.png", "frame": None, "lines": [{"text": "привет мир"}, {"text": "добрый день"}]}


@pytest.fixture(autouse=True)
def pages(monkeypatch):
    from fichero_server.training import evaluation
    monkeypatch.setattr(evaluation, "reference_page", lambda db, pid, checked: (PAGE, None) if pid == "p1" else (None, "no pass"))


def test_a_page_with_no_corrected_reading_is_refused_before_anything_is_planned(tmp_path):
    with pytest.raises(NotTestable, match="no corrected reading"):
        prepare(None, tmp_path, A, [_cloud("qwen/a")], MaterialTestRequest(pages=["p9"], cap_usd=1))


def test_a_run_without_a_cap_is_refused(tmp_path):
    with pytest.raises(NotTestable):
        prepare(None, tmp_path, A, [_cloud("qwen/a")], MaterialTestRequest(pages=["p1"]))


def test_each_candidate_is_read_scored_and_kept_as_its_measurement(tmp_path):
    req = MaterialTestRequest(pages=["p1"], top_n=2, cap_usd=1)
    prepared = prepare(None, tmp_path, A, [_cloud("qwen/good"), _cloud("qwen/bad")], req)

    def read(card, page_id):
        return Reading(lines=["привет мир", "добрый день"] if card.id.endswith("good") else ["privet", "x"], cost_usd=0.01, seconds=2.0)

    out = run_prepared(None, tmp_path, prepared, req, read=read, date="2026-12-24")
    assert [r["card"] for r in out["results"]] == ["or:qwen/good", "or:qwen/bad"] and out["results"][0]["cer"] == 0
    kept = material_measurements.overlay([_cloud("qwen/good")], tmp_path, A, "print")
    assert kept[0].measured


def _no_reader(card, page_id):
    raise material_job.ReaderFailed("it has no reader here yet")


def test_a_card_with_no_cloud_reader_is_skipped_with_the_reason_not_dropped(tmp_path):
    req = MaterialTestRequest(pages=["p1"], top_n=1, cap_usd=1)
    prepared = prepare(None, tmp_path, A, [_cloud("qwen/a")], req)
    out = run_prepared(None, tmp_path, prepared, req, read=_no_reader)
    assert out["results"] == [] and "no reader here yet" in out["skipped"][0]["why"]


def test_the_route_refuses_in_words_before_any_call(client, db, monkeypatch, tmp_path):
    r = client.post("/api/recipes/project/material-tests", json={"pages": ["nope"], "cap_usd": 1})
    assert r.status_code == 422 and r.json()["detail"]


def test_the_routes_module_wires_the_job_hook_instead_of_the_engine_importing_the_api():
    import fichero_server.api.routes.system.recipe_cloud_cap  # noqa: F401

    assert material_job.LOADER is not None

def test_an_accepted_unpriced_model_goes_through_the_one_accept_action_only_once_the_plan_passed(tmp_path, monkeypatch):
    from fichero_server.recipes import material_test

    monkeypatch.setattr(material_job.jobs, "enqueue", lambda *a, **k: "job1")
    monkeypatch.setattr(material_job, "register_job_kinds", lambda: None)
    unpriced = _cloud("hf-org/model", cost=0.0)
    seen = []
    req = MaterialTestRequest(pages=["p1"], top_n=1, cap_usd=1, accept_unpriced=[unpriced.id])
    material_job.start(None, tmp_path, A, [unpriced], req, started_by="t", accept=lambda p, m: seen.append((p, m)))
    assert seen == [("openrouter", "hf-org/model")]
    seen.clear()
    with pytest.raises(NotTestable):
        material_job.start(None, tmp_path, A, [unpriced], MaterialTestRequest(pages=["p9"], top_n=1, cap_usd=1, accept_unpriced=[unpriced.id]),
                           started_by="t", accept=lambda p, m: seen.append((p, m)))
    assert seen == [], "a refused run accepts nothing"
    assert material_test  # the refusal for an unaccepted one is test_material_test_plan's


def test_accept_all_unpriced_accepts_only_the_unpriced_candidates_and_a_run_without_it_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(material_job.jobs, "enqueue", lambda *a, **k: "job1")
    monkeypatch.setattr(material_job, "register_job_kinds", lambda: None)
    unpriced, priced = _cloud("hf-org/model", cost=0.0), _cloud("vendor/cheap")
    with pytest.raises(NotTestable, match="no listed price"):
        material_job.start(None, tmp_path, A, [unpriced], MaterialTestRequest(pages=["p1"], top_n=1, cap_usd=1), started_by="t")
    seen = []
    req = MaterialTestRequest(pages=["p1"], top_n=2, cap_usd=1, accept_all_unpriced=True)
    material_job.start(None, tmp_path, A, [unpriced, priced], req, started_by="t", accept=lambda p, m: seen.append(m))
    assert seen == ["hf-org/model"]
