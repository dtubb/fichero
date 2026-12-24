"""The committed Swift client is the output of the one pinned generator, and the drift check says so (#7309)."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = ROOT / "scripts" / "check_swift_client_current.py"
GENERATED = ROOT / "fichero/fichero-api-client/Sources/FicheroAPIClient/Generated"


def _load():
    spec = importlib.util.spec_from_file_location("check_swift_client_current", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_self_test_passes() -> None:
    done = subprocess.run(
        [sys.executable, str(SCRIPT), "--self-test"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr


def test_the_generator_is_pinned_exactly() -> None:
    manifest = (ROOT / "tools/openapi-generator/Package.swift").read_text(
        encoding="utf-8"
    )
    assert _load().pin_problem(manifest) is None


def test_a_range_is_not_a_pin() -> None:
    line = '.package(url: "https://github.com/apple/swift-openapi-generator", "1.6.0"..<"1.13.0"),'
    assert _load().pin_problem(line) is not None


def test_the_generated_client_is_committed() -> None:
    for name in ("Client.swift", "Types.swift"):
        assert (GENERATED / name).stat().st_size > 0


def test_no_package_builds_the_generator_as_a_plugin() -> None:
    manifest = (ROOT / "fichero/fichero-api-client/Package.swift").read_text(
        encoding="utf-8"
    )
    assert (
        "OpenAPIGenerator" not in manifest and "swift-openapi-generator" not in manifest
    )
    assert "PythonKit" not in manifest


def test_a_generator_that_cannot_run_is_skipped_and_a_mismatch_still_fails(
    monkeypatch, capsys
) -> None:
    check = _load()

    monkeypatch.setattr(
        check,
        "compare",
        lambda *_: (
            2,
            ["✗ BLIND: cannot compare the generated Swift client: no swift"],
        ),
    )
    assert check.main([]) == 0
    assert "skipped: generator cannot run here (no swift)" in capsys.readouterr().out

    monkeypatch.setattr(check, "compare", lambda *_: (1, ["✗ drift"]))
    assert check.main([]) == 1
