"""code-org.folders.python-packages / python-no-shim-modules / python-test-mirror: the engine layout guard."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_engine_package_layout.py"
sys.path.insert(0, str(_SCRIPT.parent))
_SPEC = importlib.util.spec_from_file_location("check_engine_package_layout", _SCRIPT)
assert _SPEC and _SPEC.loader
guard = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = guard
_SPEC.loader.exec_module(guard)  # type: ignore[attr-defined]


def test_a_new_loose_module_a_new_shim_and_a_new_test_folder_are_refused():
    found = {"package-root": {"new_loose.py"}, "shim": {"api/alias.py"}, "test-mirror": {"orphan"}}
    got = guard.judge(found, {k: frozenset() for k in guard.BASELINES})
    assert len(got) == 3 and all("stale" not in g for g in got)


def test_a_baselined_offender_is_tolerated_and_a_fixed_one_is_stale():
    found = {"package-root": set(), "shim": set(), "test-mirror": set()}
    got = guard.judge(found, {**{k: frozenset() for k in guard.BASELINES}, "shim": frozenset({"a/b.py"})})
    assert got == ["shim: a/b.py: stale baseline entry, remove it (the set only shrinks)"]


def test_self_test_passes():
    r = subprocess.run([sys.executable, str(_SCRIPT), "--self-test"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_real_tree_is_at_its_baseline():
    r = subprocess.run([sys.executable, str(_SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
