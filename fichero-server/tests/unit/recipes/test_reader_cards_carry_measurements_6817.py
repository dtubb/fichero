"""#6817: a reader card carries, per script and material, the error measured on the test corpus (with the date and
the pages); the rules rank on it before the card's published average, Set Up gives it as the reason, and a best
reader worse than 30% is called not usable with the train path first
(`readers.catalogue.measured-per-script`, `readers.catalogue.not-usable-is-said`). Shipped cards, through the route."""
from __future__ import annotations

import dataclasses

import pytest

from fichero_server.recipes import assemble
from fichero_server.recipes.cards import seed_cards

PPOCR = "kraken:zenodo/10.5281/zenodo.21788410@unpinned"


@pytest.fixture(autouse=True)
def _shipped_cards_only(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))
    monkeypatch.setenv("FICHERO_LOCAL_ONLY", "1")


def _read_step(client, script, material, language):
    body = {"purposes": ["transcribe"], "languages": [language], "scripts": [script], "materials": [material],
            "mac_memory_gb": 32}
    r = client.post("/api/recipes/assemble", json=body)
    assert r.status_code == 200, r.text
    return next(s for s in r.json()["steps"] if s["job"] == "read-a-line")


def test_readers_catalogue_measured_per_script_the_reason_is_the_measurement(client, with_material):
    step = _read_step(client, "Latf", "print", "de")
    assert step["card"]["id"] == PPOCR
    assert "measured 1.6% on Latin (Fraktur variant) print (3 pages, 2026-11-19)" in step["reasons"]
    assert not any(r.startswith("CER ") and "as published" in r for r in step["reasons"])


def test_readers_catalogue_measured_per_script_ranks_before_the_published_average():
    ppocr = next(c for c in seed_cards() if c.id == PPOCR)
    a = assemble.Answers(scripts=frozenset({"Latf"}), languages=frozenset({"de"}))
    # A published 0.1% does not outrank a measured 24% against a measured 1.6%.
    bad = dataclasses.replace(ppocr, id="kraken:test/y@1", cer_published=0.001,
                              measured=(assemble.Measurement("Latf", "print", 0.24, "2026-11-19", 3),))
    assert assemble._rank_key(ppocr, "print", a) < assemble._rank_key(bad, "print", a)


def test_readers_catalogue_not_usable_is_said_over_the_bar(client, with_material):
    step = _read_step(client, "Armn", "handwriting", "hy")
    assert step["card"]["id"] == PPOCR
    assert step["train_first"] == ("no reader reads this yet: 82% on Armenian; correct some pages and train")
    assert step["reasons"][0] == step["train_first"]


def test_readers_catalogue_not_usable_is_not_said_under_the_bar(client, with_material):
    step = _read_step(client, "Latf", "print", "de")
    assert step.get("train_first") is None
