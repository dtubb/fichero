"""#6819: a reader's card states the peak memory measured reading a page, and the rule that keeps a reader off a small
Mac reads it (`readers.catalogue.card-memory-is-measured`). Shipped cards, through the assemble route."""
from __future__ import annotations

import pytest

from fichero_server.recipes.cards import seed_cards

MCCATMUS = "kraken:zenodo/10.5281/zenodo.13788177@unpinned"
CATMUS_MEDIEVAL = "kraken:zenodo/10.5281/zenodo.12743230@unpinned"
PPOCR = "kraken:zenodo/10.5281/zenodo.21788410@unpinned"


@pytest.fixture(autouse=True)
def _shipped_cards_only(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))
    monkeypatch.setenv("FICHERO_LOCAL_ONLY", "1")


def _read_card(client, mac_memory_gb):
    body = {"purposes": ["transcribe"], "languages": ["cs"], "scripts": ["Latn"], "materials": ["handwriting"],
            "period": "15th century", "mac_memory_gb": mac_memory_gb}
    r = client.post("/api/recipes/assemble", json=body)
    assert r.status_code == 200, r.text
    return next(s for s in r.json()["steps"] if s["job"] == "read-a-line")["card"]


def test_readers_catalogue_card_memory_is_measured_the_cards_carry_the_peaks():
    peaks = {c.id: c.memory_gb for c in seed_cards()}
    assert (peaks[MCCATMUS], peaks[CATMUS_MEDIEVAL], peaks[PPOCR]) == (5.7, 5.7, 2.2)


def test_readers_catalogue_card_memory_is_measured_a_small_mac_is_not_offered_the_big_reader(client, with_material):
    assert _read_card(client, 32)["id"] == CATMUS_MEDIEVAL
    small = _read_card(client, 6)  # 6 GB less the 2 GB headroom: 5.7 GB does not fit
    assert small["id"] not in {MCCATMUS, CATMUS_MEDIEVAL} and small["memory_gb"] <= 4
