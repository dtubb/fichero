"""spec: code-organization — `code-org.dup.no-second-copy-of-a-function`: a copied function is counted per tree against a baseline that only falls."""
from __future__ import annotations

import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "check_duplicate_functions_ratchet.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], cwd=REPO, capture_output=True, text=True, timeout=900)


def test_self_test_plants_two_identical_functions_in_two_files():
    done = _run("--self-test")
    assert done.returncode == 0 and "self-test ok" in done.stdout, done.stdout + done.stderr


def test_the_trees_match_their_baseline():
    done = _run()
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_new_copy_fails_and_a_removed_one_asks_for_the_baseline_to_fall():
    code = (
        "import sys; sys.path.insert(0, 'scripts'); import check_duplicate_functions_ratchet as g; "
        "g.scan = lambda root, kind: (10**6, {('f', 'b'): ['a', 'b', 'c']} if kind == 'python' else {}); "
        "g.BASELINE = {'python': 1, 'swift': 1}; sys.exit(g.main([]))"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert done.returncode == 1 and "FAIL python" in done.stdout and "FAIL swift: 0 < baseline 1" in done.stdout, done.stdout
