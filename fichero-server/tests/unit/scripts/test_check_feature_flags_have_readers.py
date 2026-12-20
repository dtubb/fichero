"""spec: code-organization — `code-org.dup.flag-has-a-reader-and-an-end`: a flag accessor nobody reads is counted against a baseline."""
from __future__ import annotations

import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "check_feature_flags_have_readers.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], cwd=REPO, capture_output=True, text=True, timeout=120)


def test_self_test_plants_a_flag_nobody_reads():
    done = _run("--self-test")
    assert done.returncode == 0 and "self-test ok" in done.stdout, done.stdout + done.stderr


def test_the_tree_matches_its_baseline():
    done = _run()
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_new_unread_flag_fails_and_a_removed_one_asks_for_the_baseline_to_fall():
    code = (
        "import sys; sys.path.insert(0, 'scripts'); import check_feature_flags_have_readers as g; "
        "g.scan = lambda app, tests: {'no-reader': ['a', 'b'], 'tests-only': [], 'read': ['c'] * 30}; "
        "g.BASELINE = {'no-reader': 1, 'tests-only': 1}; sys.exit(g.main([]))"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert done.returncode == 1 and "FAIL no-reader" in done.stdout and "FAIL tests-only: 0 < baseline 1" in done.stdout, done.stdout
