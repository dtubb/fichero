#!/usr/bin/env python3
"""#9185: which integration head the nightly release builds. Reads JSON on stdin, `{"commits": [{"sha", "checks": {name: conclusion}}] (newest first),
"last_released": sha, "release_check": name}`, prints `{"sha", "skip"}`: the newest head whose required check-runs are all
`success`, or an empty sha and the reason the night is skipped (the workflow comments it on #9179)."""
from __future__ import annotations

import json
import sys

REQUIRED = ("train-gate",)  # tests.yml's one job that needs every tier; it runs on the train/** push whose candidate sha integration takes (guards.yml and swift.yml run on dispatch or on some pushes only, so their check-runs are not on integration commits)


def pick(commits: list[dict], last_released: str = "", release_check: str = "") -> dict:
    def reds(c, names):
        return [n for n in names if c["checks"].get(n) != "success"]
    green = next((c for c in commits if not reds(c, REQUIRED)), None)
    if green is None:
        why = "; ".join(f"{c['sha'][:8]}: {', '.join(reds(c, REQUIRED))}" for c in commits[:3])
        return {"sha": "", "skip": f"no green head in the last {len(commits)} commits (red or missing: {why})"}
    if green["sha"] == last_released:
        return {"sha": "", "skip": f"no new green head: {green['sha'][:8]} is the last released"}
    if release_check and (bad := reds(green, [release_check])):
        return {"sha": "", "skip": f"release check red on {green['sha'][:8]}: {', '.join(bad)}"}
    return {"sha": green["sha"], "skip": ""}


if __name__ == "__main__":
    d = json.load(sys.stdin)
    print(json.dumps(pick(d["commits"], d.get("last_released", ""), d.get("release_check", ""))))
