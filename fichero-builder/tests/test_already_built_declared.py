"""local.already-built-is-declared (#8738): a test that already passes on the base is declared in a tests-only commit with an
`Already built: #N path::test` line, and the red-on-base rung owes that file no red."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import check_tool
from fichero_builder.check_tool import Config


def _g(root, *a):
    return subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True, text=True).stdout.strip()


def _commit(root, files: dict, msg: str) -> str:
    for n, text in files.items():
        (root / n).parent.mkdir(parents=True, exist_ok=True)
        (root / n).write_text(text)
    _g(root, "add", "-A")
    _g(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", msg)
    return _g(root, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path):
    _g(tmp_path, "init", "-q")
    base = _commit(tmp_path, {"src/a.py": "x = 1\n"}, "base")
    return tmp_path, base


def test_a_tests_only_commit_that_names_its_file_is_declared_and_any_other_file_owes_its_red(repo):
    root, base = repo
    _commit(root, {"tests/test_declared.py": "def test_a(): pass\n"}, "test: j\n\nAlready built: #9 tests/test_declared.py::test_a")
    _commit(root, {"tests/test_plain.py": "def test_b(): pass\n"}, "test: plain, no declaration")
    _commit(root, {"tests/test_mixed.py": "def test_c(): pass\n", "src/a.py": "x = 2\n"}, "fix: source too\n\nAlready built: #9 tests/test_mixed.py::test_c")
    head = _g(root, "rev-parse", "HEAD")
    assert check_tool.already_built_files(root, base, head, Config()) == {"tests/test_declared.py"}, "a line on a commit that also changes source earns nothing"


def test_a_declared_file_that_passes_on_base_is_not_refused_and_one_that_fails_on_base_is(monkeypatch, tmp_path):
    f = "tests/test_declared.py"
    monkeypatch.setattr(check_tool, "green_runs", lambda *a, **k: {"ok": True, "stdout_tail": "", "name": "pytest"})
    monkeypatch.setattr(check_tool, "_git", lambda *a, **k: {"ok": True, "stdout_tail": "abc\n", "stderr_tail": ""})
    monkeypatch.setattr(check_tool, "_lines", lambda *a, **k: [])
    monkeypatch.setattr(check_tool, "already_built_files", lambda *a, **k: {f})
    monkeypatch.setattr(check_tool, "data_only", lambda *a, **k: False)
    monkeypatch.setattr(check_tool, "_mkdtemp", lambda *a, **k: str(tmp_path / "base"))
    monkeypatch.setattr(check_tool, "pytest_rung", lambda *a, **k: {"ok": True, "stdout_tail": "1 passed"})
    r = check_tool.red_on_base(tmp_path, "s" * 40, "h" * 40, [f], Config())
    assert "NOT RED ON BASE" not in r.get("stderr_tail", "") and "Already built" not in r.get("stderr_tail", ""), "passing on base is what a declared file does"
    monkeypatch.setattr(check_tool, "pytest_rung", lambda *a, **k: {"ok": False, "stdout_tail": "1 failed"})
    r = check_tool.red_on_base(tmp_path, "s" * 40, "h" * 40, [f], Config())
    assert not r["ok"] and f"{f} says Already built but fails on base" in r["stderr_tail"]
