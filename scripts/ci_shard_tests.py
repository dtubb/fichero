#!/usr/bin/env python3
"""Print the test paths of one CI shard (ci.python-tiers): `ci_shard_tests.py TESTS_DIR SHARD TOTAL [--by-count]`.

Every test_*.py file under TESTS_DIR is an entry, weighed in milliseconds by the stored timings: the perf ratchet's `test::`
rows in TESTS_DIR's parent's perf_baseline.json (each test's best time on the Macs, kept for every test at or above the
ratchet's noise floor), plus the floor for each test the file defines (its `def test_` lines, at least one), since a test
with no row ran under the floor. No baseline file is an error, never an even split. The entries are dealt to TOTAL shards,
heaviest first, each to the shard with the least weight so far; ties go to the lowest shard. Every file lands in exactly one shard, so the shards together are the whole tier, and a new file or folder joins a
shard without anyone editing the workflow. Files, not folders: one folder (workflows) holds a fifth of the tier and made its
shard twice as long as the others (GitHub run 45666948572). `--by-count` (a suite with no perf baseline: the builder's) weighs
each file by its count of tests alone, said on the command line, never a quiet fallback for a missing baseline."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _scan_files import scan_rglob  # noqa: E402  (hidden folders, a nested worktree among them, are never walked)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fichero-server" / "tests"))
from perf_ratchet import NOISE_FLOOR_MS  # noqa: E402  (stdlib only: the floor under which the ratchet keeps no row)

_TEST = re.compile(r"^\s*(?:async\s+)?def test_", re.MULTILINE)


def entries(root: Path, by_count: bool = False) -> list[tuple[str, float]]:
    rootdir = root.resolve().parent.parent  # the pytest rootdir the ratchet's node ids are relative to
    recorded: dict[str, float] = {}
    for key, row in ({} if by_count else json.loads((root.parent / "perf_baseline.json").read_text(encoding="utf-8"))).items():
        if key.startswith("test::") and "ms" in row:
            path = key.removeprefix("test::").split("::", 1)[0]
            recorded[path] = recorded.get(path, 0.0) + row["ms"]
    out = []
    for p in sorted(scan_rglob(root, "test_*.py")):
        if "__pycache__" not in p.parts:
            n = max(1, len(_TEST.findall(p.read_text(encoding="utf-8", errors="replace"))))
            out.append((str(p), recorded.get(p.resolve().relative_to(rootdir).as_posix(), 0.0) + n * NOISE_FLOOR_MS))
    return out


def shards(items: list[tuple[str, float]], total: int) -> list[list[str]]:
    load, out = [0.0] * total, [[] for _ in range(total)]
    for path, n in sorted(items, key=lambda x: (-x[1], x[0])):
        i = load.index(min(load))
        load[i] += n
        out[i].append(path)
    return [sorted(s) for s in out]


def main(argv: list[str]) -> int:
    by_count = argv[3:] == ["--by-count"]
    if len(argv) != 3 + by_count:
        print(__doc__.splitlines()[0], file=sys.stderr)
        return 2
    root, shard, total = Path(argv[0]), int(argv[1]), int(argv[2])
    if not 1 <= shard <= total:
        print(f"shard {shard} is not in 1..{total}", file=sys.stderr)
        return 2
    print(" ".join(shards(entries(root, by_count), total)[shard - 1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
