"""Spec: docs/contributor_manual/specs/harness/github-ci.md (ci.dependabot, ci.security-workflow, ci.test-workflow)."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]


def test_dependabot_yml_targets_integration_weekly_over_directories_that_exist():
    doc = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    assert doc["version"] == 2
    assert {u["package-ecosystem"] for u in doc["updates"]} == {"uv", "pip", "swift", "docker", "github-actions"}
    assert {u["directory"] for u in doc["updates"] if u["package-ecosystem"] == "pip"} == {"/fichero-builder", "/"}, "the builder's pyproject.toml and requirements-docs.txt"
    assert (ROOT / "fichero-builder/pyproject.toml").is_file() and (ROOT / "requirements-docs.txt").is_file()
    for u in doc["updates"]:
        assert u["target-branch"] == "integration"
        assert u["schedule"]["interval"] == "weekly"
        d = ROOT / u["directory"].lstrip("/")
        assert d.is_dir(), u["directory"]
        if u["package-ecosystem"] == "swift":
            assert (d / "Package.swift").is_file(), u["directory"]


def _workflow(name):
    doc = yaml.safe_load((ROOT / ".github/workflows" / name).read_text())
    doc["on"] = doc.pop(True, doc.get("on"))  # YAML reads a bare `on` as True
    return doc


def test_security_workflow_runs_on_prs_and_nightly_reuses_the_rungs_scanner_and_adds_codeql():
    doc = _workflow("security.yml")
    assert set(doc["on"]) >= {"pull_request", "schedule"}
    assert doc["on"]["pull_request"]["branches"] == ["integration"]
    text = (ROOT / ".github/workflows/security.yml").read_text()
    assert "scripts/security_scan_run.py" in text
    assert 'sec["pins"]' in text and 'sec.get("osv"' in text and "uv tool install" in text and "install_security_tools" not in text
    assert 'if result["refused"]' in text
    assert {m["language"] for m in doc["jobs"]["codeql"]["strategy"]["matrix"]["include"]} == {"python"}, "Swift waits for a runner with Xcode 27"
    assert "Xcode 27" in text, "the matrix says why Swift is out"


def test_test_workflow_runs_on_prs_to_integration_report_only_with_a_cached_uv_engine_job_and_a_swift_job():
    doc = _workflow("tests.yml")
    assert doc["on"]["pull_request"]["branches"] == ["integration"]
    assert set(doc["on"]["push"]["branches"]) == {"lane-*", "train/**"}, "lane and merge-train pushes run it; integration runs hourly (#8091)"
    jobs = doc["jobs"]
    assert set(jobs) == {"changes", "engine", "engine-macos", "contracts", "cli-mcp", "builder", "swift", "floor-probe", "train-gate"}
    tiers = ("engine", "engine-macos", "contracts", "cli-mcp", "builder")
    assert all("train/" in jobs[n]["continue-on-error"] for n in tiers), "report-only except on a train branch"
    assert jobs["swift"]["continue-on-error"] is True and jobs["floor-probe"]["continue-on-error"] is True, "hosted Swift jobs start as report, never required"
    assert "enable-cache: true" in (ROOT / ".github/workflows/tests.yml").read_text()


def _steps(job):
    return {s.get("name", ""): s for s in job["steps"]}


def test_each_python_tier_is_its_own_job_with_cached_uv_and_the_engine_job_keeps_the_steps_the_builder_reads():
    """ci.python-tiers: a red names its tier; ci.builder-reads-actions reads `engine`'s `Spec guards` and `Unit tests` steps."""
    jobs = _workflow("tests.yml")["jobs"]
    runs = {name: " ".join(s.get("run", "") for s in j["steps"]) for name, j in jobs.items()}
    assert {"Spec guards", "Unit tests"} <= set(_steps(jobs["engine"])) and "scripts/ci_shard_tests.py tests/unit" in runs["engine"]
    assert "pytest tests/contracts" in runs["contracts"]
    assert "ci_shard_tests.py tests ${{ matrix.shard }} 3 --by-count" in runs["builder"] and "python -m pytest $paths -q" in runs["builder"]
    assert _steps(jobs["builder"])["Builder tests"]["working-directory"] == "fichero-builder"
    assert jobs["builder"]["strategy"]["matrix"]["shard"] == [1, 2, 3] and jobs["builder"]["strategy"]["fail-fast"] is False
    assert "pytest fichero-cli/tests fichero-mcp/tests" in runs["cli-mcp"] and "-m 'not macos_only'" in runs["cli-mcp"]
    assert _steps(jobs["cli-mcp"])["CLI and MCP tests"]["env"]["PYTHONPATH"] == "fichero-server/src:fichero-cli/src:fichero-mcp/src"
    assert set(jobs["train-gate"]["needs"]) == {"engine", "engine-macos", "contracts", "cli-mcp", "builder", "swift"}, "every Python tier reaches train-gate"
    import tomllib
    history = tomllib.loads((ROOT / "fichero-builder" / "pyproject.toml").read_text())["project"]["optional-dependencies"]["history"]
    assert all(f"--with '{req}'" in runs["builder"] for req in history), "the history index's tests need the builder's history extra"
    for name in ("engine", "engine-macos", "contracts", "cli-mcp", "builder"):
        uv = next(s for s in jobs[name]["steps"] if s.get("uses", "").startswith("astral-sh/setup-uv"))
        # #9184: the all-extras tiers pull ~3.3 GB of CUDA wheels; that one cache evicted the Swift caches under the 10 GB repo cap
        assert uv["with"]["enable-cache"] is (name == "builder"), name
        tier = {"builder": "builder", "cli-mcp": "cli"}.get(name, "engine")
        mac = (" && (github.event_name != 'push' || startsWith(github.ref, 'refs/heads/train/')) && !inputs.python_only"
               " && github.event.schedule != '17 * * * *'") if name == "engine-macos" else ""  # never on a lane push or the hourly Python run
        assert jobs[name]["if"] == f"needs.changes.outputs.{tier} == 'true'{mac}", f"{name} runs on every trigger, a train branch only when its diff touches the tier"


