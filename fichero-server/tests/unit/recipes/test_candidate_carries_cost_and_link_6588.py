"""`models.cards.richer-and-more` (#6588): a candidate carries what its card states of its cost and its own page.

Spec: docs/contributor_manual/specs/ui/models-and-compute-window.md. Through the route with the shipped cards."""
from __future__ import annotations

from fichero_server.recipes.cards import all_seed_cards
from tests.unit.recipes.test_installed_model_first_to_spec import mac  # noqa: F401,F811  (fixture)


def test_a_candidate_states_its_cards_cost_and_source_url(client, mac):  # noqa: F811
    r = client.get("/api/recipes/candidates", params={"job": "read-a-line", "scripts": "Latn", "languages": "es"})
    assert r.status_code == 200, r.text
    cards = {c.id: c for c in all_seed_cards()}
    seen = [i for i in r.json()["items"] if i["id"] in cards]
    assert seen
    for item in seen:
        assert item["cost"] == cards[item["id"]].cost and item["cost"], item["id"]
        assert item["source_url"] == cards[item["id"]].source_url and item["source_url"], item["id"]
