"""#7325: the Swift suites that only read app source run as a guard, before a train.

A fixture copy of the app's Swift sources and of the one Swift test that holds
the allowlist is seeded, then a step's change is applied to it.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
SCRIPTS = REPO / "scripts"
ENV_TEST = "fichero/Tests/Unit/general/Views/Shell/EnvironmentOptionalObservableGuardrailTests.swift"
INSPECTOR = "fichero/fichero/Views/Inspector/DisplayAttributesStrip.swift"


@pytest.fixture(scope="module")
def seed(tmp_path_factory):
    root = tmp_path_factory.mktemp("seed")
    shutil.copytree(REPO / "fichero" / "fichero", root / "fichero" / "fichero",
                    ignore=shutil.ignore_patterns("*.png", "*.pdf", "*.json", "*.xcassets", "Resources"))
    (root / ENV_TEST).parent.mkdir(parents=True)
    shutil.copy(REPO / ENV_TEST, root / ENV_TEST)
    return root


@pytest.fixture
def tree(seed, tmp_path):
    shutil.copytree(seed, tmp_path / "r", symlinks=True)
    shutil.copytree(SCRIPTS, tmp_path / "r" / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path / "r"


def run(tree: Path):
    p = subprocess.run([sys.executable, str(tree / "scripts" / "check_swift_source_guardrails.py")],
                       capture_output=True, text=True, timeout=120, cwd=tree)
    return p.returncode, p.stdout, p.stderr


def test_the_real_tree_is_clean_like_the_swift_suites(tree):
    rc, out, _ = run(tree)
    assert rc == 0, out


def test_a_step_that_adds_a_non_optional_environment_read_is_red_naming_file_and_line(tree):
    f = tree / "fichero/fichero/Views/Inspector/NewPane.swift"
    f.write_text("import SwiftUI\n\nstruct NewPane: View {\n    @Environment(NoteStore.self) private var noteStore\n"
                 "    var body: some View { EmptyView() }\n}\n")
    # NoteStore must be an @Observable class in the tree for the rule to see it.
    assert "NoteStore" in "".join(p.read_text(errors="ignore") for p in (tree / "fichero/fichero").rglob("*.swift")
                                  if "class NoteStore" in p.read_text(errors="ignore"))
    rc, out, _ = run(tree)
    assert rc == 1
    assert "Views/Inspector/NewPane.swift:4" in out


def test_removing_an_allowlisted_violation_without_editing_the_allowlist_is_red(tree):
    f = tree / INSPECTOR
    text = f.read_text()
    assert "@Environment(ArtifactStore.self) var artifactStore\n" in text
    f.write_text(text.replace("@Environment(ArtifactStore.self) var artifactStore\n",
                              "@Environment(ArtifactStore.self) var artifactStore: ArtifactStore?\n"))
    rc, out, _ = run(tree)
    assert rc == 1
    assert "stale allowlist entry" in out and "DisplayAttributesStrip.swift" in out


def test_a_second_model_row_struct_is_red_with_its_file_and_line(tree):
    f = tree / "fichero/fichero/Views/Shell/Toolbar/ModelPickerRow.swift"
    f.write_text("struct ModelPickerRow: View {\n    var isCurrent = false\n"
                 "    var body: some View { HStack { Image(systemName: \"checkmark\"); ModelFamilyMark(x) } }\n}\n")
    rc, out, _ = run(tree)
    assert rc == 1 and "ModelPickerRow.swift:1" in out


def test_the_library_pointer_read_is_red(tree):
    f = tree / "fichero/fichero/Views/Library/LibraryPointerLeak.swift"
    f.write_text("let a = 1\nlet id = LibraryManager.shared.currentLibraryId\n")
    rc, out, _ = run(tree)
    assert rc == 1 and "LibraryPointerLeak.swift:2" in out


def test_an_empty_tree_is_blind_not_clean(tmp_path):
    (tmp_path / "scripts").mkdir()
    for n in ("check_swift_source_guardrails.py", "_check_floor.py", "_scan_files.py"):
        shutil.copy(SCRIPTS / n, tmp_path / "scripts" / n)
    (tmp_path / "fichero/fichero").mkdir(parents=True)
    p = subprocess.run([sys.executable, str(tmp_path / "scripts/check_swift_source_guardrails.py")],
                       capture_output=True, text=True, cwd=tmp_path)
    assert p.returncode == 2 and "BLIND" in p.stderr


def test_the_fixed_readers_are_read_from_the_swift_test_not_copied():
    sys.path.insert(0, str(SCRIPTS))
    try:
        import check_swift_source_guardrails as g
    finally:
        sys.path.remove(str(SCRIPTS))
    readers = g.swift_fixed_readers(REPO / ENV_TEST)
    assert len(readers) == 6 and ("Views/Workflow/Inspector/WorkflowInspector.swift", 93) in readers
    assert not hasattr(g, "FIXED_READERS"), "one copy: the Swift test's"
