"""`source.reading.ground-truth-is-a-reading` / `truth.mark.on-a-reading` (#4947): a person marks one reading of a
line as its ground truth (`PUT /api/segments/{id}/readings/{reading_id}/ground-truth`), audited and undoable.

WHY: an imported or machine reading a person has checked is the truth a reader trains on and is measured against; the
pass mark vouches for a whole page at once, so a person who checked three lines had no way to say so. A model's write
must never set the mark, or a model would teach itself its own mistakes as truth.

Built on the Kraken set's fixture: a real Spanish notarial PAGE page imported, its pass read by a teacher model, so
every line's counting reading is the file's and no line counts for the person set until a person marks it.
"""
from __future__ import annotations

import pytest

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.routes.document.segment_readings import counting_readings
from fichero_server.models import ContentRepresentation, Segment
from fichero_server.models.readings import ChoiceNeedsAPerson
from fichero_server.models.segments import SegmentPass
from fichero_server.formats.harness import xml_id
from fichero_server.training.kraken_set import line_makers
from tests.unit.training.test_kraken_training_set import _page, notebook  # noqa: F401  (the fixture)

A_MODEL = ActionContext(actor="runner", run_id="run-1", is_bootstrap=True)
A_PERSON = ActionContext(actor="historian", library_path=None, is_bootstrap=True)


def _first_line(db, tmp_path, folder):
    page = _page(db, tmp_path, "SM_NPQ_C09_001", folder)
    (pass_row,) = db.query(SegmentPass, document_id=page.id)
    line = min((s for s in db.query(Segment, pass_id=pass_row.id) if s.kind == "line" and not s.deleted_at),
               key=lambda s: s.id)
    return pass_row, line, counting_readings(db, [line])[line.id].id


def _marked(db, segment_id):
    return {r.id for r in db.query(ContentRepresentation, segment_id=segment_id) if r.ground_truth_at is not None}


def test_marking_the_counting_reading_makes_the_line_count_for_the_person_set(client, db, tmp_path, notebook):  # noqa: F811
    pass_row, line, reading = _first_line(db, tmp_path, notebook)
    assert line_makers(db, pass_row)[xml_id(line.id)] is None

    r = client.put(f"/api/segments/{line.id}/readings/{reading}/ground-truth", json={"ground_truth": True})

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["segment_id"] == line.id and body["reading_ids"] == [reading]
    assert body["audit_id"]
    row = db.get(ContentRepresentation, reading)
    assert row.ground_truth_by and row.ground_truth_at is not None
    assert line_makers(db, pass_row)[xml_id(line.id)] == "marked"


def test_a_later_mark_supersedes_and_undo_puts_the_first_back(client, db, tmp_path, notebook):  # noqa: F811
    _pass, line, first = _first_line(db, tmp_path, notebook)
    level = db.get(ContentRepresentation, first).level
    other = registry.invoke(db, "representation.create", {
        "document_id": line.document_id, "segment_id": line.id, "kind": "transcription",
        "content": "otra lectura", "level": level,
    }, A_MODEL).result["id"]
    assert client.put(f"/api/segments/{line.id}/readings/{first}/ground-truth",
                      json={"ground_truth": True}).status_code == 200

    audit_id = registry.invoke(db, "reading.ground_truth",
                               {"segment_id": line.id, "reading_id": other, "ground_truth": True}, A_PERSON).audit_id
    assert _marked(db, line.id) == {other}

    assert client.post(f"/api/actions/audit/{audit_id}/undo").status_code == 200
    assert _marked(db, line.id) == {first}


def test_unmarking_clears_the_mark_and_undo_restores_it(client, db, tmp_path, notebook):  # noqa: F811
    pass_row, line, reading = _first_line(db, tmp_path, notebook)
    registry.invoke(db, "reading.ground_truth", {"segment_id": line.id, "reading_id": reading, "ground_truth": True},
                    A_PERSON)
    audit_id = registry.invoke(db, "reading.ground_truth",
                               {"segment_id": line.id, "reading_id": reading, "ground_truth": False}, A_PERSON).audit_id
    assert _marked(db, line.id) == set()
    assert line_makers(db, pass_row)[xml_id(line.id)] is None

    assert client.post(f"/api/actions/audit/{audit_id}/undo").status_code == 200
    assert _marked(db, line.id) == {reading}

