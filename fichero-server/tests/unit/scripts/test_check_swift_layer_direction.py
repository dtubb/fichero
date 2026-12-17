"""spec: code-organization — `code-org.core.no-upward-names`, `code-org.core.models-services-import-no-ui`: the two counts only fall."""
from __future__ import annotations

import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "check_swift_layer_direction.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], cwd=REPO, capture_output=True, text=True, timeout=120)


def test_self_test_plants_an_upward_name_and_a_ui_import():
    done = _run("--self-test")
    assert done.returncode == 0 and "self-test ok" in done.stdout, done.stdout + done.stderr


def test_a_baseline_under_the_count_fails_without_rescanning_the_tree():
    code = (
        "import sys; sys.path.insert(0, 'scripts'); import check_swift_layer_direction as g; "
        "g.scan = lambda root: ({'T': {'Models/A.swift'}}, ['Services/B.swift'], 999); "
        "g.BASELINE_UPWARD = 1; g.BASELINE_UI = 0; sys.exit(g.main([]))"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert done.returncode == 1 and "FAIL ui-import" in done.stdout and "FAIL upward-name" not in done.stdout, done.stdout + done.stderr
