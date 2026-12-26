"""`models.card.editable` (#6588): a person's corrections to a published card, kept beside it, read by the rules, reverted."""
from __future__ import annotations

import pytest
from fichero_server.recipes import cards

CARD = "kraken:builtin/blla@bundled"


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))


def _seen(card_id=CARD):
    return next(c for c in cards.all_seed_cards() if c.id == card_id)


def test_an_edit_reaches_the_card_the_rules_read_and_the_published_card_stays(client, store):
    published = _seen()
    r = client.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {
        "languages": ["es", "pt"], "note": "My note", "memory_gb": 5, "cer_published": 0.04, "licence": "MIT"}})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["card"]["languages"] == ["es", "pt"] and body["published"]["languages"] != ["es", "pt"]
    assert body["edit"]["note"] == "My note" and body["published"]["note"] == published.note
    seen = _seen()
    assert seen.languages == frozenset({"es", "pt"}) and seen.memory_gb == 5.0 and seen.cer_published == 0.04
    assert cards.published_card(CARD).note == published.note


def test_revert_gives_back_the_published_card(client, store):
    published = _seen()
    client.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"note": "Mine"}})
    assert _seen().note == "Mine"
    r = client.delete("/api/recipes/cards/edit", params={"id": CARD})
    assert r.status_code == 200 and r.json()["edit"] == {}
    assert _seen() == published
    assert client.get("/api/recipes/cards/edit", params={"id": CARD}).json()["edit"] == {}


def test_a_bad_edit_is_refused_in_words(client, store):
    unknown = client.put("/api/recipes/cards/edit", json={"id": "kraken:nobody/none@1", "fields": {"note": "x"}})
    assert unknown.status_code == 404
    field = client.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"jobs": ["read"]}})
    assert field.status_code == 422 and "'jobs'" in field.json()["detail"]
    kind = client.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"memory_gb": "lots"}})
    assert kind.status_code == 422 and "a number" in kind.json()["detail"]
    assert cards.card_edits() == {}


def test_a_very_long_edit_is_refused_in_words(client, store):
    r = client.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"note": "x" * 5000}})
    assert r.status_code == 422 and "too long" in r.json()["detail"]
    assert cards.card_edits() == {}


def test_the_list_the_rules_read_follows_the_edit_and_the_revert(client, store):
    before = cards.all_seed_cards()
    assert cards.all_seed_cards() is before  # no edit file change: the same list
    client.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"note": "Mine"}})
    assert cards.all_seed_cards() is not before and _seen().note == "Mine"
    client.delete("/api/recipes/cards/edit", params={"id": CARD})
    assert _seen().note == next(c for c in before if c.id == CARD).note


def test_an_edit_and_a_revert_are_audited_and_undo_puts_the_corrections_back(client, store):
    first = client.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"note": "One"}}).json()
    second = client.put("/api/recipes/cards/edit", json={"id": CARD, "fields": {"memory_gb": 4}}).json()
    assert first["audit_id"] and second["audit_id"] and cards.card_edits()[CARD] == {"note": "One", "memory_gb": 4}
    assert client.post(f"/api/actions/audit/{second['audit_id']}/undo").status_code == 200
    assert cards.card_edits()[CARD] == {"note": "One"}
    reverted = client.delete("/api/recipes/cards/edit", params={"id": CARD}).json()
    assert reverted["audit_id"] and cards.card_edits() == {}
    assert client.post(f"/api/actions/audit/{reverted['audit_id']}/undo").status_code == 200
    assert cards.card_edits()[CARD] == {"note": "One"}
    assert client.post(f"/api/actions/audit/{first['audit_id']}/undo").status_code in (200, 409)
