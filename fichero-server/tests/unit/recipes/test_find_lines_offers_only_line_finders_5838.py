"""Find Lines offers only models that can find lines; a cloud model added by hand is not one (#5838,
`source.find.candidates-fit-the-step`)."""
from __future__ import annotations

import pytest

from fichero_server.recipes import samples
from fichero_server.recipes.assemble import Card


def _opus() -> Card:
    return Card(id="anthropic:opus@row", pin={"cloud": "anthropic", "model": "opus"},
                jobs=frozenset({"read-a-page", "correct"}), scripts=None, languages=None, material=frozenset(),
                runs_on="cloud:anthropic", open_licence=True, licence="", note="Opus (Anthropic)",
                source="installed", offered_only=True)


def test_comparing_a_model_that_cannot_find_lines_is_refused_in_words(monkeypatch):
    from fichero_server.recipes import discovery

    opus = _opus()
    monkeypatch.setattr(discovery, "known_cards", lambda *a, **k: [opus])
    monkeypatch.setattr(discovery, "discover", lambda *a, **k: ([], []))
    from fichero_server.api.routes.system import recipes as routes
    from fichero_server.recipes.assemble import Answers

    monkeypatch.setattr(routes, "_answers", lambda answers: Answers(
        purposes=("transcribe",), languages=frozenset({"es"}), scripts=frozenset({"Latn"}), materials=("handwriting",)))
    setup = {"answers": {}, "recipe": {}}

    with pytest.raises(ValueError) as refused:
        samples._cards_for(setup, {"id": "lines", "job": "find-lines"}, [opus.id])

    words = str(refused.value)
    assert "Opus (Anthropic) cannot do the step lines (find-lines)" in words
    assert "Apple Vision (print and typed pages only)" in words and "Kraken (handwriting and print)" in words
    assert "cloud vision models cannot find lines" in words


def test_the_find_lines_candidate_list_holds_only_line_finders():
    """`source.find.step-names-who-can-do-it`: the one list the Find Lines page, Find a Reader and Compare read
    (`step_candidates`) keeps a cloud reader out, even one the step already holds."""
    from fichero_server.recipes.cards import seed_cards
    from fichero_server.recipes.discovery import step_candidates

    opus = _opus()
    cards = [*seed_cards(), opus]
    listed = step_candidates(cards, "find-lines", frozenset({opus.id}))

    assert listed, "Kraken and Apple Vision are offered"
    assert opus.id not in {c.id for c in listed}
    assert all("find-lines" in c.jobs for c in listed), [c.id for c in listed if "find-lines" not in c.jobs]
    assert {c.id for c in listed} == {c.id for c in cards if "find-lines" in c.jobs}
