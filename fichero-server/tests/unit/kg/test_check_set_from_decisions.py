"""record.check.is-read-from-decisions (#6979): the check set is read from the states and audit rows a person's actions
leave. Every row below is made through the registered actions, never written directly."""
from __future__ import annotations

import pytest

import fichero_server.api.routes.kg.entity_curation  # noqa: F401  (registers entity.merge, entity.split)
import fichero_server.api.routes.kg.review  # noqa: F401  (registers review.*)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.knowledge.check_set import PAIR_ACROSS, PAIR_WITHIN, check_set
from fichero_server.models import Document
from fichero_server.models.knowledge import EntityType, KnowledgeEntity

PERSON = ActionContext(actor="human")
MACHINE = ActionContext(actor="workflow")


def _archive(db, name):
    root = Document(name=name)
    page = Document(name=f"{name} p1", parent_id=root.id)
    db.save(root)
    db.save(page)
    return page.id


def _entity(db, name, page_id=None):
    entity = KnowledgeEntity(canonical_name=name, entity_type=EntityType.person,
                             source_document_ids=[page_id] if page_id else [])
    db.save(entity)
    return entity.id


def _queue(db, left, right):
    return registry.invoke(db, "review.queue", {"survivor_entity_id": left, "candidate_entity_id": right}, PERSON)


def _pair_id(db, left, right):
    return _queue(db, left, right).result["id"]


def _merge(db, keep, absorb, ctx=PERSON):
    return registry.invoke(db, "entity.merge", {"absorbing_entity_id": keep, "absorbed_entity_ids": [absorb]}, ctx)


def test_six_decisions_give_six_pair_rows_with_their_truth(db):
    a, b = _archive(db, "Archive A"), _archive(db, "Archive B")
    ids = {n: _entity(db, n, a) for n in "m1a m1b m2a m2b m3a m3b s1a s1b r1a r1b".split()}
    x1, x2 = _entity(db, "Joan", a), _entity(db, "Juan", b)
    for n in (1, 2, 3):
        _merge(db, ids[f"m{n}a"], ids[f"m{n}b"])
    registry.invoke(db, "entity.split", {"primary_entity_id": ids["s1a"], "split_off_entity_ids": [ids["s1b"]]}, PERSON)
    registry.invoke(db, "review.reject", {"pair_id": _pair_id(db, ids["r1a"], ids["r1b"])}, PERSON)
    registry.invoke(db, "review.accept", {"pair_id": _pair_id(db, x1, x2)}, PERSON)

    within, across = check_set(db, PAIR_WITHIN), check_set(db, PAIR_ACROSS)
    assert len(within) + len(across) == 6
    truth = {frozenset((p.left_entity_id, p.right_entity_id)): p.truth for p in within + across}
    assert [truth[frozenset((ids[f"m{n}a"], ids[f"m{n}b"]))] for n in (1, 2, 3)] == ["same"] * 3
    assert truth[frozenset((ids["s1a"], ids["s1b"]))] == "different"
    assert truth[frozenset((ids["r1a"], ids["r1b"]))] == "different"
    assert [(p.truth, p.left_archive, p.right_archive) for p in across] == [("same", across[0].left_archive, across[0].right_archive)]
    assert across[0].left_archive != across[0].right_archive and None not in (across[0].left_archive, across[0].right_archive)
    assert all(p.decided_by == "human" and p.decided_at is not None for p in within + across)


def test_a_machine_actors_accept_is_not_in_the_set(db):
    left, right = _entity(db, "Pedro"), _entity(db, "Pedro de X")
    registry.invoke(db, "review.accept", {"pair_id": _pair_id(db, left, right)}, MACHINE)
    other_left, other_right = _entity(db, "Ana"), _entity(db, "Anna")
    _merge(db, other_left, other_right, MACHINE)
    assert check_set(db, PAIR_WITHIN) == [] and check_set(db, PAIR_ACROSS) == []


def test_an_accepted_proposal_and_its_merge_are_one_row(db):
    left, right = _entity(db, "Pedro"), _entity(db, "Pedro de X")
    registry.invoke(db, "review.accept", {"pair_id": _pair_id(db, left, right)}, PERSON)
    assert [p.source for p in check_set(db, PAIR_WITHIN)] == ["match_candidate"]


def test_an_undone_merge_is_not_a_decision_in_the_set(db):
    left, right = _entity(db, "Pedro"), _entity(db, "Pedro de X")
    done = _merge(db, left, right)
    registry.invoke(db, "entity.unmerge", {"audit_id": done.result["id"]}, PERSON)
    assert check_set(db, PAIR_WITHIN) == []


def test_a_kind_with_no_decisions_read_yet_is_refused_by_name(db):
    with pytest.raises(ValueError, match="statement"):
        check_set(db, "statement")
