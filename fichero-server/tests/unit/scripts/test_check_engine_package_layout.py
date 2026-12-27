"""spec: code-organization — `code-org.layers.routers-are-thin`, `code-org.layers.nothing-imports-routes`,
`code-org.layers.no-private-names-across-routers`: `check_engine_package_layout` holds three counts that may only fall."""
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[4]
_SCRIPT = REPO / "scripts" / "check_engine_package_layout.py"
sys.path.insert(0, str(REPO / "scripts"))
_SPEC = importlib.util.spec_from_file_location("check_engine_package_layout", _SCRIPT)
assert _SPEC and _SPEC.loader
guard = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = guard
_SPEC.loader.exec_module(guard)  # type: ignore[attr-defined]


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_SCRIPT), *args], cwd=REPO, capture_output=True, text=True, timeout=120)


def test_self_test_plants_each_count():
    done = _run("--self-test")
    assert done.returncode == 0 and "self-test ok" in done.stdout, done.stdout + done.stderr


def test_the_real_tree_is_at_its_baseline():
    done = _run()
    assert done.returncode == 0, done.stdout + done.stderr


def test_a_count_above_or_below_its_baseline_is_a_problem():
    base = {"a": 1}
    assert guard.check({"a": ["x", "y"]}, base)
    assert guard.check({"a": []}, base)
    assert guard.check({"a": ["x"]}, base) == []


def test_a_loose_module_at_the_package_root_is_counted(tmp_path):
    """`code-org.folders.python-packages`: only `__init__.py` and `__main__.py` may sit at the package root."""
    pkg = tmp_path / guard.PKG
    (pkg / "media").mkdir(parents=True)
    for name in ("__init__.py", "__main__.py", "loose.py", "media/__init__.py", "media/ok.py"):
        (pkg / name).write_text("")
    found, _ = guard.scan(tmp_path)
    assert found["root-modules"] == [f"{guard.PKG}.loose"]
