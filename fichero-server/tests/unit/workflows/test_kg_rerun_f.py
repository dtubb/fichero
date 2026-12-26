"""A re-run of a step on a page replaces that page's statements from the step's earlier runs (#8575).

`kg.statement.a-rerun-replaces-its-predecessor`: every statement records the run, the step and the recipe that
wrote it; when another run of the same step writes the page, the earlier run's statements a person never touched
are marked `metadata.superseded_by_run` (kept, not deleted) and every read leaves them out. Invented names only.
"""

from __future__ import annotations

from fichero_server.models import DocType, Document, FileType
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.workflows.tools import extractors
from tests.unit.spacy_caches import _no_spacy_pipeline_carried_between_tests  # noqa: F401

PAGE = "rerun-page-1"
STEP = "people"


def _section():
    return next(s for s in extractors._SECTIONS if s.get("schema_key") == STEP)


def _page(db, tmp_path):
    db.save(Document(id=PAGE, name="page-1.txt", path=str(tmp_path / "page-1.txt"), doc_type=DocType.file,
                     file_type=FileType.text,
                     page_content="Orla Vennick wrote a ledger. Tamsin Quarle sold a mill. Ibo Rastrel built a bridge."))


def _run(db, run_id, statements):
    items = [{"name": name, "verb": verb, "object": obj} for name, verb, obj in statements]
    return extractors._write_kg_rows(db, _section(), items, PAGE, page_label="1", run_id=run_id,
                                     recipe_id="recipe-wf-1")[1]


RUN_A = [("Orla Vennick", "wrote", "a ledger"), ("Tamsin Quarle", "sold", "a mill"), ("Ibo Rastrel", "built", "a bridge")]
RUN_B = [("Orla Vennick", "kept", "a ledger"), ("Tamsin Quarle", "owned", "a mill")]


def _live_ids(client):
    response = client.get("/api/claims", params={"source_document_id": PAGE})
    assert response.status_code == 200, response.text
    listed = response.json()["items"]
    return {c["id"] for c in listed}


def test_rerun_replaces_not_adds(client, db, tmp_path):
    _page(db, tmp_path)
    first = _run(db, "run-a", RUN_A)
    second = _run(db, "run-b", RUN_B)
    assert len(first) == 3 and len(second) == 2 and not set(first) & set(second)

    assert _live_ids(client) == set(second)
    for claim_id in second:
        meta = db.get(KnowledgeClaim, claim_id).metadata
        assert (meta["run_id"], meta["step"], meta["recipe_id"]) == ("run-b", _section()["name"], "recipe-wf-1")
        assert "superseded_by_run" not in meta
    for claim_id in first:
        old = db.get(KnowledgeClaim, claim_id)
        assert old is not None, "a superseded statement is kept as history, never deleted"
        assert old.metadata["superseded_by_run"] == "run-b"
        assert old.curation_state.value == "unreviewed"


def test_every_read_leaves_a_superseded_statement_out(client, db, tmp_path):
    _page(db, tmp_path)
    first = _run(db, "run-a", RUN_A)
    second = _run(db, "run-b", RUN_B)

    unfiltered = {c["id"] for c in client.get("/api/claims", params={"limit": 500}).json()["items"]}
    assert set(second) <= unfiltered and not set(first) & unfiltered
    inspector = {c["id"] for c in client.get(f"/api/documents/{PAGE}/inspector").json()["claims"]}
    assert inspector == set(second)
    graph = client.get(f"/api/documents/{PAGE}/knowledge-graph").json()
    assert {c["id"] for c in graph["claims"]} == set(second) and graph["claim_count"] == 2
    queue = {c["claim_id"] for c in client.get("/api/claims/queues/unreviewed", params={"limit": 500}).json()["claims"]}
    assert set(second) <= queue and not set(first) & queue


def test_the_graph_and_an_entitys_inspector_leave_a_superseded_statement_out(client, db, tmp_path):
    _page(db, tmp_path)
    first = _run(db, "run-a", RUN_A)
    second = _run(db, "run-b", RUN_B)
    subject = db.get(KnowledgeClaim, second[0]).subject_entity_id

    walked = client.get(f"/api/kg/graph/traverse/{subject}").json()["nodes"]
    claims_walked = {n["id"] for n in walked if n["type"] == "claim"}
    assert second[0] in claims_walked and not set(first) & claims_walked
    pane = client.get("/view/kg/global").text
    assert all(cid in pane for cid in second) and not any(cid in pane for cid in first)
    inspected = client.get(f"/api/entities/{subject}/inspector").json()
    assert {c["id"] for c in inspected["claims"]} == {second[0]} and inspected["claim_count"] == 1


def test_a_statement_a_person_confirmed_is_not_superseded(client, db, tmp_path):
    _page(db, tmp_path)
    first = _run(db, "run-a", RUN_A)
    confirmed = first[2]
    assert client.patch(f"/api/claims/{confirmed}", json={"curation_state": "curated"}).status_code == 200

    second = _run(db, "run-b", RUN_B)

    assert "superseded_by_run" not in db.get(KnowledgeClaim, confirmed).metadata
    assert _live_ids(client) == {*second, confirmed}


def test_a_statement_the_rerun_reproduces_stays_live_under_the_new_run(client, db, tmp_path):
    _page(db, tmp_path)
    first = _run(db, "run-a", RUN_A)
    second = _run(db, "run-b", [RUN_A[0], *RUN_B[1:]])

    assert first[0] in second
    assert db.get(KnowledgeClaim, first[0]).metadata["run_id"] == "run-b"
    assert _live_ids(client) == set(second)


def test_a_second_chunk_of_the_same_run_supersedes_nothing(client, db, tmp_path):
    _page(db, tmp_path)
    first = _run(db, "run-a", RUN_A[:2])
    more = _run(db, "run-a", RUN_A[2:])

    assert _live_ids(client) == {*first, *more}
