"""local.train.swift-shards (#8600, item 2): a selected Swift run is split into shards that run at once, one per build runner entry
(the iMac's gate dirs, the Pro's when it is listed), each shard through `check_tool.swift_tests` itself (so each builds or reuses its
own runner's products and keeps every retry, budget and not-run rule). The split is balanced by the suites' seconds from the last runs."""
from __future__ import annotations

import json
import re
import statistics
import threading
from dataclasses import replace

from fichero_builder import journal

TIMINGS = "swift-suite-seconds.json"
_XCTEST = re.compile(r"Test Suite '(\w+)' (?:passed|failed) at [^\n]*\n\s*Executed \d+ tests?, with \d+ failures? \(\d+ unexpected\) in ([\d.]+)")
_TESTING = re.compile(r"Suite (\w+) (?:passed|failed) after ([\d.]+) seconds")


def suite_seconds(log: str) -> dict[str, float]:
    """Each suite's seconds as a run's log states them (XCTest's `Executed ... in N` and Swift Testing's `Suite X passed after N seconds`)."""
    return {m.group(1): float(m.group(2)) for rx in (_XCTEST, _TESTING) for m in rx.finditer(log)}


def timings() -> dict[str, float]:
    try:
        return json.loads((journal.STATE / TIMINGS).read_text())
    except (OSError, ValueError):
        return {}


def remember(log: str) -> None:
    """Keep the latest seconds of each suite the log timed."""
    got = suite_seconds(log)
    if got:
        journal.STATE.mkdir(parents=True, exist_ok=True)
        (journal.STATE / TIMINGS).write_text(json.dumps({**timings(), **got}, sort_keys=True))


def split(suites: list[str], n: int, seconds: dict[str, float]) -> list[list[str]]:
    """`n` groups holding every suite exactly once, the longest first into the lightest group (a suite with no timing weighs the median of
    the timed ones, else 1). Empty groups are dropped."""
    key = lambda s: s.rpartition("/")[2]  # noqa: E731 - the timing is kept by suite name, the selection is `target/suite`
    known = [seconds[key(s)] for s in suites if key(s) in seconds]
    guess = statistics.median(known) if known else 1.0
    groups: list[list[str]] = [[] for _ in range(n)]
    load = [0.0] * n
    for s in sorted(set(suites), key=lambda s: (-seconds.get(key(s), guess), s)):
        i = load.index(min(load))
        groups[i].append(s)
        load[i] += seconds.get(key(s), guess)
    return [g for g in groups if g]


def merge(rows: list[dict]) -> dict:
    """The result of all shards: green only when every shard is; else the red shards' (their cases, counts and tails together), else the
    first shard that did not run."""
    if all(r.get("ok") for r in rows):
        return {**rows[0], "stdout_tail": f"swift-tests: {len(rows)} shards\n" + "\n".join(r.get("stdout_tail", "") for r in rows),
                "results": [x for r in rows for x in r.get("results", [])]}
    red = [r for r in rows if not r.get("ok") and not r.get("not_run")]
    if not red:
        return next(r for r in rows if not r.get("ok"))
    return {**red[0], "stdout_tail": "\n".join(r.get("stdout_tail", "") for r in red), "stderr_tail": "\n".join(r.get("stderr_tail", "") for r in red if r.get("stderr_tail")),
            "results": [x for r in red for x in r.get("results", [])], "failing": sorted({n for r in red for n in r.get("failing", [])}),
            "failures": sum(r.get("failures", 0) for r in red), "seconds": max(r.get("seconds", 0) for r in red)}


def run(cfg, hosts: tuple, only: list[str], run_one) -> dict:
    """`only` split over the first `cfg.swift_shards` of `hosts`, every shard at once. `run_one(cfg, names)` is `swift_tests` for one shard on
    the one runner `cfg` names; a shard whose runner did not run it is run on each other runner in turn."""
    groups = split(list(only), min(cfg.swift_shards, len(hosts)), timings())
    rows: list[dict | None] = [None] * len(groups)

    def shard(i: int) -> None:
        row: dict = {}
        for h in (*hosts[i:], *hosts[:i]):  # its own runner first, then the others
            row = run_one(replace(cfg, build_remote=h, build_remotes=(h,), night_build_remotes=(), swift_shards=0), groups[i])
            if row.get("ok") or not row.get("not_run"):
                break
        rows[i] = row
    ts = [threading.Thread(target=shard, args=(i,)) for i in range(len(groups))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    if None in rows:  # a shard thread died: never a green made of the shards that answered
        raise RuntimeError("a swift-tests shard ended without a result")
    return merge(rows)
