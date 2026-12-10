#!/usr/bin/env python3
"""The embedded engine's Python runs on OpenSSL 3.5 or newer (ML-KEM, so X25519MLKEM768 is negotiable).

    python scripts/check_engine_openssl_floor.py [<Fichero Server.app | python executable>]

Runs the bundle's own python and reads `ssl.OPENSSL_VERSION_INFO`. Exit 1 below 3.5, naming the version found;
exit 2 if the bundle's python cannot be run. No argument, or a path that does not exist (no staged bundle on this
machine), prints a `not run:` row and exits 0, so the guard loop over scripts/check_*.py stays green.
`scripts/preflight-embedded-engine.sh` runs it against the staged bundle as a warning until one release build
passes, then refuses.
Spec: docs/contributor_manual/specs/transport/cryptography-policy.md (crypto.tls.engine-openssl-floor).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

FLOOR = (3, 5)
PYTHON_IN_APP = "Contents/Frameworks/Python.framework/Versions/3.12/bin/python3.12"
PROBE = "import ssl; print(*ssl.OPENSSL_VERSION_INFO[:3])"


def bundle_python(target: Path) -> Path:
    return target / PYTHON_IN_APP if target.is_dir() else target


def openssl_version(python: Path) -> tuple[int, int, int]:
    out = subprocess.run([str(python), "-I", "-c", PROBE], capture_output=True, text=True, check=True, timeout=60)
    major, minor, patch = (int(n) for n in out.stdout.split())
    return major, minor, patch


def main(argv: list[str]) -> int:
    if not (Path(__file__).resolve().parent.parent / "fichero-server").is_dir():  # #4382: no repo around me, so nothing was checked
        print("check_engine_openssl_floor: FAIL: fichero-server/ is not beside scripts/; this is not the repo")
        return 1
    if not argv or not Path(argv[0]).exists():
        print(f"not run: check_engine_openssl_floor: no staged bundle at {argv[0] if argv else '(no path given)'}")
        return 0
    python = bundle_python(Path(argv[0]))
    try:
        found = openssl_version(python)
    except (OSError, subprocess.SubprocessError, ValueError) as err:
        print(f"FAIL: could not read the OpenSSL version from {python}: {err}", file=sys.stderr)
        return 2
    text = ".".join(map(str, found))
    if found[:2] < FLOOR:
        print(f"FAIL: the engine's Python is on OpenSSL {text}; the floor is {FLOOR[0]}.{FLOOR[1]} ({python})", file=sys.stderr)
        return 1
    print(f"engine OpenSSL {text} (floor {FLOOR[0]}.{FLOOR[1]})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
