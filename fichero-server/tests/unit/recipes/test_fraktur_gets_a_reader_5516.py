"""#5516 (R1 live): a Fraktur (Latf) project got "no model fits read-a-line". Latin-script readers state Latn, never
Latf; a script's parent is a related script (`_PARENT`), so a reader that states the parent and lists the language fits
(`source.recipe.no-cross-script-reader`: Fraktur is Latin, not another script). Shipped cards only, through the route."""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _shipped_cards_only(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))
    monkeypatch.setenv("FICHERO_LOCAL_ONLY", "1")


@pytest.mark.parametrize("material", ["print", "handwriting"])
def test_a_fraktur_project_gets_a_reader_not_a_gap(client, with_material, material):
    body = {"purposes": ["transcribe"], "languages": ["de"], "scripts": ["Latf"], "materials": [material],
            "mac_memory_gb": 32}
    r = client.post("/api/recipes/assemble", json=body)
    assert r.status_code == 200, r.text
    read = next(s for s in r.json()["steps"] if s["job"] == "read-a-line")
    assert read.get("model"), read.get("gap")


def _read_step(client, script, material, language):
    body = {"purposes": ["transcribe"], "languages": [language], "scripts": [script], "materials": [material],
            "mac_memory_gb": 32}
    r = client.post("/api/recipes/assemble", json=body)
    assert r.status_code == 200, r.text
    return next(s for s in r.json()["steps"] if s["job"] == "read-a-line")


def test_readers_catalogue_fraktur_and_nastaliq_get_ppocr_fraktur_print(client, with_material):
    """readers.catalogue.fraktur-and-nastaliq-get-ppocr: Fraktur print starts with PP-OCRv6, whose card lists `Latf`."""
    read = _read_step(client, "Latf", "print", "de")
    assert read["card"]["id"] == "kraken:zenodo/10.5281/zenodo.21788410@unpinned", read


def test_readers_catalogue_fraktur_and_nastaliq_get_ppocr_nastaliq_is_offered_a_reader(client, with_material):
    """A nastaliq (`Aran`) page is offered PP-OCRv6, whose card lists `Aran`, not "no model fits"."""
    read = _read_step(client, "Aran", "print", "ur")
    assert read.get("model"), read.get("gap")
    assert read["card"]["id"] == "kraken:zenodo/10.5281/zenodo.21788410@unpinned", read


def test_readers_catalogue_fraktur_and_nastaliq_get_ppocr_the_card_lists_both():
    from fichero_server.recipes.cards import seed_cards

    card = next(c for c in seed_cards() if c.id == "kraken:zenodo/10.5281/zenodo.21788410@unpinned")
    assert {"Latf", "Aran"} <= card.scripts
