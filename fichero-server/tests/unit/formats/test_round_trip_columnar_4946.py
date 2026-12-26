"""source.format.round-trip-columnar: the Parquet bundle reads back as the records written (#4946)."""

import json
from decimal import Decimal

import duckdb
import pytest

from fichero_server.export_service import export_parquet, iter_export_records

from tests.unit.core.test_export_service import _seed_export_library

pytestmark = pytest.mark.usefixtures("hashed_text_embedder")

_STEMS = {"document": "documents", "entity": "entities", "claim": "claims", "mention": "mentions"}


def _plain(value):
    """A parquet cell as plain JSON data: structs and lists as dicts and lists, no Nones inside dicts."""
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items() if item is not None}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, Decimal):
        return float(value)
    return value


def _read_back(directory, record_type):
    path = directory / f"{_STEMS[record_type]}.parquet"
    with duckdb.connect() as connection:
        cursor = connection.execute("SELECT * FROM read_parquet(?)", [str(path)])
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _expected(record):
    return _plain(json.loads(json.dumps(record, ensure_ascii=False, default=str)))


def test_every_record_reads_back_from_the_parquet_bundle(db, tmp_path):
    root, *_ = _seed_export_library(db)
    records = list(iter_export_records(db, target_id=root.id))
    export_parquet(db, tmp_path / "bundle", target_id=root.id)

    for record_type in _STEMS:
        written = [r for r in records if r["record_type"] == record_type]
        read = _read_back(tmp_path / "bundle", record_type)
        assert len(read) == len(written), record_type
        if not written:
            continue
        id_column = f"{record_type}_id" if f"{record_type}_id" in read[0] else "id"
        # One entity or claim is written once per scope, so a row is told apart by its scope too.
        by_id = {(row[id_column], row["scope_id"]): row for row in read}
        for record in written:
            expected = _expected(record)
            key = (record.get(id_column), record.get("scope_id"))
            row = by_id[key]
            for column, value in expected.items():
                if value is None or value == {} or value == []:
                    continue
                got = row[column]
                if isinstance(got, str) and not isinstance(value, str):
                    got = json.loads(got)
                assert _plain(got) == value, f"{record_type}.{column}"


def test_manifest_counts_match_the_rows_read_back(db, tmp_path):
    root, *_ = _seed_export_library(db)
    export_parquet(db, tmp_path / "bundle", target_id=root.id)
    manifest = json.loads((tmp_path / "bundle" / "manifest.json").read_text(encoding="utf-8"))
    for record_type, stem in _STEMS.items():
        assert manifest["files"][stem]["record_count"] == len(_read_back(tmp_path / "bundle", record_type))
