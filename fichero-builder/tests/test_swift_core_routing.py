"""#8260 core-package-routing: a diff only under fichero/fichero-*/ is swift-core's (never the app compile), hosted on GitHub first, and fails closed."""
from __future__ import annotations

import pytest

from fichero_builder import actions, check_tool, hosted_compile, journal, train, try_run

API, CORE = "fichero/fichero-api-client", "fichero/fichero-core"
PKG = [f"{CORE}/Sources/FicheroCore/A.swift"]
APP = ["fichero/fichero/Views/A.swift"]
CFG = check_tool.Config(build_remote="imac:~/g", build_remotes=("imac:~/g",), build_timeout_s=60, build=("appbuild",), build_paths=("fichero/",))


@pytest.fixture
def tree(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    for p in (API, CORE):
        (tmp_path / p).mkdir(parents=True)
        (tmp_path / p / "Package.swift").write_text("// swift-tools-version:6.2\n")
    return tmp_path


def test_package_only_is_every_path_inside_a_package():
    assert check_tool.package_only(PKG) and check_tool.package_only(PKG + [f"{API}/Package.swift"])
    assert not check_tool.package_only(PKG + APP) and not check_tool.package_only([]) and not check_tool.package_only(["fichero/fichero-notes.md"])
    assert check_tool.packages_of(PKG + [f"{API}/x"] + APP) == [API, CORE]


def test_a_package_only_diff_runs_no_app_build_and_an_app_diff_still_does(tree, monkeypatch):
    assert check_tool.build(tree, PKG, CFG) == {"ok": True, "skipped": True, "results": []}
    ran = []
    monkeypatch.setattr(check_tool, "_build_one", lambda *a, **k: ran.append(a) or {"ok": True, "results": []})
    monkeypatch.setattr(check_tool, "_side_by_side", lambda cfg: False)
    check_tool.build(tree, APP, CFG)
    assert ran, "an app diff still builds"


def test_the_train_names_swift_core_for_a_package_diff_and_no_build():
    names = train.names_for(PKG, ("fichero/",), lambda f: False)
    assert "swift-core" in names and "build" not in names and "swift-tests" not in names
    assert "build" in train.names_for(APP, ("fichero/",), lambda f: False)
    assert train.RUNG_ORDER.index("swift-core") > train.RUNG_ORDER.index("swift-tests")
    assert "swift-core" not in train.SWIFT_CHAIN
    assert train.area_of(PKG, ("fichero/",), {}) == "other" and train.area_of(APP, ("fichero/",), {}) == "app"


def test_the_hosted_run_is_tried_first_and_only_for_the_changed_package(tree, monkeypatch):
    seen = []
    green = {"ok": True, "skipped": False, "runner": "github", "results": []}
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: pytest.fail("the Mac was used"))
    assert check_tool.swift_core(tree, PKG, CFG, hosted=lambda pk: seen.append(pk) or green) is green
    assert seen == [[CORE]]


def test_a_package_only_diff_that_could_not_run_anywhere_is_red_not_ok(tree):
    r = check_tool.swift_core(tree, PKG, check_tool.Config(), hosted=lambda pk: None)
    assert r["ok"] is False and r["not_run"] is True
    mixed = check_tool.swift_core(tree, PKG + APP, check_tool.Config(), hosted=lambda pk: None)
    assert mixed["ok"] is True and mixed["skipped"] is True, "an app diff has the app build beside it"


def test_a_runner_that_cannot_run_a_package_only_diff_is_red(tree, monkeypatch):
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "routed", lambda cfg, *a, **k: cfg)
    assert check_tool.swift_core(tree, PKG, CFG)["ok"] is False
    assert check_tool.swift_core(tree, PKG + APP, CFG)["ok"] is True


def test_run_core_maps_the_run_to_a_row_and_none_means_the_mac(monkeypatch):
    cfg = check_tool.Config(actions=("swift-core",))
    calls = []
    monkeypatch.setattr(actions, "lane_branch", lambda *a: "lane")
    monkeypatch.setattr(actions, "fetch_swift", lambda *a, **k: calls.append(a) or {"state": "red", "run": 7})
    r = hosted_compile.run_core(".", "h" * 40, cfg, lambda: "", "lane", "integration", [CORE])
    assert r["ok"] is False and r["runner"] == "github" and calls[0][4] == "core" and calls[0][5] == ["fichero-core"]
    monkeypatch.setattr(actions, "fetch_swift", lambda *a, **k: {"state": "none", "why": "no run"})
    assert hosted_compile.run_core(".", "h" * 40, cfg, lambda: "", "lane", "integration", [CORE]) is None
    assert hosted_compile.run_core(".", "h" * 40, check_tool.Config(), lambda: "", "lane", "integration", [CORE]) is None


def test_builder_try_accepts_swift_core_with_package_names_only():
    assert try_run.SWIFT["swift-core"] == "core"
    assert try_run.refusal("lane", "swift-core", ["fichero-core"]) == ""
    assert try_run.refusal("lane", "swift-core", []) and try_run.refusal("lane", "swift-core", ["fichero-core; rm"]) and try_run.refusal("lane", "swift-core", ["../x"])
