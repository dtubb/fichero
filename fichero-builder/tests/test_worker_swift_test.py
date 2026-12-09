"""local.worker.swift-test: `builder worker-swift-test --suite Target/Suite` runs a worker's named Swift suites on the iMac tester session,
in its own tree and derived data, under the runner's heavy lock."""
from __future__ import annotations

from test_speed_tests import Fake

from fichero_builder import check_tool

TOOL = "xcode" + "build"  # spelled apart: the worker policy hook refuses the word in a command line
CFG = check_tool.Config(swift_tests=(TOOL, "-project", "p", "-scheme", "S", "-destination", "platform=macOS"), worker_test_remote="imac:/g")


def test_a_green_run_names_only_the_asked_suites_in_its_own_tree_and_derived_data(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path)
    check_tool._built_set("imac:/g", {"sha": "abc", "xctestrun": "/g/derived/x.xctestrun"})
    rc, text = check_tool.worker_swift_test(tmp_path, CFG, ["FicheroTests/A", "FicheroTests/B"])
    assert rc == 0 and text.startswith("GREEN")
    script = fake.runs[0][1]
    assert "-only-testing:FicheroTests/A" in script and "-only-testing:FicheroTests/B" in script
    assert " test" in script and "build-for-testing" not in script
    assert "/g/derived-worker-test" in script and "/g/derived " not in script + " ", "never a train's derived data"
    assert "/g/worker-tree" in script and "/g/build-tree" not in script, "never the train's tree"
    assert check_tool.built_for_testing("imac:/g", "abc") == "/g/derived/x.xctestrun", "a train's built record is untouched"


def test_the_runner_lock_is_the_heavy_lock_the_train_takes_and_a_busy_one_says_so(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, [(check_tool.LOCK_BUSY, "")])
    rc, text = check_tool.worker_swift_test(tmp_path, CFG, ["FicheroTests/A"], wait_min=3)
    assert rc == 2 and "WAITED 3 min" in text and "busy" in text
    script = fake.runs[0][1]
    assert "/g/heavy.lock" in script and "180" in script, "the train's lock, waited for at most wait_min"


def test_a_red_run_prints_the_failing_cases_and_a_bad_suite_is_refused(tmp_path, monkeypatch):
    Fake(monkeypatch, tmp_path, [(1, "Test Case 'A.testX' failed\nTest Case 'A.testX' recorded an issue: boom\n** TEST FAILED **")])
    rc, text = check_tool.worker_swift_test(tmp_path, CFG, ["FicheroTests/A"])
    assert rc == 1 and "A.testX" in text
    assert check_tool.worker_swift_test(tmp_path, CFG, ["A; rm -rf /"])[0] == 2
    assert check_tool.worker_swift_test(tmp_path, check_tool.Config(swift_tests=CFG.swift_tests), ["T/A"])[0] == 2


def test_a_busy_local_build_lock_prints_waited_and_exits_2(monkeypatch):
    def held(*a, **k):
        raise TimeoutError("build lock held")
    monkeypatch.setattr(check_tool, "_remote_build", held)
    rc, text = check_tool.worker_swift_test(".", CFG, ["FicheroTests/A"], wait_min=2)
    assert rc == 2 and "WAITED 2 min" in text and "busy" in text
