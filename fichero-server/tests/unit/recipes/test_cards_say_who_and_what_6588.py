"""`models.cards.say-who-and-what` (#6588; owner 2026-12-13: "the Inspector doesn't tell us much about them, where it comes
from, who made it"): each candidate carries its card's cost, who made or published it (only as its pin states it), the
years and the material it was trained for. Through `GET /api/recipes/candidates`; only the kept Hub list is seeded."""
from __future__ import annotations

import pytest

from fichero_server.recipes import discovery
from fichero_server.recipes.discovery import Card, made_by, period_words
from tests.unit.recipes.test_recipe_execution_to_spec import engine  # noqa: F401  (fixture)

DE = frozenset({"de"})


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))
    monkeypatch.setattr(discovery, "_harvest", lambda: {})


def _card(**pin) -> Card:
    return Card(id="x:card@1", pin=pin, jobs=discovery.READER_JOBS, languages=DE, scripts=None,
                material=frozenset({"handwriting"}), source="hugging-face", note="A reader")


def test_who_made_it_comes_only_from_what_its_pin_states():
    assert made_by(_card(hf="wjbmattingly/comma-qwen")) == "wjbmattingly on Hugging Face"
    assert made_by(_card(kraken="blla")) == "Benjamin Kiessling and contributors"
    assert made_by(_card(cloud="openrouter", model="qwen/qwen-vl")) == "OpenRouter"
    assert made_by(_card(zenodo="10.5281/zenodo.13788177")) is None


def test_the_period_reads_as_years():
    assert period_words(Card(id="a", pin={}, jobs=frozenset(), scripts=None, languages=None, material=frozenset(),
                             period=(1500, 1700))) == "1500–1700"
    assert period_words(_card()) is None


def test_the_route_carries_the_cards_facts(client, store):
    card = Card(id="mlx:hf/acme/hands@main", pin={"hf": "acme/hands", "revision": "main"}, jobs=discovery.READER_JOBS,
                languages=DE, scripts=None, material=frozenset({"handwriting", "print"}), source="hugging-face",
                note="acme/hands", size_gb=2.0)
    discovery.keep_hub([card], DE)
    r = client.get("/api/recipes/candidates", params={"scripts": "Latf", "languages": "de"})
    assert r.status_code == 200, r.text
    item = next(c for c in r.json()["items"] if c["pin"].get("hf") == "acme/hands")
    assert item["made_by"] == "acme on Hugging Face"
    assert item["material"] == ["handwriting", "print"]
    assert item["period"] is None  # a found card states no period; the seed cards do (test_the_period_reads_as_years)
    assert item["cost"] == ""
