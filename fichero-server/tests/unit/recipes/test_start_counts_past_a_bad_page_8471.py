"""One page that cannot be exported never refuses Start or the plan view (#8471).

Found 2026-12-22 on the multi-language corpus: the library-wide ground-truth count exports every checked page,
and one page's InvalidExport made Start answer 422 and the plan 500, though Start asked about another page.
"""
from __future__ import annotations

import pytest

from fichero_server.formats import InvalidExport
from fichero_server.models import DocType, Document
from fichero_server.models.segments import SegmentPass
from tests.unit.api.test_start_is_the_first_yes import RECIPE, _save
from tests.unit.training.test_kraken_training_set import _page


@pytest.fixture(autouse=True)
def hold_the_run(monkeypatch):
    from fichero_server.execution import jobs
    from fichero_server.recipes import start

    monkeypatch.setattr(jobs._scheduler, "wake", lambda key: None)
    monkeypatch.setattr(start, "_kraken_reader_here", lambda name: True)
    monkeypatch.setattr(start, "local_models_this_mac_cannot_serve", lambda runs, names=None: [])
    monkeypatch.setattr(start, "local_models_to_download", lambda runs: [])


def _library(client, db, tmp_path, monkeypatch):
    folder = Document(name="SM_NPQ_C01", doc_type=DocType.folder)
    db.save(folder)
    good = _page(db, tmp_path, "good", folder, read_by="import")
    bad = _page(db, tmp_path, "bad", folder, read_by="import")
    for page in (good, bad):  # a page imported with its text and marked ground truth
        (made,) = db.query(SegmentPass, document_id=page.id)
        made.ground_truth = True
        db.save(made)
    from fichero_server import page_export

    real = page_export.export_page

    def export(db_, page_id, *args, **kwargs):
        if page_id == bad.id:
            raise InvalidExport("pagexml", ["line 99: TextLine is not expected"])
        return real(db_, page_id, *args, **kwargs)

    monkeypatch.setattr(page_export, "export_page", export)
    _save(client, RECIPE)
    return good, bad


def test_the_plan_view_names_the_page_it_could_not_count_and_why(client, db, tmp_path, monkeypatch):
    good, bad = _library(client, db, tmp_path, monkeypatch)
    r = client.get("/api/recipes/project/start")
    assert r.status_code == 200, r.text
    uncounted = r.json()["uncounted"]
    assert [p["document_id"] for p in uncounted["pages"]] == [bad.id]
    assert "line 99" in uncounted["pages"][0]["why"]
    assert uncounted["sentence"].startswith("1 page could not be counted: ")


def test_start_on_another_page_still_starts(client, db, tmp_path, monkeypatch):
    good, bad = _library(client, db, tmp_path, monkeypatch)
    r = client.post("/api/recipes/project/start", json={"documents": [good.id]})
    assert r.status_code == 200, r.text
    assert r.json()["started"] is not None
