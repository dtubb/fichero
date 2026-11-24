"""The files cleared of file_length stay under the cap (#5995).

Commit c1faf17dba moved extra types and extensions out of the first eight
files into new files beside them; the commits that followed moved out the
second eight. This runs the real `swiftlint` binary on every listed file under
the root config and fails if any of them reports file_length again.
A missing `swiftlint` on PATH is a failure, not a skip: the guard cannot be
silently absent.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
SWIFT_DIR = REPO_ROOT / "fichero" / "fichero"

CLEARED = [
    "Views/Chat/ChatView.swift",
    "Views/Models/ModelFinderView.swift",
    "Views/Inspector/Knowledge/EntityDigestView.swift",
    "Services/LibraryChangeStream.swift",
    "Services/ProviderAPIService.swift",
    "Views/Shell/ContentView/Actions/ContentView+ActionsNavigation.swift",
    "Views/Inspector/Artifacts/ArtifactListView.swift",
    "Views/Workflow/Editor/WorkflowEditor+Actions.swift",
    "Views/Workflow/Nodes/NodePopover.swift",
    "Views/Shell/Toolbar/WorkflowBarModelTier.swift",
    "Models/Selection/SelectionGrammar.swift",
    "Views/Library/ViewModes/Columns/LibraryView+ColumnsView.swift",
    "Views/Library/LibraryView+KeyboardShortcuts.swift",
    "Views/Library/LibraryView+Body.swift",
    "Views/Shell/Toolbar/WorkflowBarPolicy.swift",
    "Views/Shell/Toolbar/ModelChipToolbarItem.swift",
]


HOMEBREW_SWIFTLINT = Path("/opt/homebrew/bin/swiftlint")


def _swiftlint() -> str | None:
    # The Homebrew location first: a grader or CI PATH may not carry /opt/homebrew/bin,
    # and a missing binary would fail this guard for the wrong reason.
    if HOMEBREW_SWIFTLINT.exists():
        return str(HOMEBREW_SWIFTLINT)
    return shutil.which("swiftlint")


def test_cleared_files_have_no_file_length_warning():
    swiftlint = _swiftlint()
    assert swiftlint, "swiftlint not found at /opt/homebrew/bin or on PATH: this guard must fail, not skip"
    paths = [str(SWIFT_DIR / rel) for rel in CLEARED]
    proc = subprocess.run(
        [swiftlint, "lint", "--config", ".swiftlint.yml", "--quiet", "--reporter", "json", *paths],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.stdout.strip(), f"swiftlint printed no JSON: {proc.stderr}"
    findings = json.loads(proc.stdout)
    hits = sorted(f"{f['file']}:{f['line']}" for f in findings if f["rule_id"] == "file_length")
    assert hits == [], f"file_length came back in cleared files: {hits}"