def test_a_model_may_not_mark(client, db, tmp_path, notebook):  # noqa: F811
    pass_row, line, reading = _first_line(db, tmp_path, notebook)
    with pytest.raises(ChoiceNeedsAPerson):
        registry.invoke(db, "reading.ground_truth",
                        {"segment_id": line.id, "reading_id": reading, "ground_truth": True}, A_MODEL)
    assert _marked(db, line.id) == set()
    assert line_makers(db, pass_row)[xml_id(line.id)] is None


def test_line_makers_reads_the_readings_in_one_lookup_not_one_per_line(client, db, tmp_path, notebook, monkeypatch):  # noqa: F811
    pass_row, line, reading = _first_line(db, tmp_path, notebook)
    assert client.put(f"/api/segments/{line.id}/readings/{reading}/ground-truth", json={"ground_truth": True}).status_code == 200
    gets = []
    real_get = db.get
    monkeypatch.setattr(db, "get", lambda model, id: (gets.append(model), real_get(model, id))[1])

    assert line_makers(db, pass_row)[xml_id(line.id)] == "marked"
    assert ContentRepresentation not in gets


def _other_reading(db, line, first):
    level = db.get(ContentRepresentation, first).level
    return registry.invoke(db, "representation.create", {
        "document_id": line.document_id, "segment_id": line.id, "kind": "transcription",
        "content": "otra lectura", "level": level,
    }, A_MODEL).result["id"]


def test_the_http_audit_id_undoes_a_reading_mark(client, db, tmp_path, notebook):  # noqa: F811
    _pass, line, reading = _first_line(db, tmp_path, notebook)
    audit_id = client.put(f"/api/segments/{line.id}/readings/{reading}/ground-truth",
                          json={"ground_truth": True}).json()["audit_id"]
    assert client.post(f"/api/actions/audit/{audit_id}/undo").status_code == 200
    assert _marked(db, line.id) == set()


def test_unmarking_an_unmarked_reading_changes_nothing_and_its_undo_restamps_nothing(client, db, tmp_path, notebook):  # noqa: F811
    _pass, line, first = _first_line(db, tmp_path, notebook)
    other = _other_reading(db, line, first)
    registry.invoke(db, "reading.ground_truth", {"segment_id": line.id, "reading_id": first, "ground_truth": True},
                    A_PERSON)
    stamp = db.get(ContentRepresentation, first).ground_truth_at

    audit_id = registry.invoke(db, "reading.ground_truth",
                               {"segment_id": line.id, "reading_id": other, "ground_truth": False}, A_PERSON).audit_id

    assert _marked(db, line.id) == {first}
    client.post(f"/api/actions/audit/{audit_id}/undo")
    assert _marked(db, line.id) == {first}
    assert db.get(ContentRepresentation, first).ground_truth_at == stamp


def test_marking_an_already_marked_reading_keeps_who_and_when(client, db, tmp_path, notebook):  # noqa: F811
    _pass, line, first = _first_line(db, tmp_path, notebook)
    registry.invoke(db, "reading.ground_truth", {"segment_id": line.id, "reading_id": first, "ground_truth": True},
                    A_PERSON)
    stamp = db.get(ContentRepresentation, first).ground_truth_at

    audit_id = registry.invoke(db, "reading.ground_truth",
                               {"segment_id": line.id, "reading_id": first, "ground_truth": True}, A_PERSON).audit_id

    assert db.get(ContentRepresentation, first).ground_truth_at == stamp
    client.post(f"/api/actions/audit/{audit_id}/undo")
    assert _marked(db, line.id) == {first}
    assert db.get(ContentRepresentation, first).ground_truth_at == stamp
