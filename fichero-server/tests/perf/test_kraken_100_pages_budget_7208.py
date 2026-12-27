"""The Kraken budget rung (#7208, `runner.local.embedder-yields-to-the-run`): 100 page images, segmentation and reading
end to end through the recipe runner on a scratch engine, finish within `BUDGET_SECONDS` (300 s, an M-series Mac).

Skipped unless FICHERO_KRAKEN_BENCH_IMAGES names a folder of 100+ page images, like the load leg beside it, and run on the
iMac or Pro with Kraken's models installed:

    FICHERO_KRAKEN_BENCH_IMAGES=~/corpora/marshall-100 PYTHONPATH=fichero-server/src \\
      .venv/bin/pytest fichero-server/tests/perf/test_kraken_100_pages_budget_7208.py -s
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import bench_runner_kraken as bench  # noqa: E402

IMAGES = os.environ.get("FICHERO_KRAKEN_BENCH_IMAGES", "")
EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}

pytestmark = [pytest.mark.slow, pytest.mark.timing, pytest.mark.load_sensitive, pytest.mark.timeout(3600)]


@pytest.mark.skipif(
    not IMAGES or sum(1 for p in Path(IMAGES).expanduser().rglob("*") if p.suffix.lower() in EXTENSIONS) < bench.BUDGET_PAGES,
    reason=f"needs FICHERO_KRAKEN_BENCH_IMAGES: a folder of {bench.BUDGET_PAGES}+ page images")
def test_a_hundred_pages_read_inside_the_budget(tmp_path, capsys):
    code = bench.main(["--library-root", str(tmp_path / "library"), "--images", str(Path(IMAGES).expanduser())])
    out = capsys.readouterr().out
    assert code == 0, out  # 1: over budget or not done; 2: could not run
