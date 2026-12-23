"""`source.disagree.pick-a-candidate-with-its-origin-and-the-word-as-written` (#8492): a person picks one of the readers'
candidates (or types their own) from the disagreement popover; it is recorded as a person's reading of the line through the
one correction verb, keeping which readers proposed it; the disagreement route says the line is checked; one undo takes it back.

The owner's page: two readers x two runs, "FICINI" twice and "FISCINI" twice; the lower one is right."""
from __future__ import annotations

from tests.unit.api.test_where_the_readers_disagree_5665 import _disagreement, _lines, _page, _read


def _owners_page(db):
    page, pass_row = _page(db)
    [line] = _lines(db, page, pass_row, 1)
    _read(db, page, line, "Marsilio FICINI", model="Gemini 3 Flash", run="run-1")
    _read(db, page, line, "Marsilio FICINI", model="Gemini 3 Flash", run="run-2")
    _read(db, page, line, "Marsilio FISCINI", model="Gemini 3.1 Pro", run="run-1")
    _read(db, page, line, "Marsilio FISCINI", model="Gemini 3.1 Pro", run="run-2")
    return page, line


def _proposers(body, text):
    [line] = body["lines"]
    [variant] = [v for w in line["words"] for v in w["variants"] if v["text"] == text]
    return variant["readers"]


def test_picking_a_candidate_records_a_persons_reading_with_the_readers_that_proposed_it(db, client):
    page, line = _owners_page(db)
    proposers = _proposers(_disagreement(client, page.id), "FISCINI")
    assert len(proposers) == 2

    response = client.post(f"/api/segments/{line.id}/correct",
                           json={"text": "Marsilio FISCINI", "proposed_by": proposers})

    assert response.status_code == 200, response.text
    made = response.json()
    assert made["provenance_kind"] == "human"  # a person's check, never a model's reading
    assert made["proposed_by"] == proposers
    assert made["created_by"] and made["created_at"]  # who chose it, and when
    assert response.headers.get("X-Fichero-Audit-Ids")  # one step for the app's undo


def test_the_disagreement_route_says_the_line_is_checked_with_its_origin(db, client):
    page, line = _owners_page(db)
    assert _disagreement(client, page.id)["lines"][0]["checked"] is None
    proposers = _proposers(_disagreement(client, page.id), "FISCINI")

    client.post(f"/api/segments/{line.id}/correct", json={"text": "Marsilio FISCINI", "proposed_by": proposers})

    body = _disagreement(client, page.id)
    [shown] = body["lines"]
    assert shown["checked"]["text"] == "Marsilio FISCINI"
    assert shown["checked"]["proposed_by"] == proposers
    assert shown["checked"]["by"] and shown["checked"]["at"]
    assert len(body["readers"]) == 4  # the person is not a reader: the comparison is unchanged


def test_a_typed_reading_has_no_proposers(db, client):
    page, line = _owners_page(db)

    made = client.post(f"/api/segments/{line.id}/correct", json={"text": "Marsilio Ficino"}).json()

    assert made["proposed_by"] is None
    assert _disagreement(client, page.id)["lines"][0]["checked"]["proposed_by"] == []


def test_one_undo_takes_the_pick_back(db, client):
    page, line = _owners_page(db)
    response = client.post(f"/api/segments/{line.id}/correct",
                           json={"text": "Marsilio FISCINI", "proposed_by": ["Gemini 3.1 Pro#run-1"]})
    audit_ids = response.headers["X-Fichero-Audit-Ids"].split(",")

    assert client.post("/api/actions/audit/undo", json={"audit_ids": audit_ids}).status_code == 200

    assert _disagreement(client, page.id)["lines"][0]["checked"] is None


def test_oversize_proposers_are_refused_and_nothing_is_written(db, client):
    """The origin is bounded: at most 8 readers, each id at most 200 characters; more is a 422 and no reading."""
    from fichero_server.api.routes.document.line_correction import MAX_PROPOSER_CHARS, MAX_PROPOSERS
    from fichero_server.api.routes.document.segment_readings import readings_of_segment

    page, line = _owners_page(db)
    before = len(readings_of_segment(db, line.id))
    too_many = [f"reader#{i}" for i in range(MAX_PROPOSERS + 1)]
    too_long = ["r" * (MAX_PROPOSER_CHARS + 1)]

    for proposers in (too_many, too_long, [""]):
        response = client.post(f"/api/segments/{line.id}/correct",
                               json={"text": "Marsilio FISCINI", "proposed_by": proposers})
        assert response.status_code == 422, response.text

    assert len(readings_of_segment(db, line.id)) == before
    assert _disagreement(client, page.id)["lines"][0]["checked"] is None
    ok = client.post(f"/api/segments/{line.id}/correct",
                     json={"text": "Marsilio FISCINI", "proposed_by": [f"reader#{i}" for i in range(MAX_PROPOSERS)]})
    assert ok.status_code == 200, ok.text
