"""record.check.one-in-ten-held-out (#6980): one in ten decisions is held out by a hash, silently."""
from __future__ import annotations

import fichero_server.api.routes.kg.entity_curation  # noqa: F401  (registers entity.merge)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.knowledge.check_set import (
    NOT_ENOUGH, PAIR_WITHIN, held_out_figure, split_check_set,
)
from fichero_server.models.knowledge import EntityType, KnowledgeEntity
from fichero_server.training.held_out import decision_draw

PERSON = ActionContext(actor="human")


def _merges(db, n):
    results = []
    for i in range(n):
        a, b = (KnowledgeEntity(canonical_name=f"n{i}{s}", entity_type=EntityType.person) for s in "ab")
        db.save(a)
        db.save(b)
        results.append(registry.invoke(
            db, "entity.merge", {"absorbing_entity_id": a.id, "absorbed_entity_ids": [b.id]}, PERSON))
    return results


def test_a_thousand_decision_ids_give_a_tenth_held_out_in_both_halves(db):
    draws = [decision_draw(db, f"d{i}") for i in range(1000)]
    held = [d for d in draws if d]
    assert 70 <= len(held) <= 130  # binomial band, 1000 at 0.1
    assert {"fit", "report"} == set(held)
    assert draws == [decision_draw(db, f"d{i}") for i in range(1000)]  # the same decision draws the same way


def test_a_trainers_set_has_no_held_out_decision_and_no_route_says_which(db):
    results = _merges(db, 60)
    parts = split_check_set(db, PAIR_WITHIN)
    held = parts["fit"] + parts["report"]
    assert held and len(parts["train"]) + len(held) == 60
    assert not {p.decision_id for p in parts["train"]} & {p.decision_id for p in held}
    assert all(decision_draw(db, p.decision_id) for p in held)
    assert "held" not in repr([r.result for r in results]).lower()


def test_under_a_hundred_held_out_shows_no_figure(db):
    _merges(db, 49)
    assert held_out_figure(db, PAIR_WITHIN) == {"kind": PAIR_WITHIN, "shown": False, "line": NOT_ENOUGH}
