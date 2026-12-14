"""local.check.tests-by-reach: the train's whole-tests dirs run the tests a diff can reach (behind [check].tests_by_reach, off by default)."""
import subprocess
import tomllib
from pathlib import Path

from fichero_builder import affected, check_tool, journal

CFG = check_tool.Config(test_globs=("test_*.py",), python_path=("eng/src", "web/src"), always_tests=("eng/tests/test_always.py",), tests_by_reach=True)
FILES = {
    "eng/src/eng/__init__.py": "",
    "eng/src/eng/core.py": "x = 1\n",
    "eng/src/eng/util.py": "from eng import core\n",
    "eng/tests/test_core.py": "from eng.core import x\n",
    "eng/tests/test_util.py": "import eng.util\n",
    "eng/tests/test_always.py": "def test_a(): pass\n",
    "eng/tests/test_dyn.py": "def test_d(): pass\n",
    "eng/src/eng/plugins.py": "import importlib\n\ndef load(n):\n    return importlib.import_module(n)\n",
    "web/src/web/__init__.py": "",
    "web/src/web/page.py": "y = 2\n",
    "web/tests/test_page.py": "from web.page import y\n",
}
DIRS = ("eng/tests", "web/tests", "eng/tests/test_always.py")


def _repo(tmp_path, monkeypatch, files=FILES):
    for name, text in files.items():
        f = tmp_path / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(tmp_path), *c], check=True, capture_output=True)
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    return tmp_path


def test_a_change_to_one_engine_module_selects_the_tests_that_import_it_and_not_an_unrelated_packages(tmp_path, monkeypatch):
    plan = check_tool.reach_plan(_repo(tmp_path, monkeypatch), ["eng/src/eng/core.py"], DIRS, CFG)
    assert plan["whole"] == ""
    assert set(plan["only"]) == {"eng/tests"} and sorted(plan["only"]["eng/tests"]) == ["tests/test_always.py", "tests/test_core.py", "tests/test_util.py"]
    assert "web/tests" not in plan["dirs"] and plan["ran"] == 3 and plan["left_out"] == 2  # test_dyn and the web test are left out
    assert "eng/tests/test_always.py" in plan["dirs"]  # a tree-reading test of the whole_tests file entries always runs


def test_a_conftest_a_fixture_a_migration_or_an_unplaced_file_selects_everything(tmp_path, monkeypatch):
    root = _repo(tmp_path, monkeypatch)
    for changed in ("eng/tests/conftest.py", "eng/tests/fixtures/a.json", "requirements.txt", "eng/migrations/0001.py", "eng/src/eng/plugins.py"):
        plan = check_tool.reach_plan(root, [changed], DIRS, CFG)
        assert plan["whole"] and plan["dirs"] == DIRS and plan["only"] == {}, changed


def test_a_module_with_a_dynamic_import_is_unplaced(tmp_path):
    files = {"p/a.py": "import importlib\nm = importlib.import_module('x')\n", "p/b.py": "m = __import__('x')\n",
             "p/c.py": "from importlib.metadata import entry_points\nentry_points(group='g')\n", "p/d.py": "import os\n"}
    for n, t in files.items():
        (tmp_path / n).parent.mkdir(exist_ok=True)
        (tmp_path / n).write_text(t)
    blobs = {n: n for n in files}
    for n in ("p/a.py", "p/b.py", "p/c.py"):
        assert affected.select(tmp_path, [n], blobs, ("test_*.py",), (), (), tmp_path / "c")["whole"], n
    assert affected.select(tmp_path, ["p/d.py"], blobs, ("test_*.py",), (), (), tmp_path / "c2")["whole"] == ""


def test_with_the_key_off_the_whole_dirs_run_as_before(monkeypatch):
    ran = []
    monkeypatch.setattr(check_tool, "whole_tests_rung", lambda tree, d, cfg, t, files=(): ran.append((d, files)) or {
        "argv": [], "exit_code": 0, "ok": True, "seconds": 0, "stdout_tail": "", "stderr_tail": ""})
    assert check_tool.Config().tests_by_reach is False
    check_tool.green_runs("t", [], ("a/tests", "b/tests"), check_tool.Config(), 5)
    assert ran == [("a/tests", ()), ("b/tests", ())]
    ran.clear()
    check_tool.green_runs("t", [], ("a/tests", "b/tests"), CFG, 5, only={"a/tests": ("tests/test_x.py",)})
    assert ran == [("a/tests", ("tests/test_x.py",)), ("b/tests", ())]


def test_the_committed_harness_keeps_the_key_off():
    root = Path(__file__).resolve().parents[2]
    doc = tomllib.loads((root / "harness.toml").read_text())
    assert not doc["check"].get("tests_by_reach", False)


def test_the_replay_names_a_step_whose_selection_lacks_a_test_that_was_red_on_it_alone():
    rows = [{"step": "s1", "red_alone": ["eng/tests/test_core.py"]}, {"step": "s2", "red_alone": ["eng/tests/test_dyn.py"]},
            {"step": "s3", "red_alone": ["x"]}]
    sel = {"s1": {"whole": "", "tests": ["eng/tests/test_core.py"]}, "s2": {"whole": "", "tests": ["eng/tests/test_core.py"]},
           "s3": {"whole": "a conftest", "tests": []}}
    res = affected.replay(rows, lambda r: sel[r["step"]])
    assert res == {"steps": 3, "misses": [{"step": "s2", "left_out": ["eng/tests/test_dyn.py"]}]}
