"""`models.card.editable` (#6588): a person's corrections to a published card, kept beside it, read by the rules, reverted."""
from __future__ import annotations

import pytest
from fichero_server.recipes import cards

CARD = "kraken:builtin/blla@bundled"


@pytest.fixture
def bare():
    """The routes read the app's model store, not a project: a client with no library open."""
    from fastapi.testclient import TestClient
    from fichero_server.api.main import app

    return TestClient(app)


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))


def _seen(card_id=CARD):
    return next(c for c in cards.all_seed_cards() if c.id == card_id)


def test_an_edit_reaches_the_card_the_rules_read_and_the_published_card_stays(bare, store):
    published = _seen()
    r = bare.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {
        "languages": ["es", "pt"], "note": "My note", "memory_gb": 5, "cer_published": 0.04, "licence": "MIT"}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["card"]["languages"] == ["es", "pt"] and body["published"]["languages"] != ["es", "pt"]
    assert body["edit"]["note"] == "My note" and body["published"]["note"] == published.note
    seen = _seen()
    assert seen.languages == frozenset({"es", "pt"}) and seen.memory_gb == 5.0 and seen.cer_published == 0.04
    assert cards.published_card(CARD).note == published.note


def test_revert_gives_back_the_published_card(bare, store):
    published = _seen()
    bare.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"note": "Mine"}})
    assert _seen().note == "Mine"
    r = bare.delete("/api/recipes/cards/edit", params={"id": CARD})
    assert r.status_code == 200 and r.json()["edit"] == {}
    assert _seen() == published
    assert bare.get("/api/recipes/cards/edit", params={"id": CARD}).json()["edit"] == {}


def test_a_bad_edit_is_refused_in_words(bare, store):
    unknown = bare.put("/api/recipes/cards/edit", json={"id": "kraken:nobody/none@1", "fields": {"note": "x"}})
    assert unknown.status_code == 404
    field = bare.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"jobs": ["read"]}})
    assert field.status_code == 422 and "'jobs'" in field.json()["detail"]
    kind = bare.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"memory_gb": "lots"}})
    assert kind.status_code == 422 and "a number" in kind.json()["detail"]
    assert cards.card_edits() == {}


def test_a_very_long_edit_is_refused_in_words(bare, store):
    r = bare.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"note": "x" * 5000}})
    assert r.status_code == 422 and "too long" in r.json()["detail"]
    assert cards.card_edits() == {}


def test_the_list_the_rules_read_follows_the_edit_and_the_revert(bare, store):
    before = cards.all_seed_cards()
    assert cards.all_seed_cards() is before  # no edit file change: the same list
    bare.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"note": "Mine"}})
    assert cards.all_seed_cards() is not before and _seen().note == "Mine"
    bare.delete("/api/recipes/cards/edit", params={"id": CARD})
    assert _seen().note == next(c for c in before if c.id == CARD).note
