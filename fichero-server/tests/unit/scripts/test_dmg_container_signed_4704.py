"""The DMG container is signed with the Developer ID identity (#4704).

Order pinned in scripts/build-release-dmg.sh: hdiutil convert, then codesign of the
final DMG with --timestamp, then codesign --verify --strict, and only then the
manifest. An unset or empty identity stops the script with a message naming the variable.
"""

from __future__ import annotations

import subprocess

import pytest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "build-release-dmg.sh"


def _lines() -> list[str]:
    return SCRIPT.read_text(encoding="utf-8").splitlines()


def _index(needle: str) -> int:
    for number, line in enumerate(_lines()):
        if needle in line and not line.lstrip().startswith("#"):
            return number
    raise AssertionError(f"no command line contains: {needle}")


def test_dmg_is_signed_then_verified_after_the_final_convert() -> None:
    convert = _index("hdiutil convert")
    sign = _index('codesign --force --sign "$DEV_IDENTITY" --timestamp "$DMG_PATH"')
    verify = _index('codesign --verify --strict "$DMG_PATH"')
    manifest = _index('} > "$MANIFEST_PATH"')
    assert convert < sign < verify < manifest


def _identity_lines() -> str:
    lines = _lines()
    start = _index('DEV_IDENTITY="${FICHERO_DEV_IDENTITY')
    end = next(n for n in range(start, len(lines)) if lines[n] == "}")
    return "\n".join(lines[start : end + 1])


def _run_identity_lines(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "-c", _identity_lines() + '\necho "identity=$DEV_IDENTITY"'],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("env", [{}, {"FICHERO_DEV_IDENTITY": ""}])
def test_unset_or_empty_identity_stops_the_script_naming_the_variable(
    env: dict[str, str],
) -> None:
    result = _run_identity_lines({"PATH": "/usr/bin:/bin", **env})
    assert result.returncode == 1
    assert "FICHERO_DEV_IDENTITY" in result.stderr
    assert "identity=" not in result.stdout


def test_a_named_identity_is_kept() -> None:
    named = _run_identity_lines(
        {"PATH": "/usr/bin:/bin", "FICHERO_DEV_IDENTITY": "Other"}
    )
    assert named.stdout.strip() == "identity=Other"
