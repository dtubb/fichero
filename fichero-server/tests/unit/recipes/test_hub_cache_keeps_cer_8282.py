"""`ms-cache-keeps-cer` (#8282): a Hub reader's published error rate survives the kept list (`keep_hub` then
`hub_cards`), with its languages, as it was when the search found it."""
from __future__ import annotations

import pytest

from fichero_server.recipes import discovery
from fichero_server.recipes.assemble import Card


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))


def _card(cer):
    return Card(id="hf:acme/syriac-line", pin={"hf": "acme/syriac-line", "revision": "main"},
                jobs=frozenset({"read-a-line"}), scripts=None, material=frozenset(),
                languages=frozenset({"syr"}), cer_published=cer, note="syriac-line", source="hugging-face")


def test_a_two_per_cent_cer_round_trips_through_the_kept_list(store):
    discovery.keep_hub([_card(0.02)], frozenset({"syr"}))
    (back,) = discovery.hub_cards(frozenset({"syr"}), runnable_only=False)
    assert back.cer_published == 0.02
    assert back.languages == frozenset({"syr"})


def test_a_card_with_no_published_cer_comes_back_with_none(store):
    discovery.keep_hub([_card(None)], frozenset({"syr"}))
    (back,) = discovery.hub_cards(frozenset({"syr"}), runnable_only=False)
    assert back.cer_published is None
