#!/usr/bin/env python3
"""The embedded engine's own Python must link OpenSSL 3.5 or newer (`crypto.tls.engine-openssl-floor`).

OpenSSL 3.5 is the first line with ML-KEM, so it is the first the engine can negotiate the X25519MLKEM768 hybrid
key exchange with. This runs the bundle's own python, reads `ssl.OPENSSL_VERSION_INFO` and exits non-zero below the
floor, naming the version found.

Usage:
    scripts/check_engine_openssl_floor.py [<Fichero Server.app> | <python executable>]

With no argument it looks at the staged bundle under fichero-server/build; a machine with no stage prints
"not run:" and exits 0 (the release preflight passes the stage explicitly and so fails on an absent one).

Exit codes: 0 at or above the floor (or no stage and no argument), 1 below it, 2 the bundle's python could not be run.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

FLOOR = (3, 5)
ROOT = Path(__file__).resolve().parent.parent
STAGED_APP = ROOT / "fichero-server/build/fichero_server/macos/app/Fichero Server.app"
PROBE = "import ssl; print(*ssl.OPENSSL_VERSION_INFO[:3]); print(ssl.OPENSSL_VERSION)"


def bundle_python(target: Path) -> Path | None:
    """The python inside an app bundle, or `target` itself when it is an executable file."""
    if target.is_file():
        return target
    for found in sorted((target / "Contents/Frameworks/Python.framework/Versions").glob("*/bin/python3.*")):
        if found.name.replace("python3.", "").isdigit():
            return found
    return None


def openssl_of(python: Path) -> tuple[tuple[int, int, int], str]:
    done = subprocess.run([str(python), "-I", "-c", PROBE], capture_output=True, text=True, timeout=60, check=True)
    numbers, banner = done.stdout.strip().splitlines()[:2]
    major, minor, patch = (int(n) for n in numbers.split())
    return (major, minor, patch), banner


def main(argv: list[str]) -> int:
    explicit = len(argv) > 1
    target = Path(argv[1]) if explicit else STAGED_APP
    if not target.exists():
        if explicit:
            print(f"check_engine_openssl_floor: no bundle at {target}", file=sys.stderr)
            return 2
        print(f"check_engine_openssl_floor: not run: no staged bundle at {target}")
        return 0
    python = bundle_python(target)
    if python is None:
        print(f"check_engine_openssl_floor: no python found inside {target}", file=sys.stderr)
        return 2
    try:
        version, banner = openssl_of(python)
    except (subprocess.SubprocessError, OSError, ValueError) as error:
        print(f"check_engine_openssl_floor: could not read OpenSSL from {python}: {error}", file=sys.stderr)
        return 2
    found = ".".join(str(n) for n in version)
    if version[:2] < FLOOR:
        print(
            f"check_engine_openssl_floor: the bundle's python links OpenSSL {found} ({banner}); "
            f"{FLOOR[0]}.{FLOOR[1]} or newer is required for ML-KEM (X25519MLKEM768).",
            file=sys.stderr,
        )
        return 1
    print(f"check_engine_openssl_floor: the bundle's python links OpenSSL {found}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
