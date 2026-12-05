"""scripts/check_engine_openssl_floor.py: the bundle's own python must be on OpenSSL 3.5 or newer.

Spec: crypto.tls.engine-openssl-floor.
"""

from __future__ import annotations

import importlib.util
import ssl
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_engine_openssl_floor.py"
_spec = importlib.util.spec_from_file_location("check_engine_openssl_floor", SCRIPT)
floor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(floor)


def _fake_python(tmp_path: Path, version: str) -> Path:
    path = tmp_path / "python3.12"
    path.write_text(f"#!/bin/sh\necho {version}\n")
    path.chmod(0o755)
    return path


def test_below_the_floor_fails_and_names_the_version(tmp_path, capsys):
    assert floor.main([str(_fake_python(tmp_path, "3 0 16"))]) == 1
    assert "OpenSSL 3.0.16; the floor is 3.5" in capsys.readouterr().err


def test_the_floor_and_above_pass(tmp_path, capsys):
    assert floor.main([str(_fake_python(tmp_path, "3 5 0"))]) == 0
    assert floor.main([str(_fake_python(tmp_path, "3 6 1"))]) == 0
    assert "engine OpenSSL 3.6.1" in capsys.readouterr().out


def test_an_app_directory_is_read_through_its_framework_python(tmp_path, capsys):
    python = tmp_path / "Fichero Server.app" / floor.PYTHON_IN_APP
    python.parent.mkdir(parents=True)
    python.write_text("#!/bin/sh\necho 3 0 16\n")
    python.chmod(0o755)
    assert floor.main([str(tmp_path / "Fichero Server.app")]) == 1


def test_an_unrunnable_python_is_an_error_not_a_pass(tmp_path):
    broken = tmp_path / "python3.12"
    broken.write_text("#!/bin/sh\nexit 3\n")
    broken.chmod(0o755)
    assert floor.main([str(broken)]) == 2


def test_no_bundle_is_not_run(tmp_path, capsys):
    assert floor.main([]) == 0
    assert floor.main([str(tmp_path / "missing.app")]) == 0
    assert capsys.readouterr().out.count("not run:") == 2


def test_the_real_probe_reads_this_interpreters_openssl():
    assert floor.openssl_version(Path(sys.executable)) == tuple(ssl.OPENSSL_VERSION_INFO[:3])
