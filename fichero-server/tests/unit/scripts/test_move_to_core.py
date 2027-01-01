"""spec: code-organization — `code-org.core.one-import-line`, `code-org.core.move-is-only-a-move`, `code-org.core.suite-or-covering-suite`:
the move tool moves what it can prove and refuses the rest, and moves a file with no suite of its own only under a covering suite."""
from __future__ import annotations

import pathlib
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "move_to_core.py"
SRC = "fichero/fichero/Models/Selection/Thing.swift"
TEST = "fichero/Tests/Unit/general/Models/ThingTests.swift"
CALLER = "fichero/fichero/Views/Caller.swift"
GOOD = """import Foundation

/// A thing.
public enum Thing {
    public struct Result: Equatable {
        public let selection: Set<String>
        public init(selection: Set<String>) { self.selection = selection }
    }

    public static func make() -> Result {
        let local = Set<String>()
        var count = 0
        count += 1
        return Result(selection: local)
    }
}
"""
SUITE = "@testable import Fichero\nimport Testing\n\nstruct ThingTests {}\n"


def _put(root: pathlib.Path, rel: str, text: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(text)


@pytest.fixture
def repo(tmp_path):
    _put(tmp_path, SRC, GOOD)
    _put(tmp_path, TEST, SUITE)
    _put(tmp_path, CALLER, "import SwiftUI\nlet r = Thing.make()\n")
    subprocess.run("git init -q && git add -A && git -c user.name=t -c user.email=t@t commit -qm base", shell=True, cwd=tmp_path, check=True)
    return tmp_path


def _run(repo, *files, check=False, covered_by=()):
    cmd = [sys.executable, str(_SCRIPT), "--root", str(repo), *(["--check"] if check else []), *[x for s in covered_by for x in ("--covered-by", s)], *files]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


def test_a_public_leaf_moves_with_its_suite_and_nothing_else_changes(repo):
    caller = (repo / CALLER).read_text()
    done = _run(repo, SRC)
    assert done.returncode == 0, done.stdout
    assert (repo / "fichero/fichero-core/Sources/FicheroCore/Selection/Thing.swift").read_text() == GOOD
    assert not (repo / SRC).exists() and not (repo / TEST).exists()
    moved_suite = (repo / "fichero/fichero-core/Tests/FicheroCoreTests/ThingTests.swift").read_text()
    assert moved_suite == SUITE.replace("@testable import Fichero", "import FicheroCore")
    assert (repo / CALLER).read_text() == caller


def test_check_moves_nothing(repo):
    assert _run(repo, SRC, check=True).returncode == 0
    assert (repo / SRC).exists() and (repo / TEST).exists()


@pytest.mark.parametrize("edit, reason", [
    (lambda s: s.replace("    public struct Result", "    struct Result"), "has no access word"),
    (lambda s: s.replace("    public static func make", "    static func make"), "has no access word"),
    (lambda s: s.replace("        public init(selection: Set<String>) { self.selection = selection }\n", ""), "no explicit `init`"),
    (lambda s: s.replace("import Foundation", "import SwiftUI"), "imports SwiftUI"),
    (lambda s: "#if FICHERO_APP_STORE\n" + s + "#endif\n", "FICHERO_APP_STORE"),
])
def test_a_source_it_cannot_prove_is_refused_and_nothing_moves(repo, edit, reason):
    _put(repo, SRC, edit(GOOD))
    done = _run(repo, SRC)
    assert done.returncode == 1 and reason in done.stdout, done.stdout
    assert (repo / SRC).exists() and (repo / TEST).exists()


def test_a_missing_or_tagged_suite_or_an_existing_destination_is_refused(repo):
    (repo / TEST).write_text(SUITE + "@Test(.tags(.paleography)) func f() {}\n")
    assert "uses .tags(" in _run(repo, SRC).stdout
    (repo / TEST).unlink()
    assert "ThingTests.swift is missing" in _run(repo, SRC).stdout
    _put(repo, TEST, SUITE)
    _put(repo, "fichero/fichero-core/Sources/FicheroCore/Selection/Thing.swift", "")
    assert "exists already" in _run(repo, SRC).stdout


def test_a_file_outside_models_and_services_is_refused(repo):
    assert "not a Swift file under" in _run(repo, CALLER).stdout


BARE = """import Foundation

nonisolated enum Thing {
    struct Box: Equatable {
        let index: Int
        var names: [String] = []
        let label = "x"
        var open: Bool { index > 0 }
    }

    static let limit = 3
    @MainActor static var count = 0

    static func make(_ box: Box,
                     twice: Bool) -> Int {
        var local = 0
        local += 1
        return local
    }
}
"""


def test_promote_adds_public_and_the_memberwise_init_and_the_result_passes_the_move_check(repo):
    _put(repo, SRC, BARE)
    assert _run(repo, SRC, check=True).returncode == 1
    done = subprocess.run([sys.executable, str(_SCRIPT), "--root", str(repo), "--promote", SRC], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr
    out = (repo / SRC).read_text()
    assert "public nonisolated enum Thing {" in out
    assert "public struct Box: Equatable {" in out
    assert "        public init(index: Int, names: [String] = []) {\n            self.index = index\n            self.names = names\n        }\n" in out
    assert "public var open: Bool" in out and "public static let limit = 3" in out
    assert "@MainActor public static var count = 0" in out
    assert "public static func make(_ box: Box,\n                            twice: Bool) -> Int {\n        var local = 0" in out  # a body's locals stay as they are
    assert _run(repo, SRC, check=True).returncode == 0, _run(repo, SRC, check=True).stdout


def test_a_tag_declared_in_the_package_tests_lets_the_suite_move(repo):
    (repo / TEST).write_text(SUITE + "@Test(.tags(.paleography)) func f() {}\n")
    _put(repo, "fichero/fichero-core/Tests/FicheroCoreTests/CoreTestTags.swift", "import Testing\nextension Tag {\n    @Tag static var paleography: Self\n}\n")
    assert _run(repo, SRC, check=True).returncode == 0


# A struct with no same-name suite: its primary type is `Picked`, and `ThingTests` is the suite that may cover it.
PICKED = "fichero/fichero/Models/Selection/Picked.swift"
PICKED_SRC = """import Foundation

/// A picked id.
public struct Picked: Equatable {
    public let id: String
    public init(id: String) { self.id = id }
}
"""
NAMES_PICKED = "@testable import Fichero\nimport Testing\n\nstruct ThingTests {\n    @Test func picks() { _ = Picked(id: \"a\") }\n}\n"


def test_a_struct_with_no_suite_moves_under_a_covering_suite_that_names_it(repo):
    """`code-org.core.suite-or-covering-suite`: a struct with no same-name suite moves with a covering suite that names it."""
    _put(repo, PICKED, PICKED_SRC)
    _put(repo, TEST, NAMES_PICKED)
    subprocess.run("git add -A && git -c user.name=t -c user.email=t@t commit -qm picked", shell=True, cwd=repo, check=True)  # git mv needs tracked files
    done = _run(repo, SRC, PICKED, covered_by=["ThingTests.swift"])
    assert done.returncode == 0, done.stdout
    assert (repo / "fichero/fichero-core/Sources/FicheroCore/Selection/Picked.swift").read_text() == PICKED_SRC
    assert not (repo / PICKED).exists()
    assert (repo / "fichero/fichero-core/Tests/FicheroCoreTests/ThingTests.swift").read_text() == NAMES_PICKED.replace("@testable import Fichero", "import FicheroCore")


def test_a_struct_with_no_suite_is_refused_when_the_covering_suite_does_not_name_it(repo):
    """`code-org.core.suite-or-covering-suite`: a covering suite that does not name the struct refuses it, and nothing moves."""
    _put(repo, PICKED, PICKED_SRC)
    done = _run(repo, SRC, PICKED, covered_by=["ThingTests.swift"])
    assert done.returncode == 1 and "write its suite first" in done.stdout, done.stdout
    assert (repo / PICKED).exists() and (repo / SRC).exists()


def test_a_struct_with_no_suite_and_no_covering_suite_is_refused_as_today(repo):
    """`code-org.core.suite-or-covering-suite`: with no covering suite a struct with no suite is refused, "write its suite first"."""
    _put(repo, PICKED, PICKED_SRC)
    done = _run(repo, PICKED)
    assert done.returncode == 1 and "PickedTests.swift is missing" in done.stdout and "write its suite first" in done.stdout, done.stdout
    assert (repo / PICKED).exists()


def test_a_covering_suite_that_stays_hosted_covers_nothing(repo):
    """`code-org.core.suite-or-covering-suite`: a covering suite that does not move in the batch covers nothing ("the tool never moves a file on the strength of a suite that stays hosted")."""
    _put(repo, PICKED, PICKED_SRC)
    _put(repo, TEST, NAMES_PICKED)
    done = _run(repo, PICKED, covered_by=["ThingTests.swift"])
    assert done.returncode == 1 and "no file in this batch moves with that suite" in done.stdout, done.stdout
    assert (repo / PICKED).exists() and (repo / TEST).exists()
