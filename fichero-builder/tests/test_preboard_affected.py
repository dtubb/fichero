"""#6589: a head-only pre-boarding check runs the tests the diff can affect (behind [check].preboard_affected, off by default)."""
import subprocess

from fichero_builder import check_tool, journal

FILES = {
    "eng/src/eng/__init__.py": "",
    "eng/src/eng/core.py": "x = 1\n",
    "eng/src/eng/plugins.py": "import importlib\n\ndef load(n):\n    return importlib.import_module(n)\n",
    "eng/tests/conftest.py": "",
    "eng/tests/test_core.py": "from eng.core import x\n",
    "eng/tests/test_plugins.py": "from eng.plugins import load\n",
    "web/src/web/__init__.py": "",
    "web/src/web/page.py": "y = 2\n",
    "web/tests/test_page.py": "from web.page import y\n",
}
PP = ("eng/src", "web/src")


def _repo(tmp_path, monkeypatch):
    for name, text in FILES.items():
        f = tmp_path / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(tmp_path), *c], check=True, capture_output=True)
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    return tmp_path


def _runs(monkeypatch, ok=True):
    ran = []
    monkeypatch.setattr(check_tool, "green_runs", lambda tree, files, whole, cfg, t: (ran.append((list(files), whole)), {
        "ok": ok, "stdout_tail": "", "runs": [{"stdout_tail": "1 passed in 1s"}]})[1])
    return ran


def _cfg(**kw):
    return check_tool.Config(python_path=PP, test_globs=("test_*.py",), whole_tests={"eng/": "eng/tests"}, **kw)


def test_the_key_is_off_by_default_and_the_rung_is_skipped_without_always_tests(tmp_path, monkeypatch):
    assert check_tool.Config().preboard_affected is False
    ran = _runs(monkeypatch)
    assert check_tool.unit(_repo(tmp_path, monkeypatch), ["eng/src/eng/core.py"], _cfg())["skipped"] and ran == []


def test_a_shared_change_runs_its_importers_test_and_a_red_fails_before_boarding(tmp_path, monkeypatch):
    repo = _repo(tmp_path, monkeypatch)
    ran = _runs(monkeypatch, ok=False)
    r = check_tool.unit(repo, ["eng/src/eng/core.py"], _cfg(preboard_affected=True))
    assert r["ok"] is False and ran == [(["eng/tests/test_core.py", "eng/tests/test_plugins.py"], ())], "the importer and the dynamic loader ran; the web test did not"


def test_a_change_reachability_cannot_place_runs_only_its_areas_suite(tmp_path, monkeypatch):
    repo = _repo(tmp_path, monkeypatch)
    ran = _runs(monkeypatch)
    check_tool.unit(repo, ["eng/tests/conftest.py"], _cfg(preboard_affected=True))
    assert ran == [(["eng/tests"], ())], "the eng suite alone: web/tests stays unexecuted"
    why = [x for x in journal.read() if x.get("state") == "unit-selection"][-1]["why"]
    assert "area suite" in why


def test_a_red_that_is_red_on_base_too_is_left_out(tmp_path, monkeypatch):
    repo = _repo(tmp_path, monkeypatch)
    monkeypatch.setattr(check_tool, "_known_reds", lambda change=None: {})
    monkeypatch.setattr(check_tool, "_known_red_issue", lambda c, f: "#1")
    calls = []

    def green(tree, files, whole, cfg, t):
        calls.append(list(check_tool.DESELECT[0]))
        bad = not check_tool.DESELECT[0]
        return {"ok": not bad, "stdout_tail": "FAILED eng/tests/test_plugins.py::test_p - boom" if bad else "", "runs": [{
            "stdout_tail": "FAILED eng/tests/test_plugins.py::test_p - boom" if bad else "1 passed in 1s"}]}
    monkeypatch.setattr(check_tool, "green_runs", green)
    r = check_tool.unit(repo, ["eng/src/eng/plugins.py"], _cfg(preboard_affected=True), base=lambda files: {f: True for f in files})
    assert r["ok"] and "known red" in r["stdout_tail"]


def test_a_mixed_change_with_one_unplaced_path_runs_the_whole_suite_not_one_area(tmp_path, monkeypatch):
    repo = _repo(tmp_path, monkeypatch)
    ran = _runs(monkeypatch)
    check_tool.unit(repo, ["pyproject.toml", "eng/src/eng/core.py"], _cfg(preboard_affected=True))
    assert ran == [(["web/tests"], ("eng/tests",))], "the whole suite (eng/tests as a whole dir), not one area: a root file can break every package"
