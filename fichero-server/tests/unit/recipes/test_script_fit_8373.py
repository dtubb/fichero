"""#8373: candidates are ranked by fit to the unit's script, and a script no card lists says so.

Through `GET /api/recipes/candidates` (the engine route the CLI, MCP and the Recipes window all read): a card whose
script is stated and does not include the asked one is refused as "doesn't read this script"; a generic vision model
with no scripts on its card is listed as unmeasured for the script, never as covering it; a script no card lists
answers with the empty-coverage message and a bake-off offer; a measured result for the script moves its card.
"""
from __future__ import annotations

import pytest

from fichero_server.recipes import bakeoff, discovery
from fichero_server.recipes.assemble import Measurement
from fichero_server.recipes.discovery import Card
from tests.unit.recipes.test_recipe_execution_to_spec import engine  # noqa: F401  (fixture)

YI = frozenset({"yi"})
READ = discovery.READER_JOBS


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))
    monkeypatch.setattr(discovery, "_harvest", lambda: {})


def _hub(name: str, scripts, **kw) -> Card:
    return Card(id=f"mlx:hf/{name}@main", pin={"hf": name, "revision": "main"}, jobs=READ,
                languages=YI, scripts=scripts, material=frozenset({"handwriting", "print"}),
                source="hugging-face", note=name, size_gb=2.0, licence="apache-2.0", **kw)


def _body(client, scripts: str) -> dict:
    r = client.get("/api/recipes/candidates", params={"scripts": scripts, "languages": "yi"})
    assert r.status_code == 200, r.text
    return r.json()


def _items(client, scripts: str) -> dict[str, dict]:
    return {c["pin"].get("hf", c["id"]): c for c in _body(client, scripts)["items"]}


def test_a_card_that_lists_only_other_scripts_is_refused_for_yiii(client, store):
    # CATMuS-like: Latin and Syriac only.
    discovery.keep_hub([_hub("acme/catmus-like", frozenset({"Latn", "Syrc"}))], YI)
    item = _items(client, "Yiii")["acme/catmus-like"]
    assert item["refused"], "a Latin/Syriac-only reader must not be offered for Yi script"
    assert "script" in item["refused"]
    assert item["rule_rank"] is None


def test_a_generic_vision_model_with_no_scripts_is_unmeasured_not_an_equal_for_yiii(client, store):
    # A vision model a cloud provider serves: no scripts on its card. It says it is unmeasured for Yi, and it is not
    # a reader that covers the script.
    discovery.keep_hub([_hub("acme/general-vlm", None)], YI)
    item = _items(client, "Yiii")["acme/general-vlm"]
    assert item["script_fit"] == "unstated"
    assert "unmeasured" in (item["measured"] or "")


def test_a_script_no_card_lists_gets_the_empty_coverage_message_and_a_bake_off_offer(client, store):
    discovery.keep_hub([_hub("acme/catmus-like", frozenset({"Latn", "Syrc"}))], YI)
    body = _body(client, "Yiii")
    assert body["coverage"] == "none"
    assert body["script_gap"] == "no reader on file reads Yi script; general vision models may: measure them on 5 pages"
    assert body["bakeoff_offer"]


def test_a_measured_result_for_the_script_changes_the_ranking_for_that_script(client, store):
    measured_card = _hub("acme/general-vlm", None)
    unmeasured = _hub("acme/other-vlm", None)
    discovery.keep_hub([measured_card, unmeasured], YI)
    # What a bake-off writes back (#8342): a CER on 5 pages with ground truth for Yi script.
    assert bakeoff.record_measurement(measured_card, Measurement("Yiii", None, 0.04, "2026-12-22", 5))
    items = _items(client, "Yiii")
    assert items["acme/general-vlm"]["script_fit"] == "measured"
    assert items["acme/general-vlm"]["rule_rank"] == 1
    assert items["acme/other-vlm"]["script_fit"] == "unstated"
    # A later search for the same language keeps the measurement.
    discovery.keep_hub([measured_card, unmeasured], YI)
    assert _items(client, "Yiii")["acme/general-vlm"]["script_fit"] == "measured"
