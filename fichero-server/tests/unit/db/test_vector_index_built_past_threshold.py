"""#6793 (`search.scale.vector-index-when-large`): past a row threshold a vector search builds an approximate IVF_PQ index
(vectors stored as small codes), and builds it again when a tenth of the rows are not in it. The threshold is lowered here."""
from __future__ import annotations

import random

import pyarrow as pa
import pytest

from fichero_server import db as db_module

DIM = 32


def _rows(start: int, count: int) -> list[dict]:
    rng = random.Random(start)
    return [{"id": str(i), "vector": [rng.random() for _ in range(DIM)]} for i in range(start, start + count)]


def _vector_indexes(db):
    return [i for i in db.lance.open_table("embeddings").list_indices() if list(i.columns) == ["vector"]]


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
    hits = db.search_vectors("embeddings", _rows(0, 1)[0]["vector"], limit=3)
    assert hits[0]["id"] == "0"
    (index,) = _vector_indexes(db)
    assert index.index_type == "IvfPq" and index.num_unindexed_rows == 0

    table.add(_rows(500, 20))  # 4% new: left as it is
    db.search_vectors("embeddings", _rows(0, 1)[0]["vector"], limit=3)
    assert _vector_indexes(db)[0].num_unindexed_rows == 20

    table.add(_rows(520, 60))  # 80 of 580 rows are new: rebuilt
    db.search_vectors("embeddings", _rows(0, 1)[0]["vector"], limit=3)
    assert _vector_indexes(db)[0].num_unindexed_rows == 0
