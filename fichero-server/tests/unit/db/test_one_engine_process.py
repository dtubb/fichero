"""data.lance.one-engine-process (#8093, Step 2.7): a second engine process that opens a project held by a first is
refused by DuckDB before it touches the vectors folder. Two real processes; the second records any LanceDB connect."""
from __future__ import annotations

import json
import os
import subprocess
import sys

from fichero_server.db import Database

CHILD = r"""
import json, sys
import lancedb

opened = []
real_connect = lancedb.connect


def recording_connect(*args, **kwargs):
    opened.append(str(args[0]) if args else "")
    return real_connect(*args, **kwargs)


lancedb.connect = recording_connect

from fichero_server.db import Database

try:
    Database(sys.argv[1])
    result = {"refused": False, "message": ""}
except Exception as exc:
    result = {"refused": True, "message": str(exc)}
result["lance_opened"] = opened
print("RESULT " + json.dumps(result))
"""


def test_a_second_engine_process_is_refused_before_it_opens_the_vectors_folder(tmp_path):
    path = tmp_path / "library.duckdb"
    holder = Database(path)
    try:
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(p for p in sys.path if p))
        completed = subprocess.run(
            [sys.executable, "-c", CHILD, str(path)],
            capture_output=True,
            text=True,
            env=env,
            timeout=240,
        )
        lines = [line for line in completed.stdout.splitlines() if line.startswith("RESULT ")]
        assert lines, completed.stderr[-2000:]
        result = json.loads(lines[-1][len("RESULT ") :])
    finally:
        holder.close()

    assert result["refused"] is True, "a second engine opened a library another engine holds read-write"
    assert "Library already open by another Fichero engine process" in result["message"]
    assert result["lance_opened"] == [], "the refused engine opened the vectors folder before DuckDB refused it"
