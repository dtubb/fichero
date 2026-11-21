"""Precision per maker from the review decisions that exist (#5545), tested to the spec
(docs/contributor_manual/specs/kg/kg-entities-and-statements.md): `kg.teach.precision-from-review-decisions`.

Rows are written straight to the database as a names run and a person's review leave them: an `extractor` entry on
each entity's `attribution_chain` and the entity's `curation_state`; a claim's `provider`, `model` and
`curation_state`.
"""
from __future__ import annotations

from fichero_server.knowledge.review_precision import precision_from_review_decisions
from fichero_server.models.knowledge import (
    ClaimCurationState,
    EntityCurationState,
    EntityType,
    KnowledgeClaim,
    KnowledgeEntity,
)
from fichero_server.workflows.tools._entity_writer import run_attribution


def _names(db, maker, states, kind=EntityType.person):
    for i, state in enumerate(states):
        db.save(KnowledgeEntity(canonical_name=f"{maker[2]}-{kind.value}-{i}", entity_type=kind,
                                curation_state=state, attribution_chain=[run_attribution(*maker)]))


def _row(rows, run, kind):
    (row,) = [r for r in rows if r["maker"]["run_id"] == run and r["kind"] == kind]
    return row


def test_kg_teach_precision_from_review_decisions__per_maker_and_kind_with_its_count(db):
    """kg.teach.precision-from-review-decisions: "per maker (provider, model, prompt version, run) and per kind of
    name, how many of its names a person verified, rejected or merged away ... the precision of each maker on what
    was reviewed, with the count reviewed beside it and the words "of the reviewed, not of all" on every figure"."""
    v, r, m, u = (EntityCurationState.verified, EntityCurationState.rejected, EntityCurationState.merged,
                  EntityCurationState.unreviewed)
    _names(db, ("spacy", "es_core_news_sm", "run-a"), [v] * 8 + [r] * 2 + [u] * 5)
    _names(db, ("spacy", "es_core_news_sm", "run-a"), [v, r, m, m], kind=EntityType.location)
    _names(db, ("openai", "gpt-4o-mini", "run-b"), [u] * 3)

    rows = precision_from_review_decisions(db)["names"]

    person = _row(rows, "run-a", "person")
    assert person["maker"] == {"provider": "spacy", "model": "es_core_news_sm", "prompt_version": None,
                               "run_id": "run-a"}
    assert (person["verified"], person["rejected"], person["merged"], person["reviewed"]) == (8, 2, 0, 10)
    assert person["precision"] == 0.8
    assert person["reads"] == "0.80 on 10, of the reviewed, not of all"
    location = _row(rows, "run-a", "location")
    assert (location["verified"], location["rejected"], location["merged"], location["reviewed"]) == (1, 1, 2, 4)
    assert location["precision"] == 0.75, "a name merged into another is a real name"
    unreviewed = _row(rows, "run-b", "person")
    assert (unreviewed["reviewed"], unreviewed["precision"]) == (0, None)
    assert unreviewed["reads"] == "not reviewed"


def test_kg_teach_precision_from_review_decisions__statements_curated_and_rejected(db):
    """kg.teach.precision-from-review-decisions: "and how many of its statements a person curated or rejected"; a
    shortlisted statement is not a ruling and is not counted as reviewed."""
    c, r, s = ClaimCurationState.curated, ClaimCurationState.rejected, ClaimCurationState.shortlisted
    for i, state in enumerate([c] * 3 + [r] + [s] * 2):
        db.save(KnowledgeClaim(text=f"claim {i}", provider="openai", model="gpt-4o-mini", curation_state=state))
    db.save(KnowledgeClaim(text="unreviewed", provider="apple", model="apple-intelligence"))

    rows = {r["maker"]["model"]: r for r in precision_from_review_decisions(db)["statements"]}

    gpt = rows["gpt-4o-mini"]
    assert (gpt["curated"], gpt["rejected"], gpt["reviewed"], gpt["precision"]) == (3, 1, 4, 0.75)
    assert gpt["reads"] == "0.75 on 4, of the reviewed, not of all"
    assert (rows["apple-intelligence"]["reviewed"], rows["apple-intelligence"]["reads"]) == (0, "not reviewed")
