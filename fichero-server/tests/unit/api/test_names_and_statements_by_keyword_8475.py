"""Names and statements are searchable by keyword as soon as they are saved, with no search model (#8475,
`search.names-and-statements-are-searchable`): the entities and claims scopes find them without the vector tables."""

from __future__ import annotations

import pytest

from fichero_server.models.knowledge import ClaimType, EntityType, KnowledgeClaim, KnowledgeEntity


def _save_name_and_statement(db) -> None:
    db.save(
        KnowledgeEntity(
            id="ent-malatesta-novello",
            canonical_name="Malatesta Novello",
            entity_type=EntityType.person,
            aliases=["Malatesta"],
        )
    )
    db.save(
        KnowledgeClaim(
            id="clm-mill-sale",
            text="Malatesta Novello bought the mill in 1471.",
            claim_type=ClaimType.fact,
            source_excerpt="Malatesta Novello bought the mill in 1471.",
            subject_canonical="Malatesta Novello",
            predicate_verb="bought",
            object_phrase="the mill",
            entity_ids=["ent-malatesta-novello"],
        )
    )


@pytest.mark.parametrize("search_type", ["fulltext", "hybrid"])
def test_a_saved_name_is_found_by_keyword_at_once(client, db, search_type) -> None:
    _save_name_and_statement(db)

    r = client.post(
        "/api/search",
        json={"query": "Malatesta", "search_type": search_type, "min_score": 0.0, "include": ["entities"]},
    )

    assert r.status_code == 200
    assert [item["id"] for item in r.json()["entity_hits"]] == ["ent-malatesta-novello"]


def test_a_saved_statement_is_found_by_keyword_at_once(client, db) -> None:
    _save_name_and_statement(db)

    r = client.post(
        "/api/search",
        json={"query": "mill", "search_type": "fulltext", "min_score": 0.0, "include": ["claims"]},
    )

    assert r.status_code == 200
    assert [item["id"] for item in r.json()["claim_hits"]] == ["clm-mill-sale"]


def test_an_entities_scope_returns_a_known_name(client, db) -> None:
    _save_name_and_statement(db)

    r = client.post(
        "/api/search",
        json={"query": "Malatesta", "search_type": "fulltext", "min_score": 0.0, "include": ["entities"]},
    )

    body = r.json()
    assert r.status_code == 200
    assert [item["id"] for item in body["entity_hits"]] == ["ent-malatesta-novello"]
    assert body["claim_hits"] == []
    assert body["results"] == []
