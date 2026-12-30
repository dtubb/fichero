"""Lane preflight (lane.preflight.branch-venv-contract): report the worktree, its branch and whether the
committed OpenAPI contract's info.version equals pyproject. Report only, never repair. The version
comparison is scripts/check_openapi_version_current.py, run in the worktree, not reimplemented here."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

CHECK = "scripts/check_openapi_version_current.py"
VERDICT = {0: "ok", 1: "STALE", 2: "BLIND"}


def _branch(wt: Path) -> str:
    r = subprocess.run(["git", "-C", str(wt), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else ""


def main(worktree: Path) -> int:
    """0 every line passes; 1 the contract lags the code; 2 an input could not be read (never a pass)."""
    wt = Path(worktree)
    print(f"worktree: {wt}")
    branch = _branch(wt) if wt.is_dir() else ""
    print(f"branch: {branch or 'UNREADABLE'}")
    if not branch or not (wt / CHECK).is_file():
        print("contract: BLIND (no readable branch or no " + CHECK + ")")
        return 2
    r = subprocess.run([sys.executable, str(wt / CHECK), "--repo-root", str(wt)], capture_output=True, text=True)
    code = r.returncode if r.returncode in VERDICT else 2
    print(f"contract: {VERDICT[code]}")
    for line in (r.stdout + r.stderr).strip().splitlines():
        print(f"  {line}")
    return code
