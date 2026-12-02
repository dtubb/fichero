#!/usr/bin/env python3
"""Guard: every engine .py parses under the oldest Python the engine supports.

CodeQL's Python extractor reads the files with its own parser and the repo pins no version for it, so a file
the oldest supported Python cannot parse fails the scan. This parses each file under fichero-server/src with
ast at feature_version = the minor in fichero-server/pyproject.toml `requires-python`, and fails listing files.

Usage: scripts/check_engine_parses_oldest_python.py
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _scan_files import scan_rglob  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "fichero-server" / "src"
PYPROJECT = ROOT / "fichero-server" / "pyproject.toml"


def oldest_minor(pyproject: Path = PYPROJECT) -> int:
    m = re.search(r'^requires-python\s*=\s*">=3\.(\d+)', pyproject.read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit(f"FAIL: no `requires-python = \">=3.N\"` in {pyproject}")
    return int(m.group(1))


def unparsable(src: Path, minor: int) -> list[str]:
    files = sorted(scan_rglob(src, "*.py"))
    if not files:
        raise SystemExit(f"FAIL: no .py files under {src}")
    bad = []
    for path in files:
        try:
            ast.parse(path.read_bytes(), str(path), feature_version=(3, minor))
        except (SyntaxError, ValueError) as exc:
            bad.append(f"{path.relative_to(src.parent)}: {exc}")
    return bad


def main() -> int:
    minor = oldest_minor()
    bad = unparsable(SRC, minor)
    if bad:
        print(f"FAIL: {len(bad)} engine file(s) do not parse under Python 3.{minor}:")
        print("\n".join(bad))
        return 1
    print(f"OK: every engine .py parses under Python 3.{minor}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
