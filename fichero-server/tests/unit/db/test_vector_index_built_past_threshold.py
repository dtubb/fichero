"""#6793 (`search.scale.vector-index-when-large`): past a row threshold a vector search starts a background build of an
approximate IVF_PQ index (vectors stored as small codes) and keeps the vector column as half-precision floats; the index is
built again when a tenth of the rows are not in it. The search that finds the build due is not held up by it. The threshold
is lowered here."""
from __future__ import annotations

import random
import threading

import pyarrow as pa
import pytest

from fichero_server import db as db_module

DIM = 32


def _rows(start: int, count: int) -> list[dict]:
    rng = random.Random(start)
    return [{"id": str(i), "vector": [rng.random() for _ in range(DIM)]} for i in range(start, start + count)]


def _vector_indexes(db):
    return [i for i in db.lance.open_table("embeddings").list_indices() if list(i.columns) == ["vector"]]


def _search_and_wait(db, limit=3):
    hits = db.search_vectors("embeddings", _rows(0, 1)[0]["vector"], limit=limit)
    thread = getattr(db, "_vector_index_thread", None)
    if thread is not None:
        thread.join(timeout=120)
    return hits


@pytest.fixture
def table(db, monkeypatch):
    monkeypatch.setattr(db_module, "VECTOR_INDEX_MIN_ROWS", 400)
    schema = pa.schema([("id", pa.string()), ("vector", pa.list_(pa.float32(), DIM))])
    return db.lance.create_table("embeddings", _rows(0, 300), schema=schema)


def test_no_index_below_the_threshold_and_the_search_is_exact(db, table):
    hits = db.search_vectors("embeddings", _rows(0, 1)[0]["vector"], limit=3)
    assert hits[0]["id"] == "0"
    assert _vector_indexes(db) == []


def test_index_built_past_the_threshold_and_rebuilt_when_a_tenth_is_new(db, table):
    table.add(_rows(300, 200))  # 500 rows, past the threshold of 400
    hits = _search_and_wait(db)
    assert hits[0]["id"] == "0"
    (index,) = _vector_indexes(db)
    assert index.index_type == "IvfPq" and index.num_unindexed_rows == 0

    table.add(_rows(500, 20))  # 4% new: left as it is
    _search_and_wait(db)
    assert _vector_indexes(db)[0].num_unindexed_rows == 20

    table.add(_rows(520, 60))  # 80 of 580 rows are new: rebuilt
    _search_and_wait(db)
    assert _vector_indexes(db)[0].num_unindexed_rows == 0


def test_the_vector_column_is_half_precision_only_once_indexed(db, table):
    assert table.schema.field("vector").type.value_type == pa.float32()
    _search_and_wait(db)
    assert table.schema.field("vector").type.value_type == pa.float32()  # below the threshold
    table.add(_rows(300, 200))
    _search_and_wait(db)
    assert db.lance.open_table("embeddings").schema.field("vector").type.value_type == pa.float16()
    assert _search_and_wait(db)[0]["id"] == "0"


def test_the_search_that_finds_the_build_due_does_not_wait_for_it(db, table, monkeypatch):
    table.add(_rows(300, 200))
    started, release, calls = threading.Event(), threading.Event(), []
    real = db_module.Database._ensure_vector_index

    def slow(self, tbl):
        calls.append(1)
        started.set()
        release.wait(timeout=60)
        real(self, tbl)

    monkeypatch.setattr(db_module.Database, "_ensure_vector_index", slow)
    hits = db.search_vectors("embeddings", _rows(0, 1)[0]["vector"], limit=3)  # returns while the build is held
    assert hits[0]["id"] == "0" and started.wait(timeout=10)
    assert _vector_indexes(db) == []
    db.search_vectors("embeddings", _rows(0, 1)[0]["vector"], limit=3)  # a second search starts no second build
    assert len(calls) == 1
    release.set()
    db._vector_index_thread.join(timeout=120)
    assert len(_vector_indexes(db)) == 1
