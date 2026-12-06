"""scripts/check_engine_openssl_floor.py: the bundle's own python must be on OpenSSL 3.5 or newer.

The bundle's python is replaced by a stubbed `subprocess.run`, so no test runs a file written to a temporary folder.
Spec: crypto.tls.engine-openssl-floor.
"""

from __future__ import annotations

import importlib.util
import ssl
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_engine_openssl_floor.py"
_spec = importlib.util.spec_from_file_location("check_engine_openssl_floor", SCRIPT)
floor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(floor)

BUNDLE_PYTHON = sys.executable  # any existing path: the stub answers instead of it


def _stub(monkeypatch, stdout: str = "", returncode: int = 0) -> list[list[str]]:
    calls: list[list[str]] = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        if returncode:
            raise subprocess.CalledProcessError(returncode, cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout=stdout, stderr="")

    monkeypatch.setattr(floor.subprocess, "run", run)
    return calls


def test_below_the_floor_fails_and_names_the_version(monkeypatch, capsys):
    _stub(monkeypatch, "3 0 16\n")
    assert floor.main([BUNDLE_PYTHON]) == 1
    assert "OpenSSL 3.0.16; the floor is 3.5" in capsys.readouterr().err


@pytest.mark.parametrize("version", ["3 5 0", "3 6 1"])
def test_the_floor_and_above_pass(monkeypatch, capsys, version):
    _stub(monkeypatch, version + "\n")
    assert floor.main([BUNDLE_PYTHON]) == 0
    assert "engine OpenSSL " + version.replace(" ", ".") in capsys.readouterr().out


def test_an_app_directory_is_read_through_its_framework_python(monkeypatch, tmp_path):
    calls = _stub(monkeypatch, "3 0 16\n")
    assert floor.main([str(tmp_path)]) == 1
    assert calls[0][0] == str(tmp_path / floor.PYTHON_IN_APP)


def test_an_unrunnable_python_is_an_error_not_a_pass(monkeypatch):
    _stub(monkeypatch, returncode=3)
    assert floor.main([BUNDLE_PYTHON]) == 2


def test_no_bundle_is_not_run(capsys):
    assert floor.main([]) == 0
    assert floor.main(["/no/such/Fichero Server.app"]) == 0
    assert capsys.readouterr().out.count("not run:") == 2


def test_the_real_probe_reads_this_interpreters_openssl():
    assert floor.openssl_version(Path(sys.executable)) == tuple(ssl.OPENSSL_VERSION_INFO[:3])
