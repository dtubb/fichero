"""spec: code-organization — `code-org.core.no-ui-imports`, `code-org.core.move-is-only-a-move`: the package's boundary."""
from __future__ import annotations

import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "check_swift_core_boundary.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], cwd=REPO, capture_output=True, text=True, timeout=120)


def test_self_test_plants_each_rule():
    done = _run("--self-test")
    assert done.returncode == 0 and "self-test ok" in done.stdout, done.stdout + done.stderr


def test_the_package_today_has_no_finding():
    done = _run()
    assert done.returncode == 0 and "0 findings" in done.stdout, done.stdout + done.stderr


def test_a_ui_import_in_the_scanned_tree_exits_one():
    code = (
        "import sys; sys.path.insert(0, 'scripts'); import check_swift_core_boundary as g; "
        "g.scan = lambda core, hosted: ({'import': ['Sources/A.swift: imports SwiftUI'], 'duplicate': [], 'condition': []}, 5); "
        "sys.exit(g.main([]))"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert done.returncode == 1 and "FAIL import: Sources/A.swift: imports SwiftUI" in done.stdout, done.stdout + done.stderr
