"""data.lance.survives-kill (#8093, Step 2.7): a kill at any point during adds, deletes and optimize leaves the table
readable and searchable on the next open. Each trial kills a writer child process with SIGKILL at a different moment."""
from __future__ import annotations

import subprocess
import sys
import time

import lancedb
import pyarrow as pa

TABLE = "embeddings"
DIM = 4
# Kill moments, in seconds after the writer starts: during import, early in a write, and later in compaction.
KILL_AFTER = [0.3, 0.7, 1.1, 1.6, 2.2]

WRITER = r"""
import sys
import lancedb

vectors, table = sys.argv[1], sys.argv[2]
tbl = lancedb.connect(vectors).open_table(table)
i = 0
while True:
    tbl.add([{"id": f"{i}-{j}", "document_id": f"d{i}", "vector": [1.0, 0.0, 0.0, 0.0]} for j in range(50)])
    tbl.delete(f"id = '{i}-0'")
    if i % 5 == 4:
        tbl.optimize()
    i += 1
"""


def _schema() -> pa.Schema:
    return pa.schema([("id", pa.string()), ("document_id", pa.string()), ("vector", pa.list_(pa.float32(), DIM))])


def test_a_kill_during_writes_leaves_the_table_readable_and_searchable(tmp_path):
    vectors = str(tmp_path / "vectors")
    lancedb.connect(vectors).create_table(TABLE, schema=_schema(), mode="overwrite")
    for delay in KILL_AFTER:
        writer = subprocess.Popen([sys.executable, "-c", WRITER, vectors, TABLE])
        time.sleep(delay)
        writer.kill()
        writer.wait()

        # Reading raises if a kill left the table unreadable; the table has no index, so search is exact.
        table = lancedb.connect(vectors).open_table(TABLE)
        rows = table.count_rows()
        hits = table.search([1.0, 0.0, 0.0, 0.0]).limit(3).to_list()
        assert len(hits) == min(3, rows)
