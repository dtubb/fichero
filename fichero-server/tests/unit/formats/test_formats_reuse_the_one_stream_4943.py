"""source.format.reuses-the-one-stream: the exporter's one record stream carries segments (#4943).

Parquet and JSON Lines are written from `iter_export_records`; a segment is a record in it, not a
second stream beside it. A deleted segment is not exported.
"""

import json
from datetime import datetime, timezone

import duckdb
import pytest

from fichero_server.export_service import export_jsonl, export_parquet, iter_export_records
from tests.unit.api.test_segments_multiuser_access import _make_pass, _make_segment
from tests.unit.core.test_export_service import _seed_export_library

pytestmark = pytest.mark.usefixtures("hashed_text_embedder")


def _library_with_segments(db):
    root, _box, _exp, page, page_two, *_ = _seed_export_library(db)
    pass_row = _make_pass(db, page.id)
    live = _make_segment(db, document_id=page.id, pass_id=pass_row.id, rect=[0.1, 0.1, 0.2, 0.05])
    gone = _make_segment(db, document_id=page.id, pass_id=pass_row.id, rect=[0.5, 0.5, 0.1, 0.1])
    gone.deleted_at = datetime.now(timezone.utc)
    db.save(gone)
    return root, page, live, gone


def test_the_stream_carries_each_live_segment_once(db):
    root, page, live, gone = _library_with_segments(db)
    segments = [r for r in iter_export_records(db, target_id=root.id) if r["record_type"] == "segment"]
    assert [r["id"] for r in segments] == [live.id]
    record = segments[0]
    assert record["segment_id"] == live.id
    assert record["document_id"] == page.id
    assert record["pass_id"] == live.pass_id
    assert record["kind"] == "word"
    assert record["scope_id"] == page.id
    assert record["anchor"]["rect"] == [0.1, 0.1, 0.2, 0.05]


def test_json_lines_holds_the_segments_the_stream_yields(db, tmp_path):
    root, _page, live, _gone = _library_with_segments(db)
    export_jsonl(db, tmp_path / "out.jsonl", target_id=root.id)
    lines = [json.loads(x) for x in (tmp_path / "out.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in lines if r["record_type"] == "segment"] == [live.id]


def test_parquet_bundle_has_a_segments_file_that_reads_back(db, tmp_path):
    root, page, live, _gone = _library_with_segments(db)
    export_parquet(db, tmp_path / "bundle", target_id=root.id)
    with duckdb.connect() as connection:
        rows = connection.execute(
            "SELECT segment_id, document_id, kind FROM read_parquet(?)", [str(tmp_path / "bundle" / "segments.parquet")]
        ).fetchall()
    assert rows == [(live.id, page.id, "word")]
    manifest = json.loads((tmp_path / "bundle" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["files"]["segments"]["record_count"] == 1
