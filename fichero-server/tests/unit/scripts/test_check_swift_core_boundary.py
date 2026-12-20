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


def _g():
    sys.path.insert(0, str(REPO / "scripts"))
    import check_swift_core_boundary as g
    return g


def _tree(tmp_path, **broken):
    g = _g()
    g._wiring_fixture(tmp_path, **broken)
    return g


def test_wiring_green_tree_has_no_finding(tmp_path):
    g = _tree(tmp_path)
    assert all(not v for v in g.wiring(tmp_path).values())


def test_rule_1_a_pin_that_differs_is_a_finding_and_a_shared_name_is_a_finding(tmp_path):
    g = _tree(tmp_path, pin_b="1.1.0")
    assert g.pin_findings(tmp_path) == ["x: pinned at 1.0.0 and 1.1.0"]
    g = _tree(tmp_path, extra_app_file="Models/Dup.swift")
    assert g.wiring(tmp_path)["names"] == ["Sources/FicheroCore/Dup.swift: also under fichero/fichero"]


def test_rule_1_pin_count_is_held_at_the_baseline():
    g = _g()
    assert len(g.pin_findings(g.ROOT)) == g.PIN_BASELINE


def test_rule_2_a_language_mode_isolation_or_feature_that_differs_is_a_finding(tmp_path):
    for broken in ({"mode": "5.0"}, {"feature": "SWIFT_DEFAULT_ACTOR_ISOLATION = MainActor;"}, {"feature": "SWIFT_UPCOMING_FEATURE_MEMBER_IMPORT_VISIBILITY = YES;"}):
        g = _tree(tmp_path, **broken)
        assert len(g.wiring(tmp_path)["settings"]) == 1, broken


def test_rule_5_the_reexport_is_in_one_file_exactly(tmp_path):
    for count in (0, 2):
        g = _tree(tmp_path, exported=count)
        assert len(g.wiring(tmp_path)["exported"]) == 1, count
