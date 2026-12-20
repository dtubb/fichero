"""local.speed.guards-may-come-from-actions (#8091): the row `check_tool.push_blocker` reads before a check sends its head to GitHub.

The repo is public, so a push publishes the batch: push_blocker lets it through only on a security row that ran gitleaks over the
batch and found nothing new. With `[train].security_perf` the scanners are owed to the train (`check_tool.SCANS_OWED`) and the
check's security row never shows gitleaks, so no check could push at all. `push_scan` then runs gitleaks alone over since..head on a
runner, the way the security rung runs its full scan (`scripts/security_scan_run.py --only gitleaks`). It fails closed: gitleaks
missing or unpinned, no report written, a timeout, its own lock busy, no reachable runner or any finding leaves no `gitleaks_clean`, so
nothing is pushed and the rung runs on the Macs with an `actions-local` row saying why."""
from __future__ import annotations

from dataclasses import replace

PUSH_SCAN_LOCK_S = 120.0  # how long the scan waits for the push scans' own lock; past it the head is not pushed and the rung runs here
PUSH_DIR = "push-scan"  # under each runner's gate dir: the push scan's own security.git, security-tree and heavy lock


def own_runner(cfg, runner: str, sub: str = PUSH_DIR):
    """`cfg` for a push scan on `runner`: a gate dir of its own (`<gate>/push-scan`) and a build lock of its own, so gitleaks over a few
    commits never queues behind a Swift build, and never shares the security rung's `scan` ref or tree (two scans of one folder could
    scan the other's head). Its venv is the gate's (a symlink) and its bare repo borrows the gate's objects, so a push sends the batch."""
    from fichero_builder import check_tool as ct
    host, _, base = runner.partition(":")
    gate, own = ct._remote_arg(base or "."), ct._remote_arg(f"{base or '.'}/{sub}")
    ct._ssh(host, f"mkdir -p {own} && ln -sfn ../venv {own}/venv && {{ test -d {own}/security.git || {{ git init --bare -q {own}/security.git"
                  f" && test -d {gate}/security.git/objects && (cd {gate}/security.git/objects && pwd -P) > {own}/security.git/objects/info/alternates; }}; }}", 60)
    return replace(cfg, build_remote=f"{host}:{base or '.'}/{sub}", build_lock=f"{cfg.build_lock}.{sub}" if cfg.build_lock else "")


def rung_runner(cfg, table: dict, name: str, runner: str = ""):
    """`cfg` for the security rung or the engine perf rung (#6589: both waited on the iMac's Swift build lock for 224-263 s): with
    `remote` set in the rung's table (`[check.security]`, `[check.perf]`) it runs on that runner entry, or on `runner` when the security
    loop falls back to another, in a gate dir of its own (a `<name>-rung` folder under the gate: its tree, its security.git, its heavy
    lock) under a build lock of its own, so it overlaps the Swift build. Without `remote`: `cfg` on `runner` (or as it is), as before."""
    if not table.get("remote"):
        return replace(cfg, build_remote=runner) if runner else cfg
    return replace(own_runner(cfg, runner or table["remote"], f"{name}-rung"), build_tree="")  # no stable Xcode tree: it is the Swift build's, and this rung's lock does not guard it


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
            r = ct._security_on(root, since, head, own_runner(cfg, runner), [], pins, False, only="gitleaks", lock_wait_s=PUSH_SCAN_LOCK_S)
        except TimeoutError as e:
            why.append(f"{runner}: push-scan lock busy ({e})")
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
