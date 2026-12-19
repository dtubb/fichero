"""spec: testing-constitution — Article 12b: `check_multilingual_test_ratchet` lets the count of text-touching test files
that skip some script families only fall."""
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "check_multilingual_test_ratchet.py"
sys.path.insert(0, str(REPO / "scripts"))
_SPEC = importlib.util.spec_from_file_location("check_multilingual_test_ratchet", _SCRIPT)
assert _SPEC and _SPEC.loader
guard = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = guard
_SPEC.loader.exec_module(guard)  # type: ignore[attr-defined]


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], cwd=REPO, capture_output=True, text=True, timeout=300)


def test_self_test_plants_each_kind():
    done = _run("--self-test")
    assert done.returncode == 0 and "self-test ok" in done.stdout, done.stdout + done.stderr


def test_the_real_tree_is_at_its_baseline():
    done = _run()
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_risen_count_is_a_problem():
    assert guard.check({"a": 2}, {"a": 1})


def test_a_fallen_count_must_lower_the_baseline():
    assert guard.check({"a": 1}, {"a": 2})
