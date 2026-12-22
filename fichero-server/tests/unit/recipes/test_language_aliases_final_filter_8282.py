"""`ms-aliases-final` (#8282): the tags models are published under (`ott` for `ota`, `zh` for `lzh`, `syr` for `syc`)
match the project's language in the final filters as they do in the search."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from fichero_server.api.routes.system import recipes as routes
from fichero_server.recipes import assemble

PAIRS = [("ota", "ott"), ("lzh", "zh"), ("syc", "syr"), ("syr", "syc")]


def _card(card_id, languages):
    return SimpleNamespace(id=card_id, languages=frozenset(languages), rule_rank=1, other_period=False,
                           in_recipe_rules=True)


@pytest.mark.parametrize("project,published", PAIRS)
def test_a_card_published_under_the_alias_survives_the_project_filter(monkeypatch, project, published):
    monkeypatch.setattr(assemble, "_refusal", lambda *a: None)
    answers = SimpleNamespace(languages=frozenset({project}))
    cards = [_card("alias", {published}), _card("other", {"de"})]
    assert [c.id for c in routes.for_the_project(cards, "read-a-line", answers, "", None)] == ["alias"]


@pytest.mark.parametrize("project,published", PAIRS)
def test_a_card_published_under_the_alias_fits_the_project(project, published):
    assert routes._fits_project(_card("alias", {published}), frozenset({project}))
    assert not routes._fits_project(_card("other", {"de"}), frozenset({project}))