def test_the_swift_job_selects_its_xcode_says_not_run_without_it_caches_by_package_resolved_and_skips_lane_pushes():
    """ci.swift-on-actions: the app scheme's build and unit tests (never the UI plans), on the newest macOS runner."""
    swift = _workflow("tests.yml")["jobs"]["swift"]
    assert swift["if"].startswith("needs.changes.outputs.swift == 'true' && (github.event_name != 'push' || startsWith(github.ref, 'refs/heads/train/'))"), "the Macs own Swift for lane checks"
    assert swift["runs-on"] == "xcode-27", "the only hosted image with Xcode 27 (hosted.swift-job-on-xcode-27)"
    steps = _steps(swift)
    assert "SWIFT_JOB_START" in steps["Start the memory sampler"]["run"]
    summary = steps["Minutes and peak memory"]
    assert summary["if"] == "always()" and "GITHUB_STEP_SUMMARY" in summary["run"] and "peak memory" in summary["run"]
    select = steps["Select Xcode"]["run"]
    assert "xcode-select -s" in select and "Swift NOT RUN" in select and "exit 0" in select and "available=false" in select
    gated = [s for s in swift["steps"] if s.get("name") not in ("Select Xcode", "Start the memory sampler", "Minutes and peak memory", None)]
    assert gated and all(s["if"] == "steps.xcode.outputs.available == 'true'" for s in gated), "no Xcode: the rest is skipped, not red"
    cache = steps["DerivedData and SwiftPM cache"]
    assert cache["uses"].startswith("actions/cache/restore@") and "swiftpm/Package.resolved" in cache["with"]["key"], "restore only: the save is capped (#8489)"
    assert cache["continue-on-error"] is True and cache["timeout-minutes"] <= 10, "a cache fault is a cold build, not a red (#8309)"
    assert {".ci/DerivedData", ".ci/SourcePackages"} <= set(cache["with"]["path"].split())
    build, test = steps["Build (scheme Dev Local, macOS)"]["run"], steps["Swift unit tests"]["run"]
    assert '-scheme "Fichero (Dev Local)"' in build and "-testPlan fichero " in build
    assert "-only-testing:FicheroTests" in test and "UITests" not in test.replace("-only-testing:FicheroTests", "")


def test_xcode_cloud_scripts_never_start_python():
    """ci.xcode-cloud-swift-only: every ci_scripts/ file Xcode Cloud runs skips the engine and starts no Python interpreter."""
    scripts = sorted((ROOT / "fichero" / "ci_scripts").glob("ci_*.sh"))
    assert [p.name for p in scripts] == ["ci_post_clone.sh", "ci_pre_xcodebuild.sh"]
    pre = (ROOT / "fichero" / "ci_scripts" / "ci_pre_xcodebuild.sh").read_text()
    # the test host is signed without the one restricted key, for the test build only, and only on Xcode Cloud
    assert "build-for-testing|test-without-building)" in pre and "Delete :keychain-access-groups" in pre
    assert "fichero/fichero/Fichero.entitlements" in pre and "/usr/libexec/PlistBuddy" in pre
    import plistlib
    committed = plistlib.loads((ROOT / "fichero" / "fichero" / "Fichero.entitlements").read_bytes())
    assert "keychain-access-groups" in committed, "the committed file keeps it: only Xcode Cloud's test build drops it"
    for p in scripts:
        code = "\n".join(ln for ln in p.read_text().splitlines() if not ln.lstrip().startswith("#"))
        assert not any(w in code for w in ("python", "pip ", "uv ", "briefcase", "pytest")), p
        assert p.stat().st_mode & 0o111, f"{p.name} must be executable for Xcode Cloud to run it"


