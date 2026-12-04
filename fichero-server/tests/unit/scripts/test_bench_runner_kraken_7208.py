"""fichero-server/scripts/bench_runner_kraken.py (#7208): a library root that is not fresh is refused; per-page seconds spread a gap over its pages."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
import bench_runner_kraken as bench  # noqa: E402


def test_a_root_that_holds_anything_is_refused(tmp_path):
    (tmp_path / "Library.fichero").mkdir()
    with pytest.raises(ValueError):
        bench.fresh_root(tmp_path)
    assert bench.fresh_root(tmp_path / "new") == tmp_path / "new"


def test_main_refuses_a_used_root_before_it_starts_an_engine(tmp_path, capsys):
    (tmp_path / "x").write_text("a")
    assert bench.main(["--library-root", str(tmp_path), "--images", str(tmp_path)]) == 2


def test_seconds_per_page_and_the_budget():
    assert bench.per_page_seconds([(2.0, 1), (4.0, 2), (10.0, 5)]) == [2.0, 2.0, 2.0, 2.0, 2.0]
    assert bench.judge(299.0, 100)["within_budget"] and not bench.judge(301.0, 100)["within_budget"]
