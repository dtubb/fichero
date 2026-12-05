"""`truth.mark.on-a-region` (#4947, #5525): a person marks a region or table segment as ground truth
(`POST /api/segments/ground-truth`, one or many at once: a page's regions or a selection), audited and undoable; the
YOLO set (`training/yolo_set.py` `persons_regions`) reads the mark beside provenance `human`.

WHY: an imported or detected region a person has checked is the truth a layout detector trains on; without the mark
only a box a person drew by hand counted, so checking a detector's boxes taught it nothing. A model's write must never
set the mark.

Built on the Kraken set's fixture: a real PAGE page imported, so every region is the file's and none counts for the
person's region set until a person marks it.
"""
from __future__ import annotations

import pytest

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import Segment
from fichero_server.models.readings import ChoiceNeedsAPerson
from fichero_server.training.yolo_set import REGION_KINDS, persons_regions
from tests.unit.training.test_kraken_training_set import _page, notebook  # noqa: F401  (the fixture)

A_MODEL = ActionContext(actor="runner", run_id="run-1", is_bootstrap=True)


def _regions(db, tmp_path, folder):
    page = _page(db, tmp_path, "SM_NPQ_C09_001", folder)
    regions = sorted((s for s in db.query(Segment, document_id=page.id) if s.kind in REGION_KINDS and not s.deleted_at),
                     key=lambda s: s.id)
    assert regions, "the fixture's PAGE file has regions"
    return page, regions


def test_marking_a_selection_of_regions_makes_them_the_persons_and_undo_clears_them(client, db, tmp_path, notebook):  # noqa: F811
    page, regions = _regions(db, tmp_path, notebook)
    assert persons_regions(db, page.id) == []
    chosen = [s.id for s in regions]

    r = client.post("/api/segments/ground-truth", json={"segment_ids": chosen, "ground_truth": True})

    assert r.status_code == 200, r.text
    assert r.json()["segment_ids"] == chosen
    row = db.get(Segment, chosen[0])
    assert row.ground_truth_by and row.ground_truth_at is not None
    assert sorted(s.id for s in persons_regions(db, page.id)) == chosen

    assert client.post(f"/api/actions/audit/{r.json()['audit_id']}/undo").status_code == 200
    assert persons_regions(db, page.id) == []


def test_unmarking_clears_the_mark_and_undo_restores_it(client, db, tmp_path, notebook):  # noqa: F811
    page, regions = _regions(db, tmp_path, notebook)
    first = regions[0].id
    assert client.post("/api/segments/ground-truth", json={"segment_ids": [first], "ground_truth": True}).status_code == 200

    r = client.post("/api/segments/ground-truth", json={"segment_ids": [first], "ground_truth": False})

    assert r.status_code == 200, r.text
    assert persons_regions(db, page.id) == []
    assert client.post(f"/api/actions/audit/{r.json()['audit_id']}/undo").status_code == 200
    assert [s.id for s in persons_regions(db, page.id)] == [first]


def test_a_line_is_refused_its_mark_is_on_a_reading(client, db, tmp_path, notebook):  # noqa: F811
    page, _ = _regions(db, tmp_path, notebook)
    line = next(s for s in db.query(Segment, document_id=page.id) if s.kind == "line")

    r = client.post("/api/segments/ground-truth", json={"segment_ids": [line.id], "ground_truth": True})

    assert r.status_code == 422, r.text
    assert db.get(Segment, line.id).ground_truth_at is None


def test_a_model_may_not_mark(db, tmp_path, notebook):  # noqa: F811
    page, regions = _regions(db, tmp_path, notebook)
    with pytest.raises(ChoiceNeedsAPerson):
        registry.invoke(db, "segment.ground_truth", {"segment_ids": [regions[0].id], "ground_truth": True}, A_MODEL)
    assert persons_regions(db, page.id) == []
