"""local.speed.guards-may-come-from-actions (#8091): the row `check_tool.push_blocker` reads before a check sends its head to GitHub.

The repo is public, so a push publishes the batch: push_blocker lets it through only on a security row that ran gitleaks over the
batch and found nothing new. With `[train].security_perf` the scanners are owed to the train (`check_tool.SCANS_OWED`) and the
check's security row never shows gitleaks, so no check could push at all. `push_scan` then runs gitleaks alone over since..head on a
runner, the way the security rung runs its full scan (`scripts/security_scan_run.py --only gitleaks`). It fails closed: gitleaks
missing or unpinned, no report written, a timeout, a busy lock, no reachable runner or any finding leaves no `gitleaks_clean`, so
nothing is pushed and the rung runs on the Macs with an `actions-local` row saying why."""
from __future__ import annotations

from dataclasses import replace

PUSH_SCAN_LOCK_S = 120.0  # how long the scan waits for a runner's build lock; past it the head is not pushed and the rung runs here


def push_scan(root, since: str, head: str, cfg, row: dict | None) -> dict | None:
    """`row` (the security rung's) when it already shows gitleaks, or the scanners are not owed, or security is not configured; else
    the gitleaks-only scan's row from the first runner that has gitleaks (one try per Mac), or a not-run row naming each runner's fault."""
    from fichero_builder import check_tool as ct
    if (row or {}).get("gitleaks_clean") is True or not ct.SCANS_OWED[0] or not cfg.security:
        return row
    return gitleaks_scan(root, since, head, cfg)


def gitleaks_scan(root, since: str, head: str, cfg) -> dict:
    """gitleaks alone over since..head (`root` a tree whose HEAD is `head`) on the first runner that has it, one try per Mac: its row
    (gitleaks_clean only when it ran clean), or a not-run row naming each runner's fault. The train's hosted report uses it too."""
    from fichero_builder import check_tool as ct
    pins, tried, why = dict((cfg.security or {}).get("pins") or {}), set(), []
    for runner in [cfg.build_remote, *[x for x in ct._runners(cfg) if x != cfg.build_remote]] if cfg.build_remote else []:
        if runner.partition(":")[0] in tried:
            continue  # the same Mac in another folder has the same tools
        tried.add(runner.partition(":")[0])
        try:
            r = ct._security_on(root, since, head, replace(cfg, build_remote=runner), [], pins, False, only="gitleaks", lock_wait_s=PUSH_SCAN_LOCK_S)
        except TimeoutError as e:
            why.append(f"{runner}: build lock busy ({e})")
            continue
        if "_runner_refused" not in r:
            return {**r, "push_scan": "gitleaks"}
        why.append(f"{runner}: {', '.join(r['_runner_refused'])}")
    return {"ok": True, "skipped": False, "not_run": True, "push_scan": "gitleaks", "results": [], "stderr_tail": "",
            "stdout_tail": "gitleaks-only push scan not run: " + ("; ".join(why) or "no [check].build_remote")}


def gate(seen: dict, root, since: str, head: str, cfg, scan) -> dict | None:
    """The ladder's push-gate row, made once per check in `seen["push"]` over `scan()` (the security row)."""
    if "push" not in seen:
        seen["push"] = push_scan(root, since, head, cfg, scan())
    return seen["push"]
