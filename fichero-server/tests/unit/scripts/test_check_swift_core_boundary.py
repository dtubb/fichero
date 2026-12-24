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


def test_a_pin_difference_above_the_baseline_a_second_reexport_and_a_settings_drift_each_exit_one():
    for key, body in (
        ("pins", "['x']"),
        ("reexport", "['2 files hold the line']"),
        ("settings", "['mode differs']"),
    ):
        code = (
            "import sys; sys.path.insert(0, 'scripts'); import check_swift_core_boundary as g; "
            f"g.pin_differences = lambda f: ['p%d' % i for i in range(g.PIN_BASELINE + (1 if '{key}' == 'pins' else 0))]; "
            f"g.reexport_problems = lambda a: {body if key == 'reexport' else '[]'}; "
            f"g.settings_problems = lambda a, b: {body if key == 'settings' else '[]'}; "
            "sys.exit(g.main([]))"
        )
        done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=120)
        assert done.returncode == 1 and f"FAIL {key}:" in done.stdout, done.stdout + done.stderr


def test_the_pin_baseline_is_not_above_twenty_one():
    code = "import sys; sys.path.insert(0, 'scripts'); import check_swift_core_boundary as g; print(g.PIN_BASELINE)"
    done = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, timeout=120)
    assert int(done.stdout) <= 21
