#!/usr/bin/env python3
"""A test a batch adds does not wait a fixed time (#6444 item 4).

A sleep-based assertion fails on a loaded machine (alerts 440 and 441, 2026-11-08). The rule: wait for the condition with a
deadline (poll a short sleep until the condition holds or the deadline passes). A line that polls says so with `# poll: ok`
on the sleep. Only lines a batch ADDS (against its merge-base with origin/integration) are read, so the existing sleeps are
neither a baseline nor a gap list that can grow.
"""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(os.environ.get("FICHERO_SLEEP_GUARD_ROOT") or Path(__file__).resolve().parents[1])
TEST_GLOBS = ("test_*.py", "*_test.py")
SLEEP = re.compile(r"\b(?:time|asyncio)\.sleep\(\s*[\d.]+\s*\)")
OK = "# poll: ok"


def git(*a: str) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def added_sleeps(base: str) -> list[tuple[str, int, str]]:
    found, path, line_no = [], "", 0
    for line in git("diff", "-U0", "--diff-filter=AM", base, "HEAD", "--", "*.py").splitlines():
        if line.startswith("+++ b/"):
            path = line[6:]
        elif line.startswith("@@"):
            line_no = int(re.search(r"\+(\d+)", line).group(1)) - 1
        elif line.startswith("+") and not line.startswith("+++"):
            line_no += 1
            if any(fnmatch.fnmatch(Path(path).name, g) for g in TEST_GLOBS) and SLEEP.search(line) and OK not in line:
                found.append((path, line_no, line[1:].strip()))
    return found


def main() -> int:
    base, head = git("merge-base", "HEAD", "origin/integration").strip(), git("rev-parse", "HEAD").strip()
    if not base or base == head:
        print("fixed sleeps in tests: OK (no batch to read)")
        return 0
    if bad := added_sleeps(base):
        print("a test this batch adds waits a fixed time:\n")
        for p, n, s in bad:
            print(f"  {p}:{n}: {s}")
        print("\nWait for the condition with a deadline (poll a short sleep until it holds or the deadline passes) and mark the poll's "
              "sleep `# poll: ok`; a fixed sleep fails on a loaded machine (#6444).")
        return 1
    print("fixed sleeps in tests: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
