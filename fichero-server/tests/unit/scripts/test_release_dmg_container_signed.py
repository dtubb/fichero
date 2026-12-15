"""The release DMG container is signed with the Developer ID identity before it is notarized (#4704).

`spctl -a -t open --context context:primary-signature` rejected the disk image with "no usable signature": only the app
inside was signed. build-release-dmg.sh must sign `$DMG_PATH` after the final `hdiutil convert` (which writes it), and
before the script ends, so the later `notarytool submit` sees a signed container.
"""

from __future__ import annotations

import re
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "build-release-dmg.sh"


def test_the_dmg_is_signed_after_it_is_written() -> None:
    text = SCRIPT.read_text()
    convert = text.index('hdiutil convert "$DMG_RW" -format UDZO -o "$DMG_PATH"')
    signs = [m.start() for m in re.finditer(r'codesign --force --sign "\$DEV_IDENTITY" --timestamp "\$DMG_PATH"', text)]
    assert signs, "build-release-dmg.sh never signs the DMG container itself"
    assert signs[0] > convert, "the DMG is signed before hdiutil convert writes it, so the signature is lost"
    assert "codesign --verify" in text[signs[0]:] and '"$DMG_PATH"' in text[signs[0]:], "the signature is not verified"
