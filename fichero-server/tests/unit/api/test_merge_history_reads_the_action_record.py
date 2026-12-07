"""audit.merge-history-reads-the-action-record (#7229): a merge, split or authority link
writes one trail (`ActionAudit`), the history list reads it, and the undo is the actions route."""

from __future__ import annotations

import json
from pathlib import Path

from fichero_server.models import ActionAudit
from fichero_server.models.knowledge import (
    AuthoritySnapshot,
    EntityMergeAudit,
    EntityType,
    KnowledgeEntity,
)


def _entity(db, name: str) -> KnowledgeEntity:
    entity = KnowledgeEntity(canonical_name=name, entity_type=EntityType.person, aliases=[name.lower()])
    db.save(entity)
    return entity


def _merge(client, keep, gone) -> dict:
    response = client.post(
        "/api/kg/entity-curation/merge",
        json={"absorbing_entity_id": keep.id, "absorbed_entity_ids": [gone.id]},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_a_merge_writes_one_action_row_and_no_entity_merge_audit(client, db):
    keep, gone = _entity(db, "Alice"), _entity(db, "Alicia")
    body = _merge(client, keep, gone)
    rows = [row for row in db.all(ActionAudit) if row.action_name == "entity.merge"]
    assert [row.id for row in rows] == [body["id"]]
    assert db.all(EntityMergeAudit) == []


def test_the_history_list_reads_the_action_row_with_its_actor(client, db):
    keep, gone = _entity(db, "Alice"), _entity(db, "Alicia")
    body = _merge(client, keep, gone)
    listed = client.get("/api/kg/entity-curation/audit", params={"entity_id": keep.id}).json()
    assert [item["id"] for item in listed["items"]] == [body["id"]]
    item = listed["items"][0]
    row = db.get(ActionAudit, body["id"])
    assert item["created_by"] == row.actor
    assert item["operation_type"] == "merge"
    assert item["source_entity_ids"] == [gone.id]
    assert item["target_entity_id"] == keep.id


def test_undo_through_the_actions_route_restores_both_entities(client, db):
    keep, gone = _entity(db, "Alice"), _entity(db, "Alicia")
    body = _merge(client, keep, gone)
    assert db.get(KnowledgeEntity, gone.id).merged_into_id == keep.id
    undone = client.post(f"/api/actions/audit/{body['id']}/undo")
    assert undone.status_code == 200, undone.text
    assert db.get(KnowledgeEntity, gone.id).merged_into_id is None
    listed = client.get("/api/kg/entity-curation/audit", params={"entity_id": keep.id}).json()["items"]
    assert sorted(item["operation_type"] for item in listed) == ["merge", "undo_merge"]
    assert client.post(f"/api/actions/audit/{body['id']}/undo").status_code == 409


def test_split_writes_no_entity_merge_audit(client, db):
    keep, gone = _entity(db, "Alice"), _entity(db, "Alicia")
    _merge(client, keep, gone)
    response = client.post(
        "/api/kg/entity-curation/split",
        json={"primary_entity_id": keep.id, "split_off_entity_ids": [gone.id]},
    )
    assert response.status_code == 200, response.text
    assert db.all(EntityMergeAudit) == []
    assert response.json()["id"] in {row.id for row in db.all(ActionAudit)}


def test_an_authority_link_writes_no_entity_merge_audit(client, db):
    entity = _entity(db, "Quibdó")
    db.save(AuthoritySnapshot(authority="wikidata", authority_id="Q1", label="Quibdó", source_url="https://www.wikidata.org/wiki/Q1"))
    response = client.post(
        "/api/kg/entity-curation/authority/link",
        json={"entity_id": entity.id, "authority": "wikidata", "authority_id": "Q1"},
    )
    assert response.status_code == 200, response.text
    assert db.all(EntityMergeAudit) == []
    row = db.get(ActionAudit, response.json()["id"])
    assert row is not None and row.action_name == "entity.link_authority"
    listed = client.get("/api/kg/entity-curation/audit", params={"entity_id": entity.id}).json()["items"]
    assert [item["operation_type"] for item in listed] == ["authority_link"]


def test_the_generated_contract_has_no_entity_curation_undo_path():
    root = Path(__file__).resolve().parents[2] / "contracts"
    paths = json.loads((root / "openapi.json").read_text())["paths"]
    assert not [path for path in paths if path.startswith("/api/kg/entity-curation/audit/")]
