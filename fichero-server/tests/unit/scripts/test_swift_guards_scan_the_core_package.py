"""spec: code-organization — `code-org.core.guards-scan-the-package`: each Swift guard reads the core package too.

Each guard is given a temp tree with one offending file under `fichero/fichero-core/Sources` and no
offender in the app tree, and must report that file. Before the core package is scanned, the core file
is invisible to the guard and the test is red.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "scripts"))

import check_comment_hygiene as comment_hygiene  # noqa: E402
import check_dead_files as dead_files  # noqa: E402
import check_folder_organization as folder_organization  # noqa: E402
import check_swift_one_type_per_file as one_type  # noqa: E402


@pytest.fixture
def trees(tmp_path: Path):
    """(root, app root, core sources root): the app root is empty; each test plants one offender under core."""
    app = tmp_path / "fichero" / "fichero"
    app.mkdir(parents=True)
    core = tmp_path / "fichero" / "fichero-core" / "Sources"
    (core / "FicheroCore").mkdir(parents=True)
    return tmp_path, app, core


def test_one_type_guard_reads_the_core_package(trees, monkeypatch):
    _root, app, core = trees
    (core / "FicheroCore" / "Offender.swift").write_text("struct Alpha {}\nstruct Beta {}\n")
    monkeypatch.setattr(one_type, "SWIFT_ROOT", app)
    monkeypatch.setattr(one_type, "CORE_SOURCES", core, raising=False)
    found, _count = one_type.scan()
    assert any("Offender.swift" in key for key in found), found


def test_comment_hygiene_guard_reads_the_core_package(trees, monkeypatch):
    root, app, core = trees
    (core / "FicheroCore" / "Offender.swift").write_text("// TODO: untracked follow-up\nstruct Gamma {}\n")
    monkeypatch.setattr(comment_hygiene, "ROOT", root)
    monkeypatch.setattr(comment_hygiene, "SWIFT_DIR", app)
    monkeypatch.setattr(comment_hygiene, "CORE_SOURCES", core, raising=False)
    found = comment_hygiene.scan()
    assert any("Offender.swift" in key for key in found), found


def test_folder_organization_guard_reads_the_core_package(trees, monkeypatch):
    _root, app, core = trees
    dumping = core / "FicheroCore"
    for index in range(folder_organization.MAX_DIRECT_SWIFT_FILES + 1):
        (dumping / f"Offender{index}.swift").write_text(f"struct Type{index} {{}}\n")
    monkeypatch.setattr(folder_organization, "SWIFT_ROOT", app)
    monkeypatch.setattr(folder_organization, "CORE_SOURCES", core, raising=False)
    found = folder_organization.scan()
    assert any(key.endswith("FicheroCore") for key in found), found


def test_dead_files_guard_reads_the_core_package(trees, monkeypatch):
    _root, app, core = trees
    (core / "FicheroCore" / "Lonely.swift").write_text("struct Lonely {}\n")
    monkeypatch.setattr(dead_files, "SWIFT_ROOT", app)
    monkeypatch.setattr(dead_files, "CORE_SOURCES", core, raising=False)
    found = dead_files.scan()
    assert any("Lonely.swift" in key for key in found), found
