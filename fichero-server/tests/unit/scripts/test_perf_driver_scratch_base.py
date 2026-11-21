"""Every perf driver points FICHERO_BASE_PATH at its own scratch folder before it opens a library (#6916)."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]


def test_the_activity_store_driver_sets_a_scratch_base_path_before_it_opens_anything():
    source = (REPO_ROOT / "scripts" / "perf_activity_store_5645.py").read_text()
    main = source[source.index("def main()"):]
    scratch = main.index('os.environ["FICHERO_BASE_PATH"] = str(root)')
    assert re.search(r"root = Path\(tempfile\.mkdtemp", main[:scratch])
    assert scratch < main.index("db_manager.get_database")
