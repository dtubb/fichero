"""spec: code-organization — `code-org.core.hostless-share`: the share of unit tests that run with no app host is held at or above its baseline."""
from __future__ import annotations

import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "check_swift_hostless_share.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], cwd=REPO, capture_output=True, text=True, timeout=120)


def test_self_test_counts_three_hosted_and_one_package_test_as_25_in_100():
    done = _run("--self-test")
    assert done.returncode == 0 and "self-test ok" in done.stdout, done.stdout + done.stderr


def test_the_real_tree_is_at_or_above_its_baseline():
    done = _run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert "host-less tests" in done.stdout


def test_a_baseline_above_the_share_fails_without_recounting_the_tree():
    code = (
        "import sys; sys.path.insert(0, 'scripts'); import check_swift_hostless_share as g; "
        "g.measure = lambda repo: (1, 4); g.BASELINE_PER_MILLE = 300; g.FLOOR = 1; sys.exit(g.main([]))"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert done.returncode == 1, done.stdout + done.stderr
