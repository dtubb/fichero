"""`crypto.tls.engine-openssl-floor`: the floor check reads the bundle's own python and names a version below 3.5."""

from __future__ import annotations

import importlib.util
import stat
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_engine_openssl_floor.py"
_spec = importlib.util.spec_from_file_location("check_engine_openssl_floor", SCRIPT)
floor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(floor)


def _fake_python(tmp_path: Path, info: str, banner: str) -> Path:
    fake = tmp_path / "python3.12"
    fake.write_text(f"#!/bin/sh\necho '{info}'\necho '{banner}'\n")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    return fake


def test_below_the_floor_fails_naming_the_version(tmp_path, capsys):
    fake = _fake_python(tmp_path, "3 0 16", "OpenSSL 3.0.16 11 Feb 2025")
    assert floor.main(["x", str(fake)]) == 1
    assert "OpenSSL 3.0.16" in capsys.readouterr().err


def test_at_the_floor_and_above_passes(tmp_path):
    assert floor.main(["x", str(_fake_python(tmp_path, "3 5 0", "OpenSSL 3.5.0"))]) == 0
    assert floor.main(["x", str(_fake_python(tmp_path, "4 0 1", "OpenSSL 4.0.1"))]) == 0


def test_reads_an_app_bundles_own_python(tmp_path):
    bin_dir = tmp_path / "Fichero Server.app/Contents/Frameworks/Python.framework/Versions/3.12/bin"
    bin_dir.mkdir(parents=True)
    _fake_python(bin_dir, "3 0 16", "OpenSSL 3.0.16").rename(bin_dir / "python3.12")
    assert floor.main(["x", str(tmp_path / "Fichero Server.app")]) == 1


def test_an_explicit_missing_bundle_is_an_error_not_a_pass(tmp_path):
    assert floor.main(["x", str(tmp_path / "absent.app")]) == 2


def test_a_python_that_cannot_run_is_an_error(tmp_path):
    broken = tmp_path / "python3.12"
    broken.write_text("#!/bin/sh\nexit 3\n")
    broken.chmod(0o755)
    assert floor.main(["x", str(broken)]) == 2


def test_this_interpreter_reads_a_real_version(capsys):
    import ssl

    code = floor.main(["x", __import__("sys").executable])
    assert code == (0 if ssl.OPENSSL_VERSION_INFO[:2] >= (3, 5) else 1)



def test_no_staged_bundle_and_no_argument_is_an_error_not_a_pass(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(floor, "STAGED_APP", tmp_path / "absent.app")
    assert floor.main(["x"]) == 2
    assert "no bundle" in capsys.readouterr().err
