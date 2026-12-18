"""spec: code-organization — `code-org.size.python-file`: `check_python_file_size_ratchet` lets no module grow past its
baselined length and no new module cross the 1,500-line line."""
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "check_python_file_size_ratchet.py"
sys.path.insert(0, str(REPO / "scripts"))
_SPEC = importlib.util.spec_from_file_location("check_python_file_size_ratchet", _SCRIPT)
assert _SPEC and _SPEC.loader
guard = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = guard
_SPEC.loader.exec_module(guard)  # type: ignore[attr-defined]


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], cwd=REPO, capture_output=True, text=True, timeout=120)


def test_self_test_plants_each_kind():
    done = _run("--self-test")
    assert done.returncode == 0 and "self-test ok" in done.stdout, done.stdout + done.stderr


def test_the_real_tree_is_at_its_baseline():
    done = _run()
    assert done.returncode == 0, done.stdout + done.stderr


def test_growing_a_baselined_module_is_a_problem():
    assert guard.check({"over-line": {"a.py": 1601}, "init-logic": {}}, {"over-line": {"a.py": 1600}, "init-logic": {}})


def test_a_new_module_over_the_line_is_a_problem():
    assert guard.check({"over-line": {"b.py": 1501}, "init-logic": {}}, {"over-line": {}, "init-logic": {}})


def test_a_shrunk_module_asks_for_a_lower_baseline():
    assert guard.check({"over-line": {"a.py": 1550}, "init-logic": {}}, {"over-line": {"a.py": 1600}, "init-logic": {}})
