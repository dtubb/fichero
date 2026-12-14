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


def extract_own_pdfium(scratch: Path, destination: Path, app_packages: Path | None = None) -> int:
    """Run Kreuzberg once with TMPDIR=scratch and copy the pdfium it extracts to destination."""
    scratch.mkdir(parents=True, exist_ok=True)
    probe = scratch / "probe.pdf"
    probe.write_bytes(_PROBE_PDF)
    env = {**os.environ, "TMPDIR": str(scratch)}
    if app_packages is not None:
        env["PYTHONPATH"] = str(app_packages)
    result = subprocess.run(
        [sys.executable, "-c", _CHILD, str(probe)], env=env, capture_output=True, text=True, check=False, timeout=300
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
