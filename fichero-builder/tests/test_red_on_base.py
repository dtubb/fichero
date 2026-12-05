"""#6873: red-on-base runs ONE base pytest per top-level package for all the changed test files, and reads each file's verdict
from that run's `FILE-RESULTS {json}` line."""
import json
import os
import subprocess
import sys

import pytest

from fichero_builder import check_tool, journal
from fichero_builder.check_tool import Config

FILES = ["fichero-server/tests/unit/test_a.py", "fichero-server/tests/unit/test_b.py", "fichero-server/tests/unit/test_c.py"]


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setattr(check_tool, "ACTIVITY", check_tool._no_activity)
    monkeypatch.setattr(journal, "append", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "green_runs", lambda *a, **k: {"ok": True, "stdout_tail": "", "name": "pytest"})
    monkeypatch.setattr(check_tool, "_git", lambda *a, **k: {"ok": True, "stdout_tail": "abc\n", "stderr_tail": ""})
    monkeypatch.setattr(check_tool, "_lines", lambda *a, **k: [])
    monkeypatch.setattr(check_tool, "already_built_files", lambda *a, **k: set())
    monkeypatch.setattr(check_tool, "data_only", lambda *a, **k: False)
    monkeypatch.setattr(check_tool, "_mkdtemp", lambda *a, **k: str(tmp_path / "base"))
    calls = []

    def base(results):
        def run(root, files, cfg=None, timeout_s=0):
            calls.append((list(files), check_tool.BASE_RUN[0]))
            line = "FILE-RESULTS " + json.dumps({f: results[f] for f in files if f in results})
            return {"ok": all(results.get(f) == "passed" for f in files), "remote": "imac", "stdout_tail": f"1 failed, 2 passed\n{line}"}
        monkeypatch.setattr(check_tool, "pytest_rung", run)
    return calls, base, tmp_path


def test_three_changed_test_files_make_one_base_run(fake):
    calls, base, tmp_path = fake
    base({f: "failed" for f in FILES})
    r = check_tool.red_on_base(tmp_path, "a" * 40, "h" * 40, FILES, Config())
    assert r["ok"], r
    assert calls == [(FILES, True)], "one base pytest holds every changed test file of the package"


def test_each_files_verdict_is_read_from_the_one_runs_report(fake):
    calls, base, tmp_path = fake
    base({FILES[0]: "failed", FILES[1]: "passed", FILES[2]: "failed"})
    r = check_tool.red_on_base(tmp_path, "a" * 40, "h" * 40, FILES, Config())
    assert not r["ok"] and f"NOT RED ON BASE: {FILES[1]} passes at aaaaaaaaa" in r["stderr_tail"]
    assert FILES[0] not in r["stderr_tail"] and FILES[2] not in r["stderr_tail"]
    assert len(calls) == 1


def test_a_file_the_report_does_not_list_counts_red_on_base(fake):
    calls, base, tmp_path = fake
    base({FILES[0]: "failed", FILES[1]: "failed"})  # FILES[2] was never collected
    assert check_tool.red_on_base(tmp_path, "a" * 40, "h" * 40, FILES, Config())["ok"]


def test_a_shared_run_with_no_report_runs_each_file_alone_and_a_passing_one_is_not_red(fake, monkeypatch):
    """Review of #6873: a timed-out or crashed shared run prints no FILE-RESULTS line; that is no proof any file is red on base.
    Each file then gets its own base run, as before #6873, so a hung FILES[0] does not hide FILES[1] passing on base."""
    calls, _base, tmp_path = fake

    def run(root, files, cfg=None, timeout_s=0):
        calls.append(list(files))
        if len(files) > 1:  # the shared run hung on FILES[0] and was killed: no report line
            return {"ok": False, "timed_out": True, "remote": "imac", "stdout_tail": "", "stderr_tail": "timed out"}
        ok = files[0] == FILES[1]
        return {"ok": ok, "remote": "imac", "stdout_tail": "FILE-RESULTS " + json.dumps({files[0]: "passed" if ok else "failed"})}
    monkeypatch.setattr(check_tool, "pytest_rung", run)
    r = check_tool.red_on_base(tmp_path, "a" * 40, "h" * 40, FILES, Config())
    assert not r["ok"] and f"NOT RED ON BASE: {FILES[1]} passes at aaaaaaaaa" in r["stderr_tail"], r
    assert calls == [FILES, [FILES[0]], [FILES[1]], [FILES[2]]]


def test_two_top_level_packages_make_one_base_run_each(fake):
    calls, base, tmp_path = fake
    files = [*FILES[:2], "pipeline/tests/test_p.py"]
    base({f: "failed" for f in files})
    assert check_tool.red_on_base(tmp_path, "a" * 40, "h" * 40, files, Config())["ok"]
    assert [c[0] for c in calls] == [FILES[:2], ["pipeline/tests/test_p.py"]], "two `tests` dirs in one run shadow each other"


def test_the_per_file_report_names_each_files_outcome_from_a_real_pytest(tmp_path):
    t = tmp_path / "t"
    t.mkdir()
    (t / "test_red.py").write_text("def test_x():\n    assert False\n")
    (t / "test_green.py").write_text("def test_x():\n    assert True\n")
    (t / "test_broken.py").write_text("import no_such_module_6873\n")
    files = ["t/test_red.py", "t/test_green.py", "t/test_broken.py"]
    argv = check_tool.pytest_argv(tmp_path, files, Config(python=sys.executable), per_file=True)
    env = {k: v for k, v in os.environ.items() if k != "PYTEST_ADDOPTS"}  # this run's --basetemp is the child's cwd parent
    out = subprocess.run(argv, cwd=tmp_path, capture_output=True, text=True, timeout=120, env=env)
    last = out.stdout.strip().splitlines()[-1]
    assert last.startswith(check_tool.FILE_RESULT_PREFIX), out.stdout[-2000:]
    assert json.loads(last.removeprefix(check_tool.FILE_RESULT_PREFIX)) == {
        "t/test_red.py": "failed", "t/test_green.py": "passed", "t/test_broken.py": "failed"}
    assert check_tool.tail("x\n" * 50 + last).splitlines()[-1] == last, "tail keeps the report line whole"


def test_a_whole_tests_run_does_not_stop_at_its_first_failure_but_a_named_files_run_does(tmp_path):
    cfg = Config(python=sys.executable)
    assert "-x" in check_tool.pytest_argv(tmp_path, ["t.py"], cfg)[-1]
    assert "-x" not in check_tool.pytest_argv(tmp_path, ["pkg/tests"], cfg, package="pkg")[-1]
