"""local.worker.measure: the committed harness.toml names the runner and the page folder `builder worker-measure` needs."""
from __future__ import annotations

from pathlib import Path

from fichero_builder import check_tool

ROOT = Path(__file__).resolve().parents[2]


def test_the_committed_harness_names_the_measure_remote_and_folder():
    cfg = check_tool.load(ROOT)
    assert ":" in cfg.worker_test_remote, "worker_test_remote is host:dir"
    assert cfg.measure_folder.startswith("/"), "measure_folder is an absolute path on the runner"
