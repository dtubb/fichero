"""code-org.core.train-skips-hosted: a diff wholly under the two Swift packages runs `swift test` and nothing else; a public change
or a migration adds the app's compile-only build; a mixed train keeps the hosted run; a package-only train with no swift-core result is red."""
from __future__ import annotations

from fichero_builder import package_only, train

CORE, API = "fichero/fichero-core", "fichero/fichero-api-client"
PKGS = (CORE, API)
BUILD_PATHS = ("fichero/",)
NO_UI = lambda files: False  # noqa: E731
CORE_FILE = f"{CORE}/Sources/FicheroCore/Foo.swift"
INTERNAL = "+func helper() -> Int { 1 }\n"
PUBLIC_ADDED = "+public func fetch() -> Int { 1 }\n"
PUBLIC_REMOVED = "-    public var limit: Int { 3 }\n"


def _route(files, diff="", renames=(), core_ran=False):
    return package_only.decide(files, PKGS, diff=diff, renames=renames, core_ran=core_ran)


def test_package_only_train_runs_swift_test_with_no_build_and_no_hosted_run():
    r = _route([CORE_FILE], diff=INTERNAL, core_ran=True)
    assert r.kind == "package-only"
    assert (r.build, r.hosted, r.lock, r.red) == (False, False, False, False)
    names = train.names_for([CORE_FILE], BUILD_PATHS, NO_UI, core=PKGS, core_run=True, route=r)
    assert "swift-core" in names and "build" not in names and "swift-tests" not in names


def test_without_a_route_a_package_diff_still_runs_the_build_rung_as_before():
    assert "build" in train.names_for([CORE_FILE], BUILD_PATHS, NO_UI, core=PKGS, core_run=True)


def test_public_interface_change_adds_the_compile_only_build_for_testing():
    for diff in (PUBLIC_ADDED, PUBLIC_REMOVED):
        r = _route([CORE_FILE], diff=diff, core_ran=True)
        assert r.kind == "compile-only", diff
        assert (r.build, r.hosted, r.lock) == (True, False, True), diff
        assert "build" in train.names_for([CORE_FILE], BUILD_PATHS, NO_UI, core=PKGS, core_run=True, route=r)


def test_a_migration_commit_adds_the_compile_only_build_for_testing():
    moved = [("fichero/fichero/Models/Foo.swift", CORE_FILE)]  # a file renamed into a package's Sources/
    r = _route([CORE_FILE], diff=INTERNAL, renames=moved, core_ran=True)
    assert r.kind == "compile-only"
    assert r.build and not r.hosted


def test_a_rename_inside_the_package_is_not_a_migration():
    r = _route([CORE_FILE], diff=INTERNAL, renames=[(f"{CORE}/Sources/FicheroCore/Old.swift", CORE_FILE)], core_ran=True)
    assert r.kind == "package-only"


def test_a_mixed_train_keeps_the_hosted_run():
    r = _route([CORE_FILE, "fichero/fichero/Views/A.swift"], diff=INTERNAL, core_ran=True)
    assert r.kind == "mixed"
    assert r.build and r.hosted and r.lock


def test_an_app_only_diff_keeps_the_rules_as_they_were():
    r = _route(["fichero/fichero/Views/A.swift"], diff=INTERNAL)
    assert r.kind == "app"
    assert r.build and r.hosted


def test_a_package_only_train_with_no_swift_core_result_is_red():
    assert _route([CORE_FILE], diff=INTERNAL, core_ran=False).red
    assert not _route([CORE_FILE], diff=INTERNAL, core_ran=True).red


def test_a_public_declaration_is_found_in_added_or_removed_lines_and_a_comment_is_not():
    assert package_only.public_change(PUBLIC_ADDED)
    assert package_only.public_change(PUBLIC_REMOVED)
    assert not package_only.public_change("+// a public note\n+func helper() {}\n")
    assert not package_only.public_change("+++ b/x.swift\n+private func helper() {}\n")


def test_open_attributed_and_setter_access_declarations_are_public_changes():
    for line in ("+open class Foo {}\n", "+@available(macOS 14, *) public func f() {}\n", "+public private(set) var x = 1\n",
                 "+final public class A {}\n", "+public lazy var y = 2\n", "+public weak var z: A?\n"):
        assert package_only.public_change(line), line
    assert not package_only.public_change("+private(set) var x = 1\n")


def test_a_package_only_train_without_the_swift_core_rung_is_red_and_keeps_the_build():
    r = package_only.decide([CORE_FILE], PKGS, diff=INTERNAL, core_ran=False)
    assert r.red
    assert "build" in train.names_for([CORE_FILE], BUILD_PATHS, NO_UI, core=PKGS, core_run=False, route=r)


def test_an_app_route_keeps_the_old_build_rule_and_no_package_means_no_diff_read():
    r = _route(["fichero/fichero/Views/A.swift"])
    assert "build" in train.names_for(["fichero/fichero/Views/A.swift"], BUILD_PATHS, NO_UI, route=r)
    assert package_only.route_for("/nonexistent", "b", ["h"], ["README.md"], PKGS, False).kind == "app"


def _git_repo(tmp_path):
    import subprocess
    g = lambda *a: subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    g("init", "-q", "-b", "main")
    g("config", "user.email", "t@t")
    g("config", "user.name", "t")
    f = tmp_path / CORE / "Sources/FicheroCore/Foo.swift"
    f.parent.mkdir(parents=True)
    f.write_text("func a() {}\n")
    g("add", ".")
    g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    g("checkout", "-qb", "feat")
    f.write_text("func a() {}\npublic func b() {}\n")
    g("commit", "-qam", "pub")
    return base, g("rev-parse", "HEAD")


def test_a_public_change_in_a_real_diff_adds_the_build_and_a_failed_diff_takes_the_conservative_route(tmp_path):
    base, head = _git_repo(tmp_path)
    r = package_only.route_for(tmp_path, base, [head], [CORE_FILE], PKGS, True)
    assert r.kind == "compile-only" and r.build
    bad = package_only.route_for(tmp_path, "no-such-ref", ["no-such-head"], [CORE_FILE], PKGS, True)
    assert bad.kind == "compile-only" and bad.build and "failed" in bad.why


def test_red_fires_through_route_for_when_a_package_only_train_does_not_name_swift_core(tmp_path):
    base, head = _git_repo(tmp_path)
    (tmp_path / CORE / "Sources/FicheroCore/Foo.swift").write_text("func a() {}\nfunc c() {}\n")  # internal only
    import subprocess
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qam", "internal"], check=True)
    h2 = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "-C", str(tmp_path), "checkout", "-q", base], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "checkout", "-qb", "internal-only"], check=True)
    (tmp_path / CORE / "Sources/FicheroCore/Foo.swift").write_text("func a() {}\nfunc c() {}\n")
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qam", "internal only"], check=True)
    only = subprocess.run(["git", "-C", str(tmp_path), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    assert h2 and package_only.route_for(tmp_path, base, [only], [CORE_FILE], PKGS, True).kind == "package-only"
    r = package_only.route_for(tmp_path, base, [only], [CORE_FILE], PKGS, False)
    assert r.kind == "package-only" and r.red
    assert "build" in train.names_for([CORE_FILE], BUILD_PATHS, NO_UI, core=PKGS, core_run=False, route=r)