def test_the_python_tiers_run_on_linux_with_the_unit_tier_in_thirty_six_shards_and_macos_runs_only_the_macos_only_tests():
    """ci.python-tiers: Linux runs everything but `macos_only` (the unit tier as thirty-six shards that together are the whole tier,
    each inside 15 minutes, the spec guards once, from the repo root); engine-macos runs exactly the `macos_only` tests on a
    macOS runner, or says NOT RUN with the reason when the engine does not install there. Every engine job is on the
    engine's Python (3.12), and every pytest run has a per-test timeout and names its failures."""
    jobs = _workflow("tests.yml")["jobs"]
    for name in ("engine", "contracts", "cli-mcp", "builder"):
        assert jobs[name]["runs-on"] == "ubuntu-latest", name
    engine = jobs["engine"]
    assert engine["strategy"]["matrix"]["shard"] == list(range(1, 37)) and engine["strategy"]["fail-fast"] is False
    assert engine["name"] == "engine (${{ matrix.shard }}/36)" and engine["timeout-minutes"] <= 15
    steps = _steps(engine)
    assert steps["Spec guards"]["if"] == "matrix.shard == 1", "the guards run once, not in every shard"
    assert "working-directory" not in steps["Spec guards"], "the guards scan docs/ from the repo root (run 45666948572)"
    assert "for g in scripts/check_spec_*.py" in steps["Spec guards"]["run"] and "--project fichero-server" in steps["Spec guards"]["run"]
    assert steps["Unit tests"]["if"] == "${{ !cancelled() }}", "a red guard still lets the shard's tests run"
    assert "ci_shard_tests.py tests/unit ${{ matrix.shard }} 36" in steps["Unit tests"]["run"]
    assert "-m 'not macos_only'" in steps["Unit tests"]["run"] and "-m 'not macos_only'" in _steps(jobs["contracts"])["Contract tests"]["run"]
    for name, step in (("engine", "Unit tests"), ("contracts", "Contract tests"), ("engine-macos", "macOS-only tests")):
        run = _steps(jobs[name])[step]["run"]
        assert "--timeout=300" in run and "--timeout-method=thread" in run and "-rfE" in run, name
    for name in ("engine", "engine-macos", "contracts"):
        assert "uv sync --frozen --all-extras" in _steps(jobs[name])["Install the engine"]["run"], name
        uv = next(s for s in jobs[name]["steps"] if s.get("uses", "").startswith("astral-sh/setup-uv"))
        assert uv["with"]["python-version"] == "3.12", name
    for name in ("engine", "contracts"):
        assert _steps(jobs[name])["Install the engine"]["run"] == "uv sync --frozen --all-extras", name
        # the bundle's own requires on top, pinned by the lock, as scripts/setup_venv.sh does (spaCy's language models)
        bundle = _steps(jobs[name])["Install the bundle's own requires"]["run"]
        assert '["tool"]["briefcase"]["app"]["fichero_server"]["requires"]' in bundle and "uv export --frozen" in bundle, name
        assert 'uv pip install -c "$RUNNER_TEMP/lock-constraints.txt" -r "$RUNNER_TEMP/bundle-requires.txt"' in bundle, name
        names = [s.get("name") for s in jobs[name]["steps"]]
        assert names.index("Install the bundle's own requires") == names.index("Install the engine") + 1, name
    mac = jobs["engine-macos"]
    assert mac["runs-on"] == "${{ matrix.os }}" and mac["strategy"]["matrix"]["os"] == ["macos-15", "macos-26"], "a result on Sequoia and on 26"
    assert mac["strategy"]["fail-fast"] is False and mac["name"] == "engine-macos (${{ matrix.os }})"
    assert mac["continue-on-error"].startswith("${{ matrix.os != 'macos-26' ||"), "the Sequoia leg is report-only on every branch"
    assert "-m macos_only" in _steps(mac)["macOS-only tests"]["run"]
    install = _steps(mac)["Install the engine"]
    assert "NOT RUN" in install["run"] and "exit 0" in install["run"] and "available=false" in install["run"]
    assert _steps(mac)["macOS-only tests"]["if"] == "steps.install.outputs.available == 'true'", "no install: the tests are skipped, not red"


def test_the_shards_together_are_the_whole_unit_tier_each_entry_once():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ci_shard_tests", ROOT / "scripts" / "ci_shard_tests.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    items = mod.entries(ROOT / "fichero-server" / "tests" / "unit")
    shards = mod.shards(items, 36)
    flat = [p for s in shards for p in s]
    assert sorted(flat) == sorted(p for p, _ in items) and len(flat) == len(set(flat))
    assert all(shards), "no shard is empty"
    assert {p for p, _ in items} == {str(p) for p in mod.scan_rglob(ROOT / "fichero-server" / "tests" / "unit", "test_*.py")
                                       if "__pycache__" not in p.parts}, "every test file once"
    weight = dict(items)
    loads = [sum(weight[p] for p in s) for s in shards]
    shared = [x for x, s in zip(loads, shards) if len(s) > 1]
    assert max(shared) <= 1.1 * min(loads), f"the shards are even by recorded duration: {loads}"
    assert all(x >= min(loads) for x, s in zip(loads, shards) if len(s) == 1), "a shard of one file is one too heavy to share"
    assert mod.shards([("a", 5), ("b", 3), ("c", 2), ("d", 1)], 2) == [["a", "d"], ["b", "c"]], "largest first, to the lightest shard, a tie to the lowest"


