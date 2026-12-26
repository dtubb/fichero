"""#8615: a run whose selection resolves to nothing it can process is refused before it is queued, with a typed
reason and plain words, not at its first step as "resolved to 0 processable files"."""
from __future__ import annotations

from datetime import datetime

from fichero_server.models.knowledge import EntityType, KnowledgeEntity
from tests.unit.workflows.test_run_on_any_level_5604 import _execute, _workflow, page, seeing  # noqa: F401  (fixtures)


def _refusal(response):
    assert response.status_code == 400, response.text
    return response.json()["detail"]


def test_an_entity_id_is_refused_as_not_a_document(client, db, page, seeing):  # noqa: F811
    entity = KnowledgeEntity(canonical_name="Juan de Mena", entity_type=EntityType.person, aliases=[],
                             created_at=datetime.now(), updated_at=datetime.now())
    db.save(entity)
    detail = _refusal(_execute(client, _workflow(db, "wf-entity", "transcribe"), "documents", [entity.id]))
    assert detail["reason"] == "not-a-document"
    assert detail["message"] == "this is an entity, not a page"
    assert seeing.sizes == []


def test_an_id_that_no_longer_exists_is_refused_as_missing(client, db, page, seeing):  # noqa: F811
    detail = _refusal(_execute(client, _workflow(db, "wf-gone", "transcribe"), "documents", ["no-such-id"]))
    assert detail["reason"] == "missing"
    assert detail["message"] == "this item no longer exists; the list was refreshed"


def test_a_selection_with_one_page_that_exists_still_runs(client, db, page, seeing):  # noqa: F811
    r = _execute(client, _workflow(db, "wf-fine", "transcribe"), "documents", [page.id, "no-such-id"])
    assert r.status_code == 202, r.text
