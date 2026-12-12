"""#6793 (`search.scale.vector-index-when-large`): at the real threshold of 500,000 rows a vector search starts the index
build without waiting for it, the build leaves a half-precision `vector` column and an IVF_PQ index, and the search
finds a stored row's own vector as its nearest hit.

NOT part of the default unit gate; run explicitly:

    PYTHONPATH=fichero-server/src python -m pytest fichero-server/tests/perf/test_vector_index_when_large.py -q -s

The vectors are 32 wide, not the model's 1024, so the table is 64 MB; the threshold and the build path are the real ones.
"""

from __future__ import annotations

import time

import numpy as np
import pyarrow as pa

from fichero_server import db as db_module

DIM = 32
ROWS = db_module.VECTOR_INDEX_MIN_ROWS + 1_000
BATCH = 100_000
SEARCH_DURING_BUILD_CEILING_S = 5.0
BUILD_CEILING_S = 600.0


def test_the_index_is_built_in_the_background_past_the_real_threshold(db):
    rng = np.random.default_rng(6793)
    schema = pa.schema([("id", pa.string()), ("vector", pa.list_(pa.float32(), DIM))])
    table = None
    probe = None
    for start in range(0, ROWS, BATCH):
        count = min(BATCH, ROWS - start)
        vectors = rng.random((count, DIM), dtype=np.float32)
        if probe is None:
            probe = vectors[0].tolist()
        batch = pa.table({
            "id": pa.array([str(i) for i in range(start, start + count)]),
            "vector": pa.FixedSizeListArray.from_arrays(pa.array(vectors.ravel()), DIM),
        }, schema=schema)
        if table is None:
            table = db.lance.create_table("embeddings", batch, schema=schema)
        else:
            table.add(batch)
    assert table.count_rows() == ROWS >= db_module.VECTOR_INDEX_MIN_ROWS

    started = time.perf_counter()
    hits = db.search_vectors("embeddings", probe, limit=5)
    during_build = time.perf_counter() - started
    assert hits[0]["id"] == "0"
    assert during_build < SEARCH_DURING_BUILD_CEILING_S, f"the search waited {during_build:.1f}s for the build"

    db._vector_index_thread.join(timeout=BUILD_CEILING_S)
    assert not db._vector_index_thread.is_alive(), "the build did not finish"
    table = db.lance.open_table("embeddings")
    (index,) = [i for i in table.list_indices() if list(i.columns) == ["vector"]]
    assert index.index_type == "IvfPq" and index.num_unindexed_rows == 0
    assert table.schema.field("vector").type.value_type == pa.float16()

    started = time.perf_counter()
    hits = db.search_vectors("embeddings", probe, limit=5)
    print(f"\nsearch over {ROWS} rows with the index: {(time.perf_counter() - started) * 1000:.0f} ms")
    assert hits[0]["id"] == "0"