def test_a_file_weighs_its_recorded_test_times_plus_the_noise_floor_per_test_and_a_missing_baseline_is_refused(tmp_path):
    """ci.python-tiers: the stored timings are the perf ratchet's `test::` rows (tests/perf_baseline.json), which hold every test
    at or above its noise floor; a test with no row ran under it, so each `def test_` adds the floor and each row its time."""
    import importlib.util
    import json

    import pytest
    spec = importlib.util.spec_from_file_location("ci_shard_tests", ROOT / "scripts" / "ci_shard_tests.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    unit = tmp_path / "tests" / "unit"
    (unit / "a").mkdir(parents=True)
    (unit / "a" / "test_slow.py").write_text("def test_one():\n    pass\n\ndef test_two():\n    pass\n")
    (unit / "test_fast.py").write_text("async def test_x():\n    pass\n")
    (unit / "test_none.py").write_text("x = 1\n")
    with pytest.raises(FileNotFoundError):
        mod.entries(unit)
    assert dict((str(__import__("pathlib").Path(p).relative_to(unit)), w) for p, w in mod.entries(unit, by_count=True)) == {
        "a/test_slow.py": 2 * mod.NOISE_FLOOR_MS, "test_fast.py": mod.NOISE_FLOOR_MS, "test_none.py": mod.NOISE_FLOOR_MS}, \
        "--by-count: the count of tests alone, asked for by name, never a fallback for a missing baseline"
    (tmp_path / "tests" / "perf_baseline.json").write_text(json.dumps({
        "test::tests/unit/a/test_slow.py::test_one": {"ms": 1000.0},
        "test::tests/unit/a/test_slow.py::test_two[p]": {"ms": 500.0},
        "test::tests/integration/test_slow.py::test_one": {"ms": 9000.0},
        "mem::session::tests/unit": {"mb": 1.0},
    }))
    floor = mod.NOISE_FLOOR_MS
    assert floor == 25.0
    assert dict((str(__import__("pathlib").Path(p).relative_to(unit)), w) for p, w in mod.entries(unit)) == {
        "a/test_slow.py": 1500.0 + 2 * floor, "test_fast.py": floor, "test_none.py": floor}


def test_apple_only_dependencies_carry_a_darwin_marker_so_the_lock_syncs_on_linux():
    """ci.python-tiers: PyObjC has no Linux wheel; unmarked, `uv sync --frozen --all-extras` fails on a Linux runner."""
    import tomllib
    project = tomllib.loads((ROOT / "fichero-server" / "pyproject.toml").read_text())["project"]
    deps = [*project["dependencies"], *(d for ds in project["optional-dependencies"].values() for d in ds)]
    apple = [d for d in deps if d.lower().startswith(("pyobjc", "mlx", "coremltools"))]
    assert apple and all("sys_platform == 'darwin'" in d for d in apple), apple
    lock = tomllib.loads((ROOT / "fichero-server" / "uv.lock").read_text())
    for pkg in lock["package"]:
        if pkg["name"] == "fichero-server":
            for d in pkg["metadata"]["requires-dist"]:
                if d["name"].startswith("pyobjc"):
                    assert "sys_platform == 'darwin'" in d.get("marker", ""), d


def test_macos_only_is_a_registered_marker_that_skips_off_darwin_with_its_reason(monkeypatch):
    import tomllib
    markers = tomllib.loads((ROOT / "fichero-server" / "pyproject.toml").read_text())["tool"]["pytest"]["ini_options"]["markers"]
    assert any(m.startswith("macos_only") for m in markers)
    text = (ROOT / "fichero-server" / "tests" / "conftest.py").read_text()
    assert 'get_closest_marker("macos_only")' in text and 'sys.platform != "darwin"' in text and '"macOS only: "' in text


def test_a_run_the_builder_dispatches_for_a_sha_is_never_cancelled_and_only_push_runs_cancel():
    """local.ci.dispatch-never-cancelled: a workflow_dispatch with a head is grouped by that sha (a later push or dispatch of
    another sha never cancels it), names itself by the builder's key, and every testing job checks the head out; only the
    push trigger cancels the run before it on the same ref. #8091: integration's pushes share one group, so the newest sha's
    run cancels the older (five whole runs queued behind the account's job cap); a train's push is never cancelled."""
    doc = _workflow("tests.yml")
    inputs = doc["on"]["workflow_dispatch"]["inputs"]
    assert inputs["head"]["default"] == "" and inputs["key"]["default"] == "", "a person's dispatch needs neither"
    conc = doc["concurrency"]
    assert conc["group"] == ("${{ github.event_name == 'workflow_dispatch' && format('tests-sha-{0}', inputs.head || github.sha) || "
                             "github.event_name == 'schedule' && format('tests-nightly-{0}', github.run_id) || format('tests-{0}', github.ref) }}")
    assert conc["cancel-in-progress"] == "${{ github.event_name == 'push' && !startsWith(github.ref, 'refs/heads/train/') }}", (
        "a push to integration or a lane cancels the run before it on that ref; a train/** push and a dispatch never")
    builder_run = next(s["run"] for s in doc["jobs"]["builder"]["steps"] if "run" in s)
    lock = (ROOT / "fichero-server/uv.lock").read_text()
    pinned = re.search(r'name = "ruff"\nversion = "([^"]+)"', lock).group(1)
    assert f"--with ruff=={pinned}" in builder_run, "the builder tests call ruff: pinned to uv.lock's version"
    assert doc["run-name"] == "${{ inputs.key && format('tests {0}', inputs.key) || '' }}", "empty: GitHub's own name"
    for name in ("changes", "engine", "engine-macos", "contracts", "cli-mcp", "builder", "swift"):
        checkout = next(s for s in doc["jobs"][name]["steps"] if s.get("uses", "").startswith("actions/checkout"))
        assert checkout.get("with", {}).get("ref") == "${{ inputs.head || (github.event_name == 'schedule' && 'integration' || '') }}", \
            f"{name}: the dispatched head, the nightly's integration tip, else the event's own commit"


def test_integration_pushes_run_the_python_tiers_and_swift_and_engine_macos_run_nightly_on_integration():
    """#8091: a push to integration (or a lane) runs only the Python tiers; Swift and engine-macos run on train/**, pull requests,
    dispatch and a nightly schedule that checks out integration's tip, so their drift is caught daily."""
    doc = _workflow("tests.yml")
    assert doc["on"]["schedule"] == [{"cron": "0 6 * * *"}, {"cron": "17 * * * *"}], "nightly, 02:00 Atlantic; hourly Python on integration"
    assert "integration" not in doc["on"]["push"]["branches"], "integration moves faster than a run: hourly, never per push (#8091)"
    assert doc["on"]["workflow_dispatch"]["inputs"]["python_only"] == {"description": doc["on"]["workflow_dispatch"]["inputs"]["python_only"]["description"],
                                                                        "type": "boolean", "default": False}
    for name in ("swift", "engine-macos"):
        assert "!inputs.python_only && github.event.schedule != '17 * * * *'" in doc["jobs"][name]["if"], f"{name}: never on the hourly Python run"
    jobs = doc["jobs"]
    mac_gate = "(github.event_name != 'push' || startsWith(github.ref, 'refs/heads/train/'))"
    assert jobs["swift"]["if"].startswith("needs.changes.outputs.swift == 'true' && " + mac_gate)
    assert jobs["engine-macos"]["if"].startswith("needs.changes.outputs.engine == 'true' && " + mac_gate)
    assert "refs/heads/integration" not in jobs["swift"]["if"] + jobs["engine-macos"]["if"], "never on an integration push"
    for name in ("engine", "contracts", "cli-mcp", "builder"):
        assert "github.event_name" not in jobs[name]["if"], f"{name}: the Python tiers run on every trigger, the nightly included"
    checkout = next(s for s in jobs["changes"]["steps"] if s.get("uses", "").startswith("actions/checkout"))
    assert "github.event_name == 'schedule' && 'integration'" in checkout["with"]["ref"], "the nightly tests integration, not main"


def test_the_floor_probe_is_started_by_hand_with_floor_and_platform_changes_no_file_and_never_fails_the_run():
    """hosted.floor-probe-job: inputs on workflow_dispatch; the deployment target is a build setting; a report-only job on xcode-27."""
    doc = _workflow("tests.yml")
    inputs = doc["on"]["workflow_dispatch"]["inputs"]
    assert {"floor", "platform"} <= set(inputs) and inputs["platform"]["options"] == ["macos", "ios-simulator"]
    assert inputs["floor"]["type"] == "choice" and inputs["floor"]["options"] == ["none", "15.0", "14.0", "26.0", "18.0"], "a fixed list, never free text"
    probe = doc["jobs"]["floor-probe"]
    assert probe["runs-on"] == "xcode-27" and probe["continue-on-error"] is True
    assert probe["if"] == "github.event_name == 'workflow_dispatch' && inputs.floor != 'none'", "no probe unless a person gives a floor"
    assert "floor-probe" not in doc["jobs"]["train-gate"]["needs"]
    run = _steps(probe)["Compile at the floor"]["run"]
    assert "MACOSX_DEPLOYMENT_TARGET=$FLOOR" in run and "IPHONEOS_DEPLOYMENT_TARGET=$FLOOR" in run and "project.pbxproj" not in run
    assert all("${{" not in s.get("run", "") for s in probe["steps"]), "an input reaches a script only through env"
    assert "|| true" in run and "scripts/floor_probe.py" in _steps(probe)["Count what is missing"]["run"]


def test_no_hosted_job_touches_the_project_file_a_scheme_or_package_resolved():
    text = (ROOT / ".github/workflows/tests.yml").read_text()
    code = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    assert "pbxproj" not in code and ".xcscheme" not in code, "build settings go on the command line"
    assert "git add" not in code and "git commit" not in code


def test_swift_packages_behind_workflow_is_weekly_resolves_the_project_and_only_files_an_issue():
    doc = _workflow("swift-packages-behind.yml")
    assert doc["on"]["schedule"] and "workflow_dispatch" in doc["on"]
    assert doc["permissions"] == {"contents": "read", "issues": "write"}, "it cannot write to the repository"
    text = (ROOT / ".github/workflows/swift-packages-behind.yml").read_text()
    code = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    assert "-resolvePackageDependencies" in code and "scripts/swift_packages_behind.py" in code
    assert 'title="Swift packages behind"' in code and "gh issue edit" in code and "gh issue create" in code
    assert "git add" not in code and "git commit" not in code and "pull-requests" not in code
    key = re.search(r'^SWIFT_KEY = "([^"]+)"', (ROOT / "fichero-builder/fichero_builder/deps_weekly.py").read_text(), re.M).group(1)
    assert f'echo "{key}"' in code, "the issue body starts with the key the builder's part_swift reads"


def test_no_workflow_enables_auto_merge():
    for f in sorted((ROOT / ".github/workflows").glob("*.yml")):
        code = "\n".join(ln for ln in f.read_text().splitlines() if not ln.lstrip().startswith("#"))
        assert "--auto" not in code and "enable-auto-merge" not in code and "enablePullRequestAutoMerge" not in code, f.name


def test_swift_packages_behind_script_lists_a_pin_below_its_newest_tag_and_a_major_as_not_allowed():
    import importlib.util

    spec = importlib.util.spec_from_file_location("swift_packages_behind", ROOT / "scripts/swift_packages_behind.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    resolved = (
        '{"pins": [{"identity": "a", "location": "u/a", "state": {"version": "1.2.0"}},'
        ' {"identity": "b", "location": "u/b", "state": {"version": "4.5.2"}},'
        ' {"identity": "c", "location": "u/c", "state": {"version": "2.0.0"}},'
        ' {"identity": "d", "location": "u/d", "state": {"branch": "main"}}]}'
    )
    tags = {
        "u/a": "x\trefs/tags/1.2.0\nx\trefs/tags/1.4.1\nx\trefs/tags/1.5.0-beta.1\nx\trefs/tags/1.4.1^{}\n",
        "u/b": "x\trefs/tags/v4.5.2\nx\trefs/tags/v5.2.0\n",
        "u/c": "x\trefs/tags/2.0.0\n",
    }
    rows = mod.behind_rows(mod.read_pins(resolved), lambda loc: mod.stable_versions(tags[loc]))
    assert rows == [("a", "1.2.0", "1.4.1", "1.4.1"), ("b", "4.5.2", "", "5.2.0")]
    assert "| b | 4.5.2 | none | 5.2.0 |" in mod.table(rows)
    assert mod.table([]) == ""


def test_dependabot_swift_entry_ignores_the_generator_versions_above_the_package_swift_cap():
    doc = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    swift = next(u for u in doc["updates"] if u["package-ecosystem"] == "swift")
    ignore = next(i for i in swift["ignore"] if i["dependency-name"] == "swift-openapi-generator")
    manifest = (ROOT / swift["directory"].lstrip("/") / "Package.swift").read_text()
    assert '"1.6.0"..<"1.13.0"' in manifest
    assert ignore["versions"] == [">=1.13.0"]


def test_dependabot_swift_entry_ignores_generator_majors():
    doc = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    swift = next(u for u in doc["updates"] if u["package-ecosystem"] == "swift")
    assert {"dependency-name": "swift-openapi-generator", "update-types": ["version-update:semver-major"]} in swift["ignore"]


def test_dependabot_uv_entry_ignores_duckdb_majors_while_duckdb_is_pinned_below_2():
    doc = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    uv = next(u for u in doc["updates"] if u["package-ecosystem"] == "uv" and u["directory"] == "/fichero-server")
    assert {"dependency-name": "duckdb", "update-types": ["version-update:semver-major"]} in uv["ignore"]


def test_no_workflow_runs_on_pull_request_with_a_secret_dependabot_cannot_read():
    for wf in (ROOT / ".github/workflows").glob("*.yml"):
        text = wf.read_text()
        triggers = yaml.safe_load(text).get(True, {})
        assert not ("pull_request" in triggers and "secrets.CLAUDE_CODE_OAUTH_TOKEN" in text), wf.name


def test_python_check_deals_the_head_paths_to_as_few_legs_as_its_size_needs(tmp_path):
    """#8091 (the checks' Python rung on hosted Linux): the plan job deals the head's paths, dirs file by file, by test count to
    legs of about PER_SHARD tests (at most MAX_SHARDS), every file once; a base leg only when files are owed; an absent path is kept."""
    import importlib.util
    import json
    spec = importlib.util.spec_from_file_location("ci_shard_tests", ROOT / "scripts" / "ci_shard_tests.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pkg = tmp_path / "fichero-builder" / "tests"
    pkg.mkdir(parents=True)
    for i in range(10):
        (pkg / f"test_{i}.py").write_text("def test_a():\n    pass\n" * (i + 1))
    (pkg / "helper.py").write_text("def test_not_a_test_file(): pass\n")
    one = mod.plan(tmp_path, ["fichero-builder/tests"], [], per_shard=100)
    assert one == {"include": [{"mode": "head", "shard": 1, "of": 1, "files": " ".join(f"fichero-builder/tests/test_{i}.py" for i in range(10))}]}
    many = mod.plan(tmp_path, ["fichero-builder/tests", "fichero-server/tests/gone/test_gone.py"], ["fichero-server/tests/x/test_new.py"], per_shard=20, max_shards=3)
    base, *heads = many["include"]
    assert base == {"mode": "base", "shard": 0, "of": 0, "files": "fichero-server/tests/x/test_new.py"}
    files = [f for h in heads for f in h["files"].split()]
    assert len(heads) == 3 and all(h["of"] == 3 for h in heads), "56 tests at 20 a leg is capped at 3 legs"
    assert sorted(files) == sorted([*(f"fichero-builder/tests/test_{i}.py" for i in range(10)), "fichero-server/tests/gone/test_gone.py"]), "every file once"
    assert mod.plan(tmp_path, [], [])["include"] == [{"mode": "head", "shard": 1, "of": 1, "files": ""}], "never an empty matrix"
    assert json.loads(json.dumps(many)) == many


def test_python_check_plans_with_its_own_script_and_runs_one_job_per_planned_leg():
    """The plan job reads scripts/ from this workflow's own commit (the pinned land branch), never the batch's; the legs come from it."""
    doc = _workflow("python-check.yml")
    plan, py = doc["jobs"]["plan"], doc["jobs"]["python"]
    own, head = [s for s in plan["steps"] if s.get("uses", "").startswith("actions/checkout")]
    assert "ref" not in own.get("with", {}) and "/scripts/" in own["with"]["sparse-checkout"], "the workflow's commit"
    assert head["with"]["ref"] == "${{ inputs.sha }}" and head["with"]["path"] == "head"
    assert all(s["with"].get("persist-credentials") is False for s in (own, head))
    assert "ci_shard_tests.py --plan head \"$PATHS\" \"$OWED\" \"$SHARDS\"" in _steps(plan)["Deal the paths to head legs by test count"]["run"]
    assert plan["env"]["SHARDS"] == "${{ inputs.shards }}" and doc["on"]["workflow_dispatch"]["inputs"]["shards"]["default"] == "0"
    assert "Check the inputs" in _steps(plan), "the inputs are checked before any path is listed"
    assert py["needs"] == "plan" and py["strategy"]["matrix"] == "${{ fromJSON(needs.plan.outputs.matrix) }}" and py["strategy"]["fail-fast"] is False
    assert py["env"]["LEG"] == "${{ matrix.files }}" and doc["permissions"] == {"contents": "read"}


def test_swift_yml_runs_integration_pushes_report_only_on_free_xcode_27_one_group_never_cancelled_and_three_modes():
    """hosted.swift-on-integration (#8091): free hosted Swift beside the Macs; at most 1 running + 1 pending job for integration."""
    doc = _workflow("swift.yml")
    text = (ROOT / ".github/workflows/swift.yml").read_text()
    assert doc["on"]["push"] == {"branches": ["integration"], "paths": ["fichero/**", ".github/workflows/swift.yml"]}
    inputs = doc["on"]["workflow_dispatch"]["inputs"]
    assert inputs["mode"]["options"] == ["compile", "tests", "ios-sim"] and inputs["mode"]["type"] == "choice"
    assert doc["concurrency"]["cancel-in-progress"] is False and "format('swift-{0}', github.ref)" in doc["concurrency"]["group"]
    assert doc["permissions"] == {"contents": "read"}
    job = doc["jobs"]["swift"]
    assert job["runs-on"] == "xcode-27" and not re.search(r"runs-on:.*xlarge", text.replace("# the standard image, free on a public repo; NEVER an -xlarge runner (billed)", "")), "the free standard runner only"
    assert job["continue-on-error"] == "${{ github.event_name == 'push' }}", "a push is report-only; a try's dispatch must say red when red"
    assert "secrets." not in text and "deploy" not in " ".join(s.get("run", "") for s in job["steps"])
    steps = _steps(job)
    assert "Swift NOT RUN" in steps["Select Xcode"]["run"] and "exit 0" in steps["Select Xcode"]["run"]
    assert steps["DerivedData and SwiftPM cache"]["with"]["path"].split() == [".ci/DerivedData", ".ci/SourcePackages"]
    assert "env.MODE" in steps["DerivedData and SwiftPM cache"]["with"]["key"], "one cache per mode"
    assert "generic/platform=iOS Simulator" in steps["Build"]["run"] and "build-for-testing" in steps["Build"]["run"]
    tests = steps["Swift unit tests"]
    assert tests["if"].endswith("env.MODE == 'tests'") and "^FicheroTests(/[A-Za-z_][A-Za-z0-9_]*){0,2}" in tests["run"], "a worker's ids are checked"
    assert "${{ inputs.only }}" not in tests["run"], "the input reaches the shell through env only, never inlined"
    assert any(s.get("uses", "").startswith("actions/cache/save") and s["if"].startswith("always()") for s in job["steps"])


# #8489: 18 of swift.yml's last 30 runs died "No space left on device" while the DerivedData cache restored: the entry held
# CompilationCache.noindex, whose sparse store tar writes back in full. Each hosted Swift build job frees the disk first, builds
# without the compilation cache, never saves that store, reads only the new-prefix entries, saves at most 8 GB, leaves a verdict.
_SWIFT_BUILD_JOBS = [("swift.yml", "swift", "swift2-"), ("tests.yml", "swift", "swift2-"), ("swift-shards.yml", "build", "shards2-")]


def _cache_steps(job):
    return [(i, s) for i, s in enumerate(job["steps"]) if s.get("uses", "").startswith("actions/cache")]


def test_hosted_swift_jobs_build_without_the_compilation_cache_and_read_only_new_prefix_entries():
    for name, job_id, prefix in _SWIFT_BUILD_JOBS:
        job = _workflow(name)["jobs"][job_id]
        builds = [s["run"] for s in job["steps"] if "xcodebuild build" in s.get("run", "")]
        assert builds, f"{name}: a build step"
        for run in builds:
            assert "COMPILATION_CACHE_ENABLE_CACHING=NO" in run and "COMPILATION_CACHE_ENABLE_CACHING=YES" not in run, f"{name}: compilation caching off"
        caches = _cache_steps(job)
        assert caches, f"{name}: a cache step"
        for _, s in caches:
            keys = [s["with"]["key"]] + s["with"].get("restore-keys", "").splitlines()
            assert all(k.startswith(prefix) for k in keys), f"{name}: every key and restore-key starts {prefix!r}: {keys}"


def test_hosted_swift_jobs_free_the_disk_before_the_cache_restores():
    script = (ROOT / "scripts/ci_free_disk.sh").read_text()
    assert "Library/Android" in script and "simctl runtime delete" in script and "keep-simulators" in script and "pwd -P" in script
    assert "exit 0" in script, "best effort: the clean-up never fails the job"
    assert 'CI_FREE_DISK_MIN_GB:-30' in script, "#9184: a runner that already has 30 GB free skips the 2-3 minute clean-up"
    for name, job_id, _ in _SWIFT_BUILD_JOBS:
        steps = _workflow(name)["jobs"][job_id]["steps"]
        free = [i for i, s in enumerate(steps) if "scripts/ci_free_disk.sh" in s.get("run", "")]
        assert free, f"{name}: calls scripts/ci_free_disk.sh"
        assert free[0] < min(i for i, _ in _cache_steps({"steps": steps})), f"{name}: the disk is freed before the first cache step"
        run = steps[free[0]]["run"]
        # a try's head may predate the script (run 51403365155 failed "No such file or directory"): the workflow's own commit has it
        assert "git show FETCH_HEAD:scripts/ci_free_disk.sh" in run and '"$GITHUB_SHA"' in run, f"{name}: falls back to the workflow's commit"


def test_hosted_swift_jobs_never_save_the_compilation_cache_store_and_cap_the_entry_at_8_gb():
    for name, job_id, _ in _SWIFT_BUILD_JOBS:
        steps = _workflow(name)["jobs"][job_id]["steps"]
        combined = [s.get("name", s["uses"]) for s in steps if s.get("uses", "").startswith("actions/cache@")]
        assert not combined, f"{name}: the combined actions/cache saves after the job, past the 8 GB cap: {combined}"
        saves = [(i, s) for i, s in enumerate(steps) if s.get("uses", "").startswith("actions/cache/save")]
        assert saves, f"{name}: an explicit save"
        for i, save in saves:
            before = [s for s in steps[:i] if "CompilationCache.noindex" in s.get("run", "") and "rm -rf" in s.get("run", "")]
            assert before, f"{name}: CompilationCache.noindex is removed before the save"
            capped = [s for s in steps[:i] if s.get("id") and "-le 8" in s.get("run", "") and "save=true" in s.get("run", "")]
            assert capped and f"steps.{capped[-1]['id']}.outputs.save == 'true'" in save["if"], f"{name}: the save waits for the 8 GB check"
        restores = [i for i, s in _cache_steps({"steps": steps}) if "DerivedData" in s["with"]["path"] and not s["uses"].startswith("actions/cache/save")]
        after = [s for s in steps[restores[0] + 1:] if "rm -rf .ci/DerivedData/CompilationCache.noindex" in s.get("run", "")]
        assert after, f"{name}: a restored entry's store is removed before the build"


def test_hosted_swift_jobs_upload_a_verdict_whatever_happened():
    names = {"swift.yml": "swift-verdict-", "tests.yml": "swift-verdict", "swift-shards.yml": "verdict-build"}
    for name, job_id, _ in _SWIFT_BUILD_JOBS:
        steps = _workflow(name)["jobs"][job_id]["steps"]
        writes = [s for s in steps if "verdict.json" in s.get("run", "") and s.get("if") == "always()"]
        assert writes, f"{name}: an always() step writes verdict.json"
        for v in ("green", "red-build", "infra", "cancelled"):
            assert f"v={v}" in writes[0]["run"], f"{name}: verdict {v}"
        ups = [s for s in steps if s.get("uses", "").startswith("actions/upload-artifact") and s["with"]["name"].startswith(names[name])]
        assert ups and ups[0]["if"] == "always()" and "verdict/verdict.json" in ups[0]["with"]["path"], f"{name}: the verdict artifact"
        assert not ups[0]["with"]["name"].startswith("result-"), "never a result-* name: the builder downloads those as shard results"


def test_issue_milestone_workflow_adds_no_milestone_when_opened_or_demilestoned_and_removes_it_when_milestoned():
    doc = _workflow("issue-milestone.yml")
    assert set(doc["on"]["issues"]["types"]) >= {"opened", "milestoned", "demilestoned"}
    steps = {s["name"]: s for s in doc["jobs"]["label"]["steps"]}
    add = [s for s in doc["jobs"]["label"]["steps"] if "--add-label no-milestone" in s.get("run", "")]
    rem = [s for s in doc["jobs"]["label"]["steps"] if "--remove-label no-milestone" in s.get("run", "")]
    assert len(add) == 1 and len(rem) == 1, "one add and one remove, one code path"
    assert "milestone == null" in add[0]["if"] and "milestone != null" in rem[0]["if"]
    assert "from-user" in steps and "opened" in steps["from-user"]["if"], "from-user labels only a newly opened issue"


def test_hosted_swift_cache_is_saved_right_after_the_build_and_an_integration_push_only_seeds_it():
    """#9184: a cancel after the build keeps the cache; a landing on integration builds and saves, no shard jobs; the trains restore its entries."""
    wf = _workflow("swift-shards.yml")
    names = [s.get("name", "") for s in wf["jobs"]["build"]["steps"]]
    order = [names.index(n) for n in ("Build for testing (Dev Local, macOS)", "Save DerivedData", "Enumerate and split the tests", "Pack the products")]
    assert order == sorted(order)
    assert "integration" in wf["on"]["push"]["branches"]
    skip = "${{ github.event_name != 'push' || github.ref_name != 'integration' }}"
    assert wf["jobs"]["shard"]["if"] == skip, "only a push to integration skips the shards; a train's dispatch with --ref integration runs them"
    steps = {s.get("name") or s["with"].get("name", ""): s for s in wf["jobs"]["build"]["steps"]}
    for n in ("Enumerate and split the tests", "Pack the products", "products", "shards"):
        assert steps[n]["if"] == skip, f"{n}: nothing reads it on an integration push"
    assert wf["concurrency"]["cancel-in-progress"] is False and "github.event_name == 'push'" in wf["concurrency"]["group"]
    restore = next(s for s in wf["jobs"]["build"]["steps"] if s.get("id") == "dd")["with"]["restore-keys"].splitlines()
    assert restore[1].endswith("-integration-") and restore[0].endswith("${{ env.CACHE_REF }}-")
    summary = next(s for s in wf["jobs"]["build"]["steps"] if s.get("name") == "Times")["run"]
    assert "cache warm:" in summary and "build-for-testing:" in summary


def test_the_security_workflow_keeps_no_uv_cache():
    uv = next(s for j in _workflow("security.yml")["jobs"].values() for s in j["steps"] if s.get("uses", "").startswith("astral-sh/setup-uv"))
    assert uv["with"]["enable-cache"] is False


def test_the_base_leg_is_red_only_on_a_failing_assertion_and_every_other_failure_is_not_run():
    """#8474: run the workflow's own base loop with a stub `pyt`; exit 1 is the owed red, 0 is OWED-GREEN, 2-5 are NOT RUN."""
    import subprocess
    run = _steps(_workflow("python-check.yml")["jobs"]["python"])["Run pytest"]["run"]
    loop = run[run.index("  for f in $FILES; do\n    pkg="):run.index("\nelse\n  for pkg")]
    loop = "\n".join(ln[2:] for ln in loop.splitlines())
    verdicts = {}
    for rc in (0, 1, 2, 3, 4, 5):
        script = f'pyt() {{ return {rc}; }}\nstatus=0\nFILES=fichero-builder/tests/test_x.py\n{loop}\necho "status=$status"'
        out = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True).stdout
        verdicts[rc] = ("OWED-GREEN" in out, "NOT RUN" in out, out.strip().endswith("status=1"))
    assert verdicts[1] == (False, False, False), "a failing assertion on base is the owed red: the leg passes"
    assert verdicts[0] == (True, False, True)
    assert all(verdicts[rc] == (False, True, True) for rc in (2, 3, 4, 5)), "collection, internal, usage and zero-test are NOT RUN, never a red"
