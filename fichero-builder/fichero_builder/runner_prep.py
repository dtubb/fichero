"""local.speed.runner-prepares-its-own-tree: a remote rung's tree is made ON the runner, from the runner's own clone.

The Pro sends commit objects (a `git bundle` of only what the runner lacks, a few KB for a step) and a script; the runner keeps a
clone at `<gate>/repo`, makes a worktree of the step's sha, verifies it (`rev-parse HEAD` is the sha, status is clean) and only then
lays the pinned copy's check files over it (`git archive <pinned sha>`), or checks the head's test files out over a base tree. The Pro
makes no check tree, tars nothing and copies nothing for such a rung."""
from __future__ import annotations

import shlex
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass, field

from fichero_builder import client


@dataclass
class TreeSpec:
    """What a check tree is, so it can be made where it runs. `made`: the directory `dest` holds the files on this machine
    (a lazy tree is made only when a local consumer needs it: `check_tool._materialize`)."""
    repo: str                 # the worker's clone: the commit's objects come from here
    sha: str                  # the commit the tree is
    dest: str = ""            # the local directory (empty until made when lazy)
    since: str = ""           # a commit the runner very likely has: the bundle leaves its history out
    pinned: str = ""          # the pinned copy's directory (a git repo), its check files laid over the tree
    overlay: tuple = ()       # those files, relative
    checkout_sha: str = ""    # a base tree: these files of this commit are put over `sha`
    checkout_files: tuple = ()
    made: bool = True
    lock: threading.Lock = field(default_factory=threading.Lock)


