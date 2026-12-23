"""The built app's path is fixed by the build command and read the same way everywhere (#8038).

WHY: stock xcodebuild with -derivedDataPath writes <derived>/Build/Products/<config>, but the scripts read
fichero/build/xcode/Products/<config>; it only matched on a Mac whose Xcode build-location preference said so.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = ROOT / "scripts"
MAP = SCRIPTS / "tier_build_map.sh"


def _shell_scripts() -> list[Path]:
    return [p for p in SCRIPTS.glob("*.sh") if p != MAP]


def test_the_products_dir_is_declared_once_and_resolves_to_the_path_the_scripts_read():
    out = subprocess.run(
        ["bash", "-c", f'source "{MAP}"; echo "$FICHERO_PRODUCTS_DIR"'], capture_output=True, text=True, check=True
    ).stdout.strip()
    assert out == str(ROOT / "fichero/build/xcode/Products")


def test_every_script_that_builds_a_mac_app_passes_symroot_from_the_declared_dir():
    builders = [p for p in _shell_scripts() if "-derivedDataPath" in p.read_text() and "FICHERO_PRODUCTS_DIR" in p.read_text()]
    names = {p.name for p in builders}
    assert {"build-release.sh", "build-debug.sh", "build-and-validate.sh", "dev.sh"} <= names
    for p in builders:
        assert 'SYMROOT="$FICHERO_PRODUCTS_DIR"' in p.read_text(), p.name


def test_no_script_spells_the_products_path_but_the_declaration():
    for p in _shell_scripts():
        for n, line in enumerate(p.read_text().splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            assert "build/xcode/Products" not in line, f"{p.name}:{n}"
            assert "$DERIVED_DATA/Products" not in line, f"{p.name}:{n}"


def test_every_script_that_uses_the_declared_dir_sources_it_first():
    for p in _shell_scripts():
        text = p.read_text()
        if "FICHERO_PRODUCTS_DIR" in text:
            assert "tier_build_map.sh" in text, p.name
            assert text.index("tier_build_map.sh") < text.index("$FICHERO_PRODUCTS_DIR"), p.name
