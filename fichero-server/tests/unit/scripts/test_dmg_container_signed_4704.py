"""The DMG container is signed with the Developer ID identity (#4704).

Order pinned in scripts/build-release-dmg.sh: hdiutil convert, then codesign of the
final DMG with --timestamp, then codesign --verify --strict, and only then the
manifest. An empty identity stops the script with a message naming the variable.
"""

from __future__ import annotations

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


def test_empty_identity_stops_the_script_naming_the_variable() -> None:
    guard = _index('[ -n "$DEV_IDENTITY" ]')
    sign = _index('codesign --force --sign "$DEV_IDENTITY" --timestamp "$DMG_PATH"')
    assert guard < sign
    text = SCRIPT.read_text(encoding="utf-8")
    assert "FICHERO_DEV_IDENTITY is empty" in text
