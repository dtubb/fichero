"""W13 (#6896): list the shapes of one dense page, 5,000 shapes (`FICHERO_PERF_SHAPES=20000` for the larger page)."""

from __future__ import annotations

import importlib.util
import os
import sys as _sys
from pathlib import Path as _Path

import pytest

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from test_scale_support import measure  # noqa: E402

import fichero_server.api.routes.document.format_import  # noqa: F401,E402  (registers format.import)
from fichero_server.actions.registry import ActionContext, registry  # noqa: E402
from fichero_server.db import Database  # noqa: E402
from fichero_server.models import DocType, Document, FileType, Status  # noqa: E402

pytestmark = [pytest.mark.timing, pytest.mark.slow]

SHAPES = int(os.environ.get("FICHERO_PERF_SHAPES", "5000"))
BUDGET_MS = 600 if SHAPES >= 20000 else 150
_FIXTURE = _Path(__file__).resolve().parents[3] / "scripts" / "perf_fixture.py"


def _dense_page(db, tmp_path):
    from fichero_server.formats import write_page

    spec = importlib.util.spec_from_file_location("perf_fixture", _FIXTURE)
    module = importlib.util.module_from_spec(spec)
    _sys.modules["perf_fixture"] = module
    spec.loader.exec_module(module)
    data, _ = write_page("pagexml", module.generate(SHAPES))
    page_file = tmp_path / "dense.page.xml"
    page_file.write_bytes(data)
    doc = Document(name="dense.jpg", doc_type=DocType.file, file_type=FileType.image, path="/path/dense.jpg", status=Status.completed)
    db.save(doc)
    registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(page_file)},
                    ActionContext(actor="historian", library_path=None, is_bootstrap=True))
    return doc


def test_the_shapes_of_a_dense_page_all_come_back(client, db, tmp_path):
    doc = _dense_page(db, tmp_path)
    measure(f"GET segments/document ({SHAPES} shapes)", lambda: client.get(f"/api/segments/document/{doc.id}"), runs=2)
    body = client.get(f"/api/segments/document/{doc.id}").json()
    assert len(body["segments"] if isinstance(body, dict) else body) >= SHAPES


@pytest.mark.xfail(strict=True, reason="#6901: one read per word in retired_readings_of")
def test_a_dense_page_lists_within_its_budget(client, db, tmp_path):
    doc = _dense_page(db, tmp_path)
    p50, size = measure(f"GET segments/document ({SHAPES} shapes)", lambda: client.get(f"/api/segments/document/{doc.id}"))
    assert p50 <= BUDGET_MS, f"{p50:.0f} ms for {SHAPES} shapes; budget {BUDGET_MS} ms"


@pytest.mark.xfail(strict=True, reason="#6901: one read per word in retired_readings_of")
def test_statements_do_not_grow_with_shapes(client, db, tmp_path, monkeypatch):
    doc = _dense_page(db, tmp_path)
    counted = {"n": 0}
    original = Database.get

    def get(self, *args, **kwargs):
        counted["n"] += 1
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Database, "get", get)
    assert client.get(f"/api/segments/document/{doc.id}").status_code == 200
    assert counted["n"] <= 50, f"{counted['n']} Database.get calls for {SHAPES} shapes"