def _git(repo: str, *args: str, stdin: bytes | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", repo, *args], input=stdin, capture_output=True)


def _head(repo: str) -> str:
    return _git(repo, "rev-parse", "HEAD").stdout.decode().strip()


def spec_of_checkout(path: str) -> TreeSpec:
    """A clean git checkout that is not a registered check tree: its HEAD is the tree. A dirty one is refused: the runner makes its tree
    from commits, so an uncommitted file would never reach it."""
    sha = _head(path)
    if not sha or _git(path, "status", "--porcelain").stdout.strip():
        raise OSError(f"{path} is not a clean git checkout: a runner makes its tree from a commit")
    return TreeSpec(repo=path, sha=sha, dest=path)


def pinned_sha(spec: TreeSpec) -> str:
    """The pinned copy's commit, refused when its overlay files differ from it (the runner gets them from the commit, so a
    hand-edited pinned file would never reach it: fail, never judge by a different file)."""
    if not spec.overlay:
        return ""
    if _git(spec.pinned, "diff", "--quiet", "HEAD", "--", *spec.overlay).returncode:
        raise OSError(f"the pinned copy {spec.pinned} differs from its commit: a runner cannot get the files it holds")
    return _head(spec.pinned)


def _bundle(repo: str, shas: list[str], since: str) -> bytes:
    """A bundle of `shas` without `since`'s history, through private refs that are deleted again (never a branch, never pushed)."""
    tag = uuid.uuid4().hex[:8]  # two runs bundling one commit at once must not delete each other's ref
    refs = {f"refs/builder/check/{tag}-{s[:12]}": s for s in shas}
    try:
        for ref, s in refs.items():
            _git(repo, "update-ref", ref, s)
        r = _git(repo, "bundle", "create", "-", *refs, *([f"^{since}"] if since else []))
    finally:
        for ref in refs:
            _git(repo, "update-ref", "-d", ref)
    if r.returncode:
        raise OSError(f"bundle failed: {r.stderr.decode(errors='replace')[-200:]}")
    return r.stdout


_GATES: dict = {}  # one prepare at a time per gate dir: two fetches or worktree adds in one clone race on its ref and worktree locks


def prepare(ssh, host: str, rdir: str, spec: TreeSpec) -> dict:
    with _GATES.setdefault(f"{host}:{rdir.rsplit('/', 1)[0]}", threading.Lock()):
        return _prepare(ssh, host, rdir, spec)


def _prepare(ssh, host: str, rdir: str, spec: TreeSpec) -> dict:
    """The tree `spec` at `rdir` (an empty dir the caller made in the gate dir) on `host`. `ssh(host, script, timeout_s, stdin)` is
    check_tool._ssh. OSError names what failed. Returns {prep_s, bundle_bytes, pro_s}: wall seconds, bytes sent, and the seconds
    this machine spent making the bundle."""
    t0 = time.time()
    gate = rdir.rsplit("/", 1)[0]
    repo = f"{gate}/repo"
    pin = pinned_sha(spec)
    wanted = [s for s in dict.fromkeys([spec.sha, spec.checkout_sha, pin]) if s]
    for src, shas in ((spec.repo, [spec.sha, spec.checkout_sha]), (spec.pinned, [pin])):  # a sha this machine lacks is named before any bundling
        for s in shas:
            if s and _git(src, "cat-file", "-e", f"{s}^{{commit}}").returncode:
                raise OSError(f"{s[:12]} is not a commit in {src}: nothing to send to {host}")
    probe_script = (f"cd {shlex.quote(gate)} && {{ [ -d repo/.git ] || git init -q repo; }} && cd repo && "
                    '[ -n "$(git for-each-ref --count=1)" ] || echo "empty"; '  # the clone's HEAD never exists; a seeded one holds refs/builder/seed
                    f"for s in {' '.join(wanted)} {shlex.quote(spec.since) if spec.since else 'HEAD'}; do "
                    'git cat-file -e "$s^{commit}" 2>/dev/null || echo "missing $s"; done')

    def probe() -> tuple[bool, set]:
        r = ssh(host, probe_script, 60)
        if r.returncode:
            raise OSError(f"{host}: no clone: {r.stderr.decode(errors='replace').strip()[-300:]}")
        lines = r.stdout.decode().splitlines()
        return "empty" in lines, {ln.split()[1] for ln in lines if ln.startswith("missing ")}
    empty, missing = probe()
    if empty or (spec.since and spec.since in missing):  # a clone with no history is seeded from the public remote, so the bundle holds only what is missing
        url = _git(spec.repo, "remote", "get-url", "origin")
        if url.returncode:
            raise OSError(f"{host}: clone has no history and {spec.repo} has no origin to seed it from")
        branch = client.land_branch(spec.pinned or spec.repo)
        seed = ssh(host, f"cd {shlex.quote(repo)} && git fetch -q {shlex.quote(url.stdout.decode().strip())} +refs/heads/{shlex.quote(branch)}:refs/builder/seed", 600)
        if seed.returncode:
            raise OSError(f"{host}: seeding the clone failed: {seed.stderr.decode(errors='replace').strip()[-300:]}")
        _, missing = probe()
    since = "" if spec.since in missing or not spec.since or _git(spec.repo, "cat-file", "-e", f"{spec.since}^{{commit}}").returncode else spec.since
    sent, pro_s = 0, 0.0
    for src, shas in ((spec.repo, [s for s in (spec.sha, spec.checkout_sha) if s in missing]), (spec.pinned, [pin] if pin in missing else [])):
        if not shas:
            continue
        b0 = time.time()
        data = _bundle(src, list(dict.fromkeys(shas)), since)
        pro_s += time.time() - b0
        sent += len(data)
        refs = "'refs/builder/check/*:refs/builder/check/*'"
        up = ssh(host, f"cd {shlex.quote(repo)} && cat > ../in-{rdir.rsplit('/', 1)[1]}.bundle && git fetch -q ../in-{rdir.rsplit('/', 1)[1]}.bundle {refs}; rc=$?; "
                       f"rm -f ../in-{rdir.rsplit('/', 1)[1]}.bundle; exit $rc", 600, data)
        if up.returncode:
            raise OSError(f"{host}: fetch failed: {up.stderr.decode(errors='replace').strip()[-300:]}")
    q = shlex.quote
    steps = [f"cd {q(repo)}", "git worktree prune", f"git worktree add --detach -q {q(rdir)} {spec.sha}", f"cd {q(rdir)}",
             # verified at the exact sha before anything is laid over it
             f'[ "$(git rev-parse HEAD)" = {spec.sha} ]', '[ -z "$(git status --porcelain)" ]']
    if spec.checkout_files:
        steps.append(f"git checkout -q {spec.checkout_sha} -- {' '.join(map(q, spec.checkout_files))}")
    if spec.overlay:
        steps.append(f"git archive {pin} -- {' '.join(map(q, spec.overlay))} | tar -x -C {q(rdir)}")
    forget = f"git -C {q(repo)} for-each-ref --format='%(refname)' refs/builder/check | xargs -n1 git -C {q(repo)} update-ref -d"  # the worktree keeps its commit; the refs only grow the clone
    made = ssh(host, " && ".join(steps) + f"; rc=$?; {forget}; exit $rc", 600)
    if made.returncode:
        raise OSError(f"{host}: tree not made at {spec.sha[:9]}: {(made.stderr.decode(errors='replace').strip() or 'verification failed')[-200:]}")
    return {"prep_s": round(time.time() - t0, 2), "bundle_bytes": sent, "pro_s": round(pro_s, 2)}


def drop(ssh, host: str, rdir: str) -> None:
    """Remove a runner tree and its worktree registration."""
    gate = rdir.rsplit("/", 1)[0]
    ssh(host, f"cd {shlex.quote(gate)}/repo 2>/dev/null && git worktree remove --force {shlex.quote(rdir)} 2>/dev/null; "
              f"rm -rf {shlex.quote(rdir)}; cd {shlex.quote(gate)}/repo 2>/dev/null && git worktree prune", 120)


def sysdisk_watch(machines, host: str, row: dict, prev: dict | None = None) -> None:
    """The runner `host`'s system data volume against its machine's `sys_min_free_gb` (2026-12-10: the iMac's internal disk filled to 100%
    while the watched gate disk had 13 GB: the unified log broke and every Swift runner was benched). `prev` is the host's previous
    runner row (the queue's RUNNERS). When the volume is under the floor and `prev` was not, ONE alert row names the machine,
    the free space and the biggest directories the builder user can read; later probes under the floor add nothing and run no `du`."""
    from fichero_builder import check_tool as ct
    low = ct.sys_low_why(machines, host, row)
    if not low or ct.sys_low_why(machines, host, prev or {}):  # not under the floor, or the previous row already was: the alert is out
        return
    r = ct._ssh(host, "du -xk -d 3 /Users /Library /private/var /opt 2>/dev/null | sort -rn | head -8", 90)
    dirs = "; ".join(f"{ln.split(None, 1)[1]} {int(ln.split()[0]) / 1048576:.1f} GiB" for ln in r.stdout.decode(errors="replace").splitlines() if ln.split() and ln.split()[0].isdigit() and len(ln.split(None, 1)) == 2)
    ct._rung_alert("system-disk", f"{low}: no Swift or test run starts there. Biggest readable directories: {dirs or 'none readable'}"[:300])


def python_watch(name: str, row: dict, prev: dict | None = None) -> None:
    """#8288: a configured gate whose interpreter is missing (the probe's `python_ok` False): ONE alert when the previous row did not say so."""
    if row.get("python_ok") is False and (prev or {}).get("python_ok") is not False:
        from fichero_builder import check_tool as ct
        ct._rung_alert("gate-no-interpreter", f"the gate {name} has no interpreter: no check is sent there until it is provisioned (runner_prep)"[:300])


HOST_DOWN: dict = {}  # host -> when an ssh to it timed out (local.runners.host-down-skip, #8489)
HOST_DOWN_S = 600  # 2026-12-23: 550 `ssh m4: timed out after 30 s` rows in one night; a timed-out host is tried once per this window


def host_down(host: str) -> bool:
    """Did an ssh to `host` time out less than HOST_DOWN_S ago? Its probe and its gate tries wait for the window to end."""
    t = HOST_DOWN.get(host)
    return t is not None and time.time() - t < HOST_DOWN_S


def note_host(host: str, row: dict) -> dict:
    """A probe's `row` for `host`: a timeout marks the host down, an answer clears the mark; the row, unchanged."""
    if row.get("reachable"):
        HOST_DOWN.pop(host, None)
    elif "timed out" in (row.get("detail") or ""):
        HOST_DOWN[host] = time.time()
    return row
