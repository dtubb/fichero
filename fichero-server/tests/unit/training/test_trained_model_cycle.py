"""Step 1.4 (#5240, #4947, #5337, #5941): the trained model comes back as a card carrying its score and its base's
(error per step with its range), landing changes no default, a model past the noise band is offered as a new card with
the A/B table, the recipe version bumps only when the person takes it, and the stage page's cycle is six facts from one
answer. Nothing is trained, run or sent."""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pytest

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.recipes.project import read_project_setup, write_noise_band, write_project_setup
from fichero_server.training.landing import land_trained_reader

class _LateModule:
    """A module the step builds, read on first use, so a base without it fails by assertion."""

    def __init__(self, name: str) -> None:
        self._name = name

    def __getattr__(self, attr: str):
        try:
            module = importlib.import_module(self._name)
        except ImportError as exc:
            raise AssertionError(f"{self._name} does not exist yet: {exc}") from exc
        return getattr(module, attr)


cycle = _LateModule("fichero_server.training.cycle")

BASE = "kraken-mccatmus"
RECIPE = {"version": 1, "steps": [{"id": "read", "job": "read-a-line", "model": {"zenodo": "10.5281/zenodo.13788177"}}]}


@pytest.fixture(autouse=True)
def homes(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_KRAKEN_DATA_DIR", str(tmp_path / "kraken-data"))


def _land(tmp_path: Path, *, job: str = "job-aaaaaaaaaaaa") -> tuple[str, Path]:
    package = tmp_path / "proj.fichero"
    package.mkdir(exist_ok=True)
    out = tmp_path / f"out-{job}"
    out.mkdir()
    (out / "m_best.safetensors").write_bytes(b"weights")
    model = land_trained_reader(out, job_id=job, model_name="m", card={"base": BASE, "teacher": "t", "target": "this-mac"},
                                project=package)
    return model, package


def _entry(cer: float, pages: int = 20) -> dict:
    return {"job_id": "e", "pages": [f"p{i}" for i in range(pages)], "scores": {"diplomatic": {"cer": cer}}}


def test_a_landed_card_carries_its_score_and_its_bases(tmp_path):
    model, package = _land(tmp_path)
    score = cycle.score_landed(model, "kraken", _entry(0.05), base=BASE, base_entry=_entry(0.08), band=0.01,
                               policy="diplomatic", record=cycle.card_recorder(package))
    assert score["error_per_step"] == 0.05 and score["range"] == [0.04, 0.06]
    assert score["base"] == {"model": BASE, "error_per_step": 0.08, "range": [0.07, 0.09]}
    from fichero_server.training.project_models import kraken_record

    assert json.loads(kraken_record(package, model).read_text())["trained"]["score"] == score


def test_landing_changes_no_default(tmp_path):
    package = tmp_path / "proj.fichero"
    package.mkdir()
    write_project_setup(package, {"purposes": ["transcribe"]}, dict(RECIPE))
    before = (package / "recipe" / "recipe.yaml").read_bytes()
    model, _ = _land(tmp_path)
    cycle.score_landed(model, "kraken", _entry(0.05), base=BASE, base_entry=_entry(0.08), band=0.01,
                       policy="diplomatic", record=cycle.card_recorder(package))
    assert (package / "recipe" / "recipe.yaml").read_bytes() == before


def _offer(package: Path, trained_cer: float, current_cer: float):
    return cycle.offer_for_step(package, step_id="read", trained={"model": "kraken-trained-new", "cer": trained_cer},
                                current={"model": BASE, "cer": current_cer}, pages=20, band=0.01)


def test_a_model_past_the_band_is_offered_with_the_table_and_the_version_waits(tmp_path):
    package = tmp_path / "p"
    write_project_setup(package, {"purposes": ["transcribe"]}, dict(RECIPE))
    offer = _offer(package, 0.05, 0.08)
    assert offer["table"] == [{"model": BASE, "role": "current", "error_per_step": 0.08},
                              {"model": "kraken-trained-new", "role": "trained", "error_per_step": 0.05}]
    assert "better by 3.0 points" in offer["words"]
    recipe = read_project_setup(package)["recipe"]
    assert recipe["version"] == 1 and recipe["steps"][0]["model"] == RECIPE["steps"][0]["model"]
    assert cycle.pending_offers(package) == [offer]


def test_a_model_inside_the_band_or_worse_is_not_offered(tmp_path):
    package = tmp_path / "p"
    write_project_setup(package, {"purposes": ["transcribe"]}, dict(RECIPE))
    assert _offer(package, 0.075, 0.08) is None
    assert _offer(package, 0.09, 0.08) is None
    assert cycle.pending_offers(package) == []


def _ctx(library):
    from fichero_server.actions.registry import ActionContext

    return ActionContext(actor="person", library_path=str(library), is_bootstrap=True)


def test_taking_the_offer_sets_the_card_and_bumps_the_version_once(db):
    library = Path(db.path).parent
    write_project_setup(library, {"purposes": ["transcribe"]}, dict(RECIPE))
    write_noise_band(library, 0.01, pages=20, model=BASE)
    _offer(library, 0.05, 0.08)
    taken = cycle.take_offer(db, step_id="read", model="kraken-trained-new", ctx=_ctx(library))
    assert taken["version"] == 2
    recipe = read_project_setup(library)["recipe"]
    assert recipe["version"] == 2 and recipe["steps"][0]["model"] == {"trained": "kraken-trained-new"}
    assert cycle.pending_offers(library) == []
    with pytest.raises(cycle.NoSuchOffer):
        cycle.take_offer(db, step_id="read", model="kraken-trained-new", ctx=_ctx(library))
    assert read_project_setup(library)["recipe"]["version"] == 2


def test_the_cycle_is_six_facts_from_one_answer():
    node = {"id": "kraken-trained-new", "teacher": "gemini", "training_set": {"pages": 8, "lines": 210},
            "trained_where": "this-mac", "cost_usd": 0.0,
            "scores": None, "score": {"error_per_step": 0.05, "range": [0.04, 0.06]}}
    facts = cycle.cycle_facts(node, offer={"model": "kraken-trained-new"})
    assert list(facts) == ["teacher", "set", "place", "cost", "score", "switch"]
    assert facts["teacher"] == "gemini" and facts["place"] == "this-mac" and facts["cost"] == 0.0
    assert facts["switch"] == "offered"
    assert cycle.cycle_facts({**node, "cost_usd": None}, offer=None)["cost"] is None  # never invented
    assert cycle.cycle_facts(node, offer=None)["switch"] == "not offered"


def test_the_models_node_carries_the_card_score_for_the_cycle(tmp_path):
    from fichero_server.training.model_nodes import _node

    card = {"score": {"error_per_step": 0.05}, "cost_usd": 0.4}
    node = _node("m", "kraken", card, size_bytes=None, runs_on=[], evaluations=[])
    assert node["score"] == {"error_per_step": 0.05} and node["cost_usd"] == 0.4
