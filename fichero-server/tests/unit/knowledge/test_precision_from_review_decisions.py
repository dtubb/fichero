"""kg.teach.precision-from-review-decisions (#5545): the precision of each maker on what a person reviewed."""
from __future__ import annotations

from fichero_server.knowledge.review_precision import OF_THE_REVIEWED, NOT_REVIEWED, precision_by_maker
from fichero_server.models.knowledge import (
    ClaimCurationState,
    EntityCurationState,
    EntityType,
    KnowledgeClaim,
    KnowledgeEntity,
)


def _name(db, text, provider, model, run, state, kind=EntityType.person):
    e = KnowledgeEntity(canonical_name=text, entity_type=kind, curation_state=state)
    e.add_attribution({"role": "extractor", "name": provider, "label": model, "run_id": run})
    db.save(e)


def _row(rows, **want):
    (row,) = [r for r in rows if all(r[k] == v for k, v in want.items())]
    return row


def test_two_makers_one_reviewed_one_not(db):
    for i in range(8):
        _name(db, f"ok{i}", "spacy", "es_core_news_sm", "r1", EntityCurationState.verified)
    for i in range(2):
        _name(db, f"bad{i}", "spacy", "es_core_news_sm", "r1", EntityCurationState.rejected)
    _name(db, "x", "openai", "gpt-4o-mini", "r2", EntityCurationState.unreviewed)

    rows = precision_by_maker(db)

    spacy = _row(rows, kind="name", provider="spacy")
    assert (spacy["verified"], spacy["rejected"], spacy["merged"], spacy["reviewed"]) == (8, 2, 0, 10)
    assert spacy["precision"] == 0.8
    assert spacy["category"] == "person" and spacy["run_id"] == "r1" and spacy["model"] == "es_core_news_sm"
    assert spacy["note"] == OF_THE_REVIEWED == "of the reviewed, not of all"
    gpt = _row(rows, kind="name", provider="openai")
    assert gpt["reviewed"] == 0 and gpt["unreviewed"] == 1
    assert gpt["precision"] is None and gpt["status"] == NOT_REVIEWED == "not reviewed"


def test_merged_away_counts_against_the_maker_and_kinds_are_apart(db):
    _name(db, "a", "spacy", "m", "r", EntityCurationState.verified)
    _name(db, "b", "spacy", "m", "r", EntityCurationState.merged)
    _name(db, "c", "spacy", "m", "r", EntityCurationState.rejected, kind=EntityType.location)
    rows = precision_by_maker(db)
    person = _row(rows, kind="name", category="person")
    assert (person["verified"], person["merged"], person["precision"]) == (1, 1, 0.5)
    assert _row(rows, kind="name", category="location")["precision"] == 0.0


def test_a_run_is_its_own_maker(db):
    _name(db, "a", "spacy", "m", "r1", EntityCurationState.verified)
    _name(db, "b", "spacy", "m", "r2", EntityCurationState.rejected)
    rows = precision_by_maker(db)
    assert _row(rows, run_id="r1")["precision"] == 1.0
    assert _row(rows, run_id="r2")["precision"] == 0.0


def test_statements_curated_and_rejected(db):
    for state in (ClaimCurationState.curated,) * 3 + (ClaimCurationState.rejected,):
        db.save(KnowledgeClaim(text="c", provider="openai", model="gpt-4o-mini", curation_state=state))
    db.save(KnowledgeClaim(text="u", provider="openai", model="gpt-4o-mini"))
    db.save(KnowledgeClaim(text="mine", curation_state=ClaimCurationState.curated))  # no machine maker: left out
    rows = [r for r in precision_by_maker(db) if r["kind"] == "statement"]
    assert len(rows) == 1
    r = rows[0]
    assert (r["curated"], r["rejected"], r["unreviewed"], r["reviewed"], r["precision"]) == (3, 1, 1, 4, 0.75)
    assert r["note"] == OF_THE_REVIEWED


def test_the_route_answers_the_same_rows_with_the_words_on_every_one(db, client):
    """`GET /api/kg/review-precision` (#7758): 8 verified and 2 rejected read 0.8 on 10; an unreviewed maker has no
    figure and says so; every row carries "of the reviewed, not of all"."""
    for i in range(8):
        _name(db, f"ok{i}", "spacy", "es_core_news_sm", "r1", EntityCurationState.verified)
    for i in range(2):
        _name(db, f"bad{i}", "spacy", "es_core_news_sm", "r1", EntityCurationState.rejected)
    _name(db, "x", "openai", "gpt-4o-mini", "r2", EntityCurationState.unreviewed)
    response = client.get("/api/kg/review-precision")
    assert response.status_code == 200, response.text
    rows = response.json()["makers"]
    first = _row(rows, provider="spacy", kind="name")
    assert (first["verified"], first["rejected"], first["reviewed"], first["precision"]) == (8, 2, 10, 0.8)
    second = _row(rows, provider="openai", kind="name")
    assert second["precision"] is None and second["status"] == NOT_REVIEWED and second["reviewed"] == 0
    assert all(r["note"] == OF_THE_REVIEWED for r in rows)
