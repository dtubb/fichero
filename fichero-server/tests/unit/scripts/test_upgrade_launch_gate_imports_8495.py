"""The upgrade-launch gate runs under the release's interpreter, which cannot import the engine unless the gate
puts the engine source on its path itself (#8495; `release.upgrade-launch` in
`docs/contributor_manual/specs/architecture/data-layer.md`).

`release-all.sh` runs the gate as `$RELEASE_DOCS_PY upgrade_launch_gate.py`, with no PYTHONPATH. This test runs the
same shape: a fresh interpreter in isolated mode (`-I`: no PYTHONPATH, no user site), loads the gate's module as the
release does, and then needs `fichero_server` importable, as `_start` does."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parents[3]
GATE = SERVER / "scripts" / "upgrade_launch_gate.py"


def test_the_gate_module_makes_the_engine_importable_under_the_release_interpreter():
    script = (
        "import importlib.util, sys\n"
        f"sys.path.insert(0, {str(GATE.parent)!r})  # what Python puts first when it runs the gate as a file\n"
        f"spec = importlib.util.spec_from_file_location('upgrade_launch_gate', {str(GATE)!r})\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(module)\n"
        "from fichero_server.security.real_data_guard import refuse_real_base\n"
        "print('ok')\n"
    )
    result = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True, cwd="/")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"
