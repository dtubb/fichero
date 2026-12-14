#!/usr/bin/env python3
"""Put Kreuzberg's OWN pdfium into the engine bundle, byte for byte (#5650).

Kreuzberg 4.x always extracts the pdfium compiled into its binding to
``$TMPDIR/kreuzberg-pdfium/libpdfium.dylib`` and keeps an existing file there only when its size is within 1% of
its own. pypdfium2's pdfium (what ``place_pdfium_for_kreuzberg.py`` places) is a different size, so a link to it
is rejected. This script runs the Kreuzberg found under ``app_packages`` once, on the build machine, with a
scratch ``TMPDIR``, and copies the file it extracts to ``kreuzberg/kreuzberg_own_pdfium.dylib`` inside the bundle,
where the app's signing covers it. At run time the engine links the bind path to that file.

Usage:
    python3 scripts/place_kreuzberg_own_pdfium.py <path-to-app_packages> [--out <file>]

Exits non-zero with a reason when it cannot do its job.
"""

from __future__ import annotations

import filecmp
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

NAME = "kreuzberg_own_pdfium.dylib"
EXTRACTED = Path("kreuzberg-pdfium") / "libpdfium.dylib"

# A minimal one-page PDF, enough to make Kreuzberg bind (and so extract) its pdfium.
_PROBE_PDF = (
    b"%PDF-1.1\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 100 100]>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF"
)

_CHILD = (
    "import sys, kreuzberg; "
    "kreuzberg.extract_file_sync(sys.argv[1], None, kreuzberg.ExtractionConfig())"
)


def _binding_tag_minor(app_packages: Path) -> int | None:
    """The CPython minor in the kreuzberg binding's file name (cpython-312-darwin); None for abi3."""
    for so in (app_packages / "kreuzberg").glob("*.so"):
        match = re.search(r"cpython-3(\d+)", so.name)
        if match:
            return int(match.group(1))
    return None


def choose_interpreter(app_packages: Path) -> tuple[str | None, str]:
    """The python that runs Kreuzberg's binding: the bundle's own, else this one when its minor fits.

    The binding in app_packages is built for the bundle's CPython. The bundle's interpreter is looked for
    where Briefcase puts it: Contents/Frameworks/Python.framework/Versions/3.N/bin/python3.N beside
    Contents/Resources/app_packages. Without one, sys.executable is used only when its minor equals the
    minor the bundle's framework or the binding's file name names. Returns (interpreter, reason); the
    interpreter is None, with the reason, when none fits.
    """
    versions = app_packages.parent.parent / "Frameworks" / "Python.framework" / "Versions"
    bundle_minor = None
    for version_dir in sorted(versions.glob("3.[0-9]*")):
        minor = int(version_dir.name.split(".")[1])
        bundle_minor = bundle_minor or minor
        candidate = version_dir / "bin" / f"python3.{minor}"
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate), f"the bundle's own python 3.{minor}"
    wanted = bundle_minor if bundle_minor is not None else _binding_tag_minor(app_packages)
    if wanted is None or sys.version_info[:2] == (3, wanted):
        return sys.executable, f"this python {sys.version_info[0]}.{sys.version_info[1]}"
    return None, (
        f"the bundle's kreuzberg binding is for CPython 3.{wanted}, no bundle python was found under {versions}, "
        f"and this python is {sys.version_info[0]}.{sys.version_info[1]}; run the staging with a python3.{wanted} "
        "or stage an engine that carries its Python.framework"
    )


def extract_own_pdfium(scratch: Path, destination: Path, app_packages: Path | None = None) -> int:
    """Run Kreuzberg once with TMPDIR=scratch and copy the pdfium it extracts to destination."""
    python = sys.executable
    if app_packages is not None:
        python, why = choose_interpreter(app_packages)
        if python is None:
            print(f"error: cannot run Kreuzberg to extract its pdfium: {why}", file=sys.stderr)
            return 4
    scratch.mkdir(parents=True, exist_ok=True)
    probe = scratch / "probe.pdf"
    probe.write_bytes(_PROBE_PDF)
    env = {**os.environ, "TMPDIR": str(scratch)}
    if app_packages is not None:
        env["PYTHONPATH"] = str(app_packages)
    result = subprocess.run(
        [python, "-c", _CHILD, str(probe)], env=env, capture_output=True, text=True, check=False, timeout=300
    )
    extracted = scratch / EXTRACTED
    if not extracted.is_file():
        print(
            f"error: Kreuzberg extracted no pdfium to {extracted} (rc={result.returncode}): "
            f"{result.stderr[-300:]}",
            file=sys.stderr,
        )
        return 3
    if destination.exists() and filecmp.cmp(extracted, destination, shallow=False):
        print(f"ok: {destination} already matches Kreuzberg's own pdfium")
        return 0
    shutil.copy2(extracted, destination)
    print(f"placed: Kreuzberg's own pdfium -> {destination}")
    return 0


def place(app_packages: Path, out: Path | None = None) -> int:
    binding_dir = app_packages / "kreuzberg"
    if not binding_dir.is_dir():
        print(f"error: no kreuzberg package under {app_packages}", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="kreuzberg-own-pdfium-") as scratch:
        return extract_own_pdfium(Path(scratch), out or binding_dir / NAME, app_packages)


def main(argv: list[str]) -> int:
    args = argv[1:]
    out = None
    if "--out" in args:
        at = args.index("--out")
        out = Path(args[at + 1])
        del args[at : at + 2]
    if len(args) != 1 or not Path(args[0]).is_dir():
        print(__doc__, file=sys.stderr)
        return 1
    return place(Path(args[0]), out)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
