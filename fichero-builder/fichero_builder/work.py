"""`builder work`: the chain a person ran by hand, as ONE process (dev-workflows.tool.work).

run -> rebase -> patches -> fetch -> check -> review -> land, each step a journal row (event "work": step, ok, detail). It stops with
`QUESTION: <why>` (exit 2) on a worker that did not finish, a red check, a NOT READY review or a refused land, and it only
prints the push line; nothing here pushes. Each step is a module function so a test replaces it."""
from __future__ import annotations

import contextlib
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path

from fichero_builder import affected, check_tool, client, codemap, git_locks, jail, journal, land_tool, landed, models, pytest_slots

SCRIPTS = client.scripts_dir()  # the checkout's scripts; do_review takes [harness].scripts_dir from the pinned rules


def _git(repo, *args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def _jail(a):
    rules = Path(a.pinned) / "harness.toml"
    if not rules.is_file() and getattr(a, "repin", None):
        # another lane's landing removes every older pinned copy while no ladder slot is held, and the rebase runs before the slot
        # (batch-25, 2026-11-05 00:50: the copy went 6 s before this read): pin again from the current base
        a.pinned = a.repin()
        rules = Path(a.pinned) / "harness.toml"
    j = jail.load(a.pinned)
    if j is None or not j.user or not j.workroot:
        why = "is missing" if not rules.is_file() else "has no [jail] user and workroot"
        raise jail.JailMissing(f"{rules} {why}: the worker side of the chain has nowhere to run")
    return j


def owner_tree(a) -> bool:
    """A worktree outside the jail's workroot: an external lane's own checkout (land-*, lane-*), which the worker cannot read.
    Its chain steps run as the owner, whose tree it is (soak 2026-11-02: ie-batch2 in land-ie)."""
    if not getattr(a, "external", False):  # only the queue's external lanes; a worker's tree is always the jail's
        return False
    root = os.path.realpath(_jail(a).workroot) + "/"
    return not os.path.realpath(str(a.worktree)).startswith(root)


def shared_state(a) -> Path:
    """`<[jail].workroot>/state`: the one folder both users read (the worker's journal, patches and bundle live here); for an
    owner's tree, the owner's own journal dir (the shared one is the worker's and the owner cannot write it)."""
    return Path(journal.STATE) / "owner-trees" if owner_tree(a) else Path(_jail(a).workroot) / "state"


def as_worker(a, script: str) -> subprocess.CompletedProcess:
    """`script` as the jail user from the workroot: the owner cannot read the worker's session files or git in its tree.
    The one place the chain crosses the user boundary; a test replaces it."""
    j = _jail(a)
    if owner_tree(a):
        return subprocess.run(["sh", "-c", script], capture_output=True, text=True, cwd=str(a.worktree))
    return subprocess.run([j.sudo, "-n", "-H", "-u", j.user, "sh", "-c", f"cd {shlex.quote(j.workroot)} && {script}"],
                          capture_output=True, text=True, cwd=j.workroot or "/")  # never the caller's cwd: the jail user cannot read it (2026-11-04: getcwd)


def _shared_rows(a) -> list[dict]:
    return journal.read_cached(shared_state(a) / "journal.jsonl")  # the worker writes this file: only the bytes added since the last read are parsed


def pinned_package(pinned) -> Path:
    """The folder that holds the builder package, for PYTHONPATH: the pinned copy's when it has one at [harness].package_dir (the
    jail user cannot read the owner's checkout), else this checkout's."""
    rel = client.package_dir(pinned)
    if (Path(pinned) / rel).is_dir():  # #6466
        return (Path(pinned) / rel).parent
    return Path(__file__).resolve().parents[1]


def run_cmd(a, model: str, *extra) -> str:
    """The `builder run` command line the jail user runs (the one-brief path, and the queue's long-running session with --feed)."""
    py = check_tool.load(a.pinned).python or sys.executable
    pkg = pinned_package(a.pinned)
    # the workroot bin first: a runner Mac with no Homebrew of the builder account (the iMac) keeps tmux and claude there (2026-12-04 move)
    path = ":".join([*([str(Path(_jail(a).workroot) / "bin")] if _jail(a).workroot else []), "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"])
    if _jail(a).workroot:  # #8262: the worker's `pytest` is the test-slot wrapper, first on its PATH
        path = ":".join(p for p in (pytest_slots.install_wrapper(_jail(a).workroot, _jail(a).test_slots), path) if p)
    return codemap.index_prefix(a.pinned, a.worktree) + " ".join(["PATH=" + shlex.quote(path), "PYTHONPATH=" + shlex.quote(str(pkg)), shlex.quote(py), "-m fichero_builder run",
                     *(f"{k} {shlex.quote(str(v))}" for k, v in (
                         ("--worktree", a.worktree), ("--brief", a.brief), ("--root", a.root), ("--pinned", a.pinned), ("--name", a.name), ("--model", model),
                         ("--kind", a.kind), ("--session", a.session), ("--tick", a.tick), ("--state", shared_state(a)))),
                     *(shlex.quote(str(x)) for x in extra)])


def ensure_worktree(a, new_branch: str) -> str:
    """As the worker, when the worktree is missing: `<workroot>/root` makes it on a new branch at --base, else origin's head of the
    land branch. '' or why it could not. The path is checked first, so an existing tree costs no sudo."""
    if Path(a.worktree).exists():
        return ""
    q, g, branch = shlex.quote, shlex.quote(jail_git()), tomllib.loads((Path(a.pinned) / "harness.toml").read_text())["land"]["branch"]
    root = q(str(Path(_jail(a).workroot) / "root"))
    base, pre = getattr(a, "base", "") or "origin/" + branch, ""
    if bundle := getattr(a, "base_bundle", ""):  # #6466: a head the worker's origin lacks, fetched from the owner's bundle
        base = f"base-{new_branch}"
        pre = f"{g} -C {root} fetch -q --no-tags -- {q(bundle)} +refs/heads/{q(base)}:refs/heads/{q(base)} && "  # the bundle carries that one ref
    add = f"{g} -C {root} worktree add -q -b {q(new_branch)} {q(str(a.worktree))} {q(base)}"
    r = as_worker(a, f"{g} -C {root} fetch -q origin {q(branch)} && {pre}{add}")
    if r.returncode and f"a branch named '{new_branch}' already exists" in (r.stderr + r.stdout):
        # 2026-11-27 11:17: runner-reliability's lane-runner-reliability from 11-16, fully merged, stopped the lane's new tree. A branch
        # origin already holds is deleted (as the worker) and the add tried once more; an unmerged one is the alert as before
        merged = as_worker(a, f"{g} -C {root} merge-base --is-ancestor {q(new_branch)} {q('origin/' + branch)}")
        if merged.returncode == 0 and as_worker(a, f"{g} -C {root} branch -D {q(new_branch)}").returncode == 0:
            journal.append("cleanup", lane=a.name, step="", state="merged-branch-deleted",
                           detail=f"{new_branch} was fully merged into origin/{branch}: deleted so the lane's tree can be made")
            r = as_worker(a, f"{pre}{add}")
    return "" if r.returncode == 0 else f"the worktree could not be made: {(r.stderr or r.stdout).strip()[-300:]}"


def restore_head(a, head: str, bundle_of=None) -> str:
    """#9314: a retry or a fresh session whose tree was reset behind the step's recorded head starts from that head, not from the base.
    A tree whose HEAD is an ancestor of `head` is moved to it (`reset --hard`), fetching the head from `bundle_of()` (a (path, ref)
    pair, called only when the tree lacks the object). A tree that already holds `head`, or a dirty one, is left as it is; a tree
    neither behind nor ahead of `head` is named, not moved. '' or why."""
    if not head or not Path(a.worktree).exists():
        return ""
    g, wt = shlex.quote(jail_git()), shlex.quote(str(a.worktree))
    if as_worker(a, f"{g} -C {wt} cat-file -e {head}^{{commit}}").returncode and bundle_of:
        bundle, ref = bundle_of()
        r = as_worker(a, f"{g} -C {wt} fetch -q --no-tags {shlex.quote(str(bundle))} {shlex.quote('refs/heads/' + ref)}")
        if r.returncode:
            return f"the step's head {head[:9]} could not be fetched into the tree: {(r.stderr or r.stdout).strip()[-200:]}"
    if as_worker(a, f"{g} -C {wt} merge-base --is-ancestor {head} HEAD").returncode == 0:
        return ""  # the tree holds the head (and maybe commits past it)
    cur = as_worker(a, f"{g} -C {wt} rev-parse --short HEAD").stdout.strip()
    if as_worker(a, f"{g} -C {wt} merge-base --is-ancestor HEAD {head}").returncode:
        return f"the tree is at {cur}, neither behind nor ahead of the step's head {head[:9]}: not moved"
    if as_worker(a, f"{g} -C {wt} status --porcelain --untracked-files=no").stdout.strip():
        return f"the tree is at {cur}, behind the step's head {head[:9]}, and has uncommitted changes: not moved"
    r = as_worker(a, f"{g} -C {wt} reset -q --hard {head}")
    if r.returncode:
        return f"the step's head {head[:9]} could not be restored: {(r.stderr or r.stdout).strip()[-200:]}"
    journal.append("rebase", lane=a.name, branch="", state="head-restored", detail=f"the tree was at {cur}, behind the step's head {head[:9]}: reset to it")
    return ""


def do_run(a, model: str) -> str:
    """`builder run` as the jail user; the end is read from the SHARED journal (the cost row, and the worker row's worktree)."""
    j = _jail(a)
    j.require()
    if why := ensure_worktree(a, a.name):
        raise RuntimeError(why)
    before = len(_shared_rows(a))
    codemap.provide_all(a.pinned)
    cmd = run_cmd(a, model)
    r = as_worker(a, cmd)
    if r.returncode == codemap.INDEX_FAILED:
        why = f"the worker did not start: {(r.stderr or r.stdout).strip()[-300:]}"
        journal.append("refused", task=a.name, reason=why)
        raise RuntimeError(why)
    if r.stdout.strip():
        print(r.stdout.strip())
    new = _shared_rows(a)[before:]
    mine = [x for x in new if x.get("task") == a.name]
    if not any(x.get("event") == "worker" and x.get("worktree") == str(a.worktree) for x in mine):
        raise RuntimeError(f"the worker never started (exit {r.returncode}): {(r.stderr or r.stdout).strip()[-300:] or 'no output'}")
    ends = [x["end"] for x in mine if x.get("event") == "cost" and x.get("end") and x["end"] != "handoff"]
    if not ends:
        raise RuntimeError(f"the worker left no end row in the shared journal (exit {r.returncode})")
    return ends[-1]


REBASE_CONFLICT = "\n\nREBASE CONFLICT\n"  # do_rebase's why carries the worker's fix text after this mark (run.rebase-conflict-fix-round)


def conflict_text(a, branch: str, files: list[str], applying: str) -> str:
    """What the lane's worker is told when the loop's rebase stopped on a conflict: the files, the commits on origin/<branch> since the
    branch's base that touched them (sha and subject), and the instruction to rebase itself keeping both sides. Read after the abort."""
    g, wt = shlex.quote(jail_git()), shlex.quote(str(a.worktree))
    base = as_worker(a, f"{g} -C {wt} merge-base HEAD origin/{shlex.quote(branch)}").stdout.strip()
    paths = " ".join(shlex.quote(f) for f in files)
    log = as_worker(a, f"{g} -C {wt} log --format='%h %s' {shlex.quote(base)}..origin/{shlex.quote(branch)} -- {paths}").stdout.strip() if base and files else ""
    commits = "\n".join(f"- {ln}" for ln in log.splitlines()[:30]) or "- (none found: read `git log origin/" + branch + "` for the files)"
    return (f"The loop's rebase of this branch onto origin/{branch} stopped on a conflict and was aborted: your branch is as you left it."
            + (f" It stopped applying {applying}." if applying else "") + "\n"
            + "Conflicting files:\n" + "\n".join(f"- {f}" for f in files) + "\n"
            + f"Commits on origin/{branch} since your branch's base that touched them:\n{commits}\n"
            + f"Rebase onto origin/{branch} yourself (`git fetch origin && git rebase origin/{branch}`): rebase, not merge (a merge of "
            + f"origin/{branch} into your branch is replayed into the same conflict). Resolve each conflict keeping BOTH "
            + "sides: what those commits changed and what your branch changed; never drop either. Run the tests of the files you resolved, "
            + "finish the rebase, and end with the DONE line.")


ON_BASE = "ALREADY-ON-BASE"  # do_rebase's shell says the head already holds origin/<branch>
AUTOSTASH_KEPT = re.compile(r"autostash resulted in conflicts|applying them\s+resulted in conflicts")
NETWORK_BLIP = re.compile(r"unable to access|Could not resolve host|Failed to connect|Connection (timed out|reset)|early EOF")
NETWORK_RETRY_S = 20
NETWORK_PAUSE_S, NETWORK_PAUSE_MAX_S = 60, 600  # #8634: after a rebase ended on a network error, none runs for this long (doubling per failure in a row): no tick sleeps
_NET_DOWN = {"until": 0.0, "pause": 0}
NETWORK_DOWN = "the network is down"  # do_rebase's why starts with it when the retries ended on a network error: a retry later, never a conflict
REF_LOCK_RACE = re.compile(r"cannot lock ref '[^']+': is at [0-9a-f]+ but expected [0-9a-f]+")
REF_LOCK_TRIES, REF_LOCK_RETRY_S = 3, 2


def _patch_ids(repo, since: str, head: str) -> dict:
    """{patch-id: "<short sha> <subject>"} of the non-merge commits of since..head (git patch-id --stable)."""
    log = _git(repo, "log", "--no-merges", "--format=%H %s", f"{since}..{head}").stdout.splitlines()
    out = {}
    for line in log:
        sha, _, subject = line.partition(" ")
        diff = _git(repo, "show", "--no-color", "--format=", sha).stdout
        pid = subprocess.run([land_tool.GIT, "patch-id", "--stable"], input=diff, capture_output=True, text=True).stdout.split()
        if pid:
            out[pid[0]] = f"{sha[:9]} {subject}"
    return out


def foreign_commits(repo, since: str, head: str, others, landed: str = "") -> list[tuple[str, str]]:
    """[(other lane/step, "<sha> <subject>")] of the commits of since..head whose patch-id is one of another lane's unlanded step's
    commits (its own range over the same base). A commit whose patch-id is also in since..`landed` (origin/<land branch>) has landed:
    it is no lane's, so it is never matched. [] when none, or when nothing can be read. The same work on two lanes (#8564: the other's
    unlanded range is this head's patch set exactly) is matched only from the older head, by committer time: the newer copy goes on and
    the older one's hits say so, so one is told to drop, never both blocked on each other."""
    if not since or not others:
        return []
    try:
        since = since if re.fullmatch(r"[0-9a-f]{40}", since) else r_since(repo, since)  # a branch name: its sha in the engine repo
        mine, gone = _patch_ids(repo, since, head), set()
        if landed and not _git(repo, "cat-file", "-e", f"{landed}^{{commit}}").returncode:
            gone = set(_patch_ids(repo, since, landed))
            mine = {p: c for p, c in mine.items() if p not in gone}
        hits = []
        for key, other in others:
            if not other or _git(repo, "cat-file", "-e", f"{other}^{{commit}}").returncode:
                continue
            theirs = _patch_ids(repo, since, other)
            if mine and set(mine) == set(theirs) - gone:  # a copy of the same commits: the newest goes on
                if max((_git(repo, "log", "-1", "--format=%ct", x).stdout.strip(), x) for x in (head, other))[1] == head:
                    continue
                key = f"{key}, a newer copy of these same commits: drop this step"
            hits += [(key, mine[p]) for p in set(mine) & set(theirs)]
        return hits
    except (OSError, ValueError, RuntimeError):
        return []


def _net_down(why: str, raises: bool) -> str:
    """The why of a rebase that met a network outage; with `raises` (the queue's tick) it is a RuntimeError the tick queues again."""
    if raises:
        raise RuntimeError(f"{NETWORK_DOWN}: {why}")
    return f"{NETWORK_DOWN}: {why}"


def _union_line(g: str, p: str) -> str:
    """#8955: an append-only list's conflict as one shell line, run in the worktree: the three stages (base, integration's, the lane's)
    merged by `git merge-file --union`, so both sides' lines are kept, then added. A missing base (no common ancestor) is empty."""
    q = shlex.quote(p)
    return (f"d=$(mktemp -d) && {{ {g} show :1:{q} > $d/base || : > $d/base; }} && {g} show :2:{q} > $d/ours && {g} show :3:{q} > $d/theirs && "
            f"{g} merge-file -p --union $d/ours $d/base $d/theirs > {q}; rc=$?; rm -rf $d; [ $rc -eq 0 ] && {g} add -- {q}")


def do_rebase(a, branch: str, raises: bool = False) -> str:
    """As the worker: fetch origin and rebase the worktree onto origin/<branch>, so a lane that lands after another is judged
    on the range that will land. '' = done; otherwise why (the rebase aborted, never resolved here).
    What it resolves itself (manager 2026-11-04, #8955): a conflicted path in `[check].generated` takes upstream's copy and `[check].rebake`
    re-bakes it from the merged sources; one in `[check].append_only` keeps both sides' lines (git merge-file --union); then the rebase
    goes on. A round with a hand-written conflict aborts the rebase, names every conflicted path and writes no row: it is the worker's. After such a
    rebase the identity is re-baked once more at HEAD and, if that changed it, committed citing `[check].rebake_issue` with the
    lane's own trailers. One `rebake` journal row each."""
    q, g, wt = shlex.quote, shlex.quote(jail_git()), shlex.quote(str(a.worktree))
    git_locks.clear(lambda s: as_worker(a, s), str(a.worktree), a.name, git=jail_git())  # #8308: a killed git's lock must not stall this rebase
    before = as_worker(a, f"{g} -C {wt} rev-parse HEAD").stdout.strip()
    stashes = as_worker(a, f"{g} -C {wt} stash list").stdout.count("\n")
    # 2026-11-26 (app-bugs files-batch, builder-batch ci-actions-1): a worker told to rebase MERGED origin instead and resolved the
    # conflict there; rebasing that head replayed the commits around the merge into the same conflict, round after round. A head that
    # already holds origin/<branch> is taken as it is, merge commit and all (a train merges it, a landing is its fast-forward)
    cmd = (f"{g} -C {wt} fetch -q origin && {{ {g} -C {wt} merge-base --is-ancestor origin/{q(branch)} HEAD && echo {ON_BASE} || "
           f"{g} -C {wt} rebase -q --autostash origin/{q(branch)}; }}")
    if raises and time.time() < _NET_DOWN["until"]:  # only the queue's tick waits out the pause; a check chain's own rebase really tries the network
        return _net_down(f"the last rebase met a network error; the next try is in {int(_NET_DOWN['until'] - time.time())} s", raises)
    r = as_worker(a, cmd)
    if r.returncode and NETWORK_BLIP.search(r.stderr or r.stdout or ""):  # manager 2026-11-08: a GitHub blip is not a conflict; once more
        time.sleep(NETWORK_RETRY_S)
        r = as_worker(a, cmd)
    if r.returncode and NETWORK_BLIP.search(r.stderr or r.stdout or ""):  # #8634: an outage: the next tries wait, longer each time, without sleeping
        _NET_DOWN["pause"] = min(NETWORK_PAUSE_MAX_S, (_NET_DOWN["pause"] or NETWORK_PAUSE_S // 2) * 2)
        _NET_DOWN["until"] = time.time() + _NET_DOWN["pause"]
        return _net_down(f"the rebase onto origin/{branch} did not run: {(r.stderr or r.stdout).strip()[-200:]}", raises)
    _NET_DOWN.update(until=0.0, pause=0)
    for i in range(REF_LOCK_TRIES):  # two fetches into the shared object repo at once (2026-11-25, alerts 1883, 1892-1894): a race, never a conflict
        if not (r.returncode and REF_LOCK_RACE.search(r.stderr or r.stdout or "")):
            break
        time.sleep(REF_LOCK_RETRY_S * (i + 1))
        r = as_worker(a, cmd)
    said = (r.stdout or "") + (r.stderr or "")
    if r.returncode == 0 and ON_BASE in (r.stdout or ""):
        journal.append("rebase", lane=a.name, branch=branch, state="already-on-base", detail=f"origin/{branch} is an ancestor of the head: not rebased")
        return regen(a, branch, before)
    # the unstaged edits no longer apply on the new base. The autostash is left in the stash list; git's wording changed (2.56: "applying
    # them resulted in conflicts"), so the stash count is read, the words only as a second sign (2026-11-25: Linux runners read it as clean)
    if r.returncode == 0 and (AUTOSTASH_KEPT.search(said) or as_worker(a, f"{g} -C {wt} stash list").stdout.count("\n") > stashes):
        files = as_worker(a, f"{g} -C {wt} stash show --name-only stash@{{0}}").stdout.split()
        return (f"the rebase onto origin/{branch} went through but the tree's unstaged changes conflict with it (kept in the stash"
                + (f": {', '.join(files)}" if files else "") + f"): {said.strip()[-300:]}")
    if r.returncode == 0:
        return regen(a, branch, before)
    cfg = check_tool.load(a.pinned)
    gen = set(cfg.generated)
    bake = " ".join(q(cfg.python if x == "{python}" else x) for x in cfg.rebake)
    rebaked, rows = 0, []  # the journal rows are written once the rebase has finished
    for _ in range(100):  # one round per replayed commit that conflicts
        if r.returncode == 0:
            break
        conflicted = set(as_worker(a, f"{g} -C {wt} diff --name-only --diff-filter=U").stdout.split())
        gen_hit, app_hit = conflicted & gen, conflicted & set(cfg.append_only)  # #8955: what this round resolves itself
        if not (gen_hit or app_hit) or (gen_hit and not bake) or conflicted - gen_hit - app_hit:  # a hand-written path conflicts: abort below with every conflicted path named, nothing resolved is claimed
            break
        cmds = []
        if gen_hit:
            cmds.append(f"{g} checkout --ours -- {' '.join(q(p) for p in sorted(gen_hit))} && {bake} && {g} add -- {' '.join(q(p) for p in sorted(gen_hit))}")
        cmds += [_union_line(g, p) for p in sorted(app_hit)]
        fix = as_worker(a, f"cd {wt} && " + " && ".join(cmds))
        if fix.returncode:
            break
        rebaked += bool(gen_hit)
        rows.append(sorted(gen_hit | app_hit))
        r = as_worker(a, f"cd {wt} && GIT_EDITOR=true {g} rebase --continue")
        if r.returncode and not as_worker(a, f"{g} -C {wt} diff --name-only --diff-filter=U").stdout.strip():
            r = as_worker(a, f"cd {wt} && {g} rebase --skip")  # the commit held nothing but the generated files: empty now
    if r.returncode:
        files = sorted(set(as_worker(a, f"{g} -C {wt} diff --name-only --diff-filter=U").stdout.split()))
        applying = (re.search(r"Could not apply ([0-9a-f]{7,40}\.\.\. .*)", (r.stderr or "") + (r.stdout or "")) or [None, ""])[1].strip()
        as_worker(a, f"{g} -C {wt} rebase --abort")
        why = f"rebase onto origin/{branch} failed with no conflicting file (a git failure, not a conflict; #7761): {(r.stderr or r.stdout).strip()[-300:]}"
        if files:  # run.rebase-conflict-fix-round: the lane's worker resolves it, keeping both sides
            return f"rebase onto origin/{branch} stopped on a conflict in {', '.join(files)}" + REBASE_CONFLICT + conflict_text(a, branch, files, applying)
        return why
    for files in rows:
        journal.append("rebake", lane=a.name, branch=branch, files=files, detail="upstream's generated files taken and re-baked; append-only lists keep both sides' lines")
    if rebaked:
        trailers = "\n".join(ln for ln in as_worker(a, f"{g} -C {wt} log -1 --format=%B").stdout.splitlines()
                              if ln.startswith(("Written-By:", "Directed-By:", "Co-Authored-By:")))
        msg = f"chore(contract): re-bake the generated contract identity after the rebase onto origin/{branch} ({cfg.rebake_issue or 'generated files'})"
        as_worker(a, f"cd {wt} && {bake} && {g} add -- {' '.join(q(p) for p in sorted(gen))} && "
                     f"({g} diff --cached --quiet || {g} commit -q -m {q(msg)} -m {q(trailers or 'Written-By: Claude')})")
        journal.append("rebake", lane=a.name, branch=branch, files=sorted(gen), detail=f"{rebaked} conflict(s) re-baked; HEAD checked")
    return regen(a, branch, before)


def stack_hold(a, step: str, under: str) -> str:
    """local.step.stacks-on-a-waiting-step, as the worker: the step's uncommitted work becomes one commit `wip: <step>`, its commits
    are kept under refs/heads/stack/<lane>/<step>, and the tree is reset to `under`, the head of the step it was stacked on. '' or why."""
    q, g, wt = shlex.quote, shlex.quote(jail_git()), shlex.quote(str(a.worktree))
    ref = q(f"refs/heads/stack/{a.name}/{step}")
    r = as_worker(a, f"{g} -C {wt} add -A && ({g} -C {wt} diff --cached --quiet || {g} -C {wt} commit -q --no-verify -m {q('wip: ' + step)}) && "
                     f"{g} -C {wt} update-ref {ref} HEAD && {g} -C {wt} reset -q --hard {q(under)}")
    return "" if r.returncode == 0 else f"the tree could not be set aside: {(r.stderr or r.stdout).strip()[-300:]}"


def stack_resume(a, step: str, under: str) -> str:
    """As the worker: the commits kept by `stack_hold` (under..ref) are cherry-picked onto the tree's HEAD, a last `wip: <step>` commit
    goes back to uncommitted work, and the ref is deleted. A conflict is aborted, the ref kept, and the why carries the worker's fix
    text after REBASE_CONFLICT. '' when done."""
    q, g, wt = shlex.quote, shlex.quote(jail_git()), shlex.quote(str(a.worktree))
    name = f"stack/{a.name}/{step}"
    ref, span = q(f"refs/heads/{name}"), q(f"{under}..refs/heads/{name}")
    n = as_worker(a, f"{g} -C {wt} rev-list --count {span}")
    if n.returncode:
        return f"the kept work of {step} could not be read: {(n.stderr or n.stdout).strip()[-300:]}"
    if int(n.stdout.strip() or 0):
        r = as_worker(a, f"{g} -C {wt} cherry-pick --allow-empty {span}")
        if r.returncode:
            files = sorted(set(as_worker(a, f"{g} -C {wt} diff --name-only --diff-filter=U").stdout.split()))
            as_worker(a, f"{g} -C {wt} cherry-pick --abort")
            return (f"the kept work of {step} did not go back on the fixed head: a conflict in {', '.join(files) or '(unknown files)'}" + REBASE_CONFLICT
                    + f"This step was set aside while the step under it was fixed. Its commits are kept under the branch {name} (a last commit "
                    + f"`wip: {step}` is the work you had not committed); putting them back on the new head stopped on a conflict in:\n"
                    + "\n".join(f"- {f}" for f in files) + "\n"
                    + f"Put them back yourself: `git cherry-pick {under[:12]}..{name}`. Resolve each conflict keeping BOTH sides, what the fix "
                    + f"under you changed and what your step changed; then, if the last commit is `wip: {step}`, `git reset HEAD~1`. Run the "
                    + f"tests of the files you resolved, delete the branch (`git branch -D {name}`) and end with the DONE line.")
        last = as_worker(a, f"{g} -C {wt} log -1 --format=%s").stdout.strip()
        if last == f"wip: {step}":
            as_worker(a, f"{g} -C {wt} reset -q HEAD~1")
    as_worker(a, f"{g} -C {wt} update-ref -d {ref}")
    return ""


def check_since(a, repo: str, branch: str, head: str = "") -> str:
    """The sha a ladder starts from: the land branch's, or for a step stacked on another the head under it (local.step.stacks-on-a-waiting-step).
    With `head`: origin's tip of the land branch (do_fetch refreshes it) when the local branch is behind it and the head holds it.
    2026-11-27: the lane had rebased onto b6b0fb447b while the engine repo's refs/heads/integration was still cb39c90; the range
    took b6b0fb447b's own test file as the step's, and red-on-base said "NOT RED ON BASE" for it on seg-tools and console."""
    if base := getattr(a, "stack_base", ""):
        return base
    return land_tool.review_base(repo, branch, head)


def regen(a, branch: str, before: str) -> str:
    """run.rebase-rebakes-generated (2026-11-14: a rebase left the contracts and the engine embed list stale, and the guards bounced the
    batch): after a rebase that moved the lane, each `[check].regen` line runs in the worktree as the worker, and a tracked file it
    changed is committed citing `[check].rebake_issue` with the lane's own trailers. One `rebake` row when it committed; a regen line
    that fails is said in a row and the guards judge as before (never a refusal of the rebase). Always ''."""
    q, g, wt = shlex.quote, shlex.quote(jail_git()), shlex.quote(str(a.worktree))
    cfg = check_tool.load(a.pinned)
    if not cfg.regen or as_worker(a, f"{g} -C {wt} rev-parse HEAD").stdout.strip() == before:
        return ""
    env = f"PYTHONPATH={q(':'.join(cfg.python_path))} FICHERO_PYTHON_BIN={q(cfg.python)}" if cfg.python else ""
    for line in cfg.regen:
        r = as_worker(a, f"cd {wt} && {env} {line.replace('{python}', q(cfg.python))}")
        if r.returncode:
            journal.append("rebake", lane=a.name, branch=branch, files=[], detail=f"regen failed, the guards judge: {line}: {(r.stderr or r.stdout).strip()[-300:]}")
            as_worker(a, f"{g} -C {wt} checkout -q -- . ")  # a half-run regen never reaches a commit
            return ""
    changed = as_worker(a, f"{g} -C {wt} diff --name-only").stdout.split()
    if not changed:
        return ""
    trailers = "\n".join(ln for ln in as_worker(a, f"{g} -C {wt} log -1 --format=%B").stdout.splitlines()
                          if ln.startswith(("Written-By:", "Directed-By:", "Co-Authored-By:")))
    msg = f"chore(contract): regenerate the contracts and the engine embed list after the rebase onto origin/{branch} ({cfg.rebake_issue or 'generated files'})"
    as_worker(a, f"cd {wt} && {g} add -u && {g} commit -q -m {q(msg)} -m {q(trailers or 'Written-By: Claude')}")
    journal.append("rebake", lane=a.name, branch=branch, files=sorted(changed), detail="regenerated after the rebase and committed")
    return ""


def autofix(a, step: str, findings: str, brief: str, skip: tuple = ()) -> dict:
    """local.autofix.loop-applies-the-printed-fix: the opted-in `[check].autofix` classes (autofix.plan) applied to a red in the lane's
    worktree as the worker. Each fix is one commit with the lane's own trailers (the spec-change class amends the head with the brief's
    `Spec-change:` line) and one `autofix` row; a fix that fails, or changes a file its class does not name, is undone and changes
    nothing; a worktree with uncommitted tracked edits is left alone. `skip` = classes already tried at this head. {"rows": [..], "ask": a red only the manager can answer}."""
    q, g, wt = shlex.quote, shlex.quote(jail_git()), shlex.quote(str(a.worktree))
    sh = lambda cmd: as_worker(a, f"cd {wt} && {cmd}")  # noqa: E731
    if sh(f"{g} status --porcelain --untracked-files=no").stdout.strip():
        return {"rows": [], "ask": False}  # uncommitted tracked edits are the worker's: undo, `add -u` and amend would discard or sweep them in
    cfg = check_tool.load(a.pinned)
    head = lambda: sh(f"{g} rev-parse HEAD").stdout.strip()  # noqa: E731
    env = f"PYTHONPATH={q(':'.join(cfg.python_path))} FICHERO_PYTHON_BIN={q(cfg.python)} " if cfg.python else ""
    from fichero_builder import autofix as af
    items = [p for p in af.plan(tuple(c for c in cfg.autofix if c not in skip), findings, brief,
                                lambda f: sh(f"{g} show HEAD:{q(f)}").stdout, cfg.regen, tuple(cfg.contract_guards))]
    rows, ask = [], False
    for p in sorted(items, key=lambda p: "amend" not in p):  # the amend first: it rewrites the lane's own head, the fixes go on top
        if p.get("ask"):
            ask = True
            continue
        before = head()
        if "amend" in p:
            if sh(f"{g} -c trailer.where=start commit -q --amend --no-edit --trailer {q(p['amend'])}").returncode:
                continue
            files = []
        else:
            written = next((ln for ln in sh(f"{g} log -1 --format=%B").stdout.splitlines() if ln.startswith("Written-By:")), "")
            if not written:
                continue  # no Written-By on the head: a commit of ours would break the trailer rule, the red goes to the worker
            untracked = lambda: set(sh(f"{g} ls-files --others --exclude-standard").stdout.split())  # noqa: E731
            had = untracked()
            def undo():
                sh(f"{g} checkout -q -- .")  # a half-run or out-of-class fix never reaches a commit
                if new := sorted(untracked() - had):
                    sh(f"{g} clean -fdq -- " + " ".join(q(f) for f in new))
            if any(sh(env + c.replace("{python}", q(cfg.python))).returncode for c in p["cmds"]):
                undo()
                continue
            files = sh(f"{g} diff --name-only").stdout.split()
            ok = bool(files) and not (untracked() - had) and (p["allowed"] is None or all(f in p["allowed"] if isinstance(p["allowed"], tuple) else p["allowed"].search(f) for f in files))
            if not ok:
                undo()  # anything outside the class is undone and the red goes to the worker
                continue
            msg = "chore(autofix): " + p["class"] + " (" + p["rung"] + ")"
            sh(f"{g} add -u && {g} commit -q -m {q(msg)} -m {q(written)}")
        after = head()
        if after != before:
            rows.append({"class": p["class"], "rung": p["rung"], "before": before, "after": after, "files": sorted(files)})
            journal.append("autofix", lane=a.name, step=step, **rows[-1])
    return {"rows": rows, "ask": ask and not rows}


def do_export(a, branch: str) -> int:
    """The worktree's commits over origin/<land branch> as patch files; the count (0 = nothing to land)."""
    out = shared_state(a) / f"patches-{a.name}"
    g = shlex.quote(jail_git())
    r = as_worker(a, f"mkdir -p {shlex.quote(str(out))} && {g} -C {shlex.quote(str(a.worktree))} format-patch -o {shlex.quote(str(out))} "
                     f"origin/{shlex.quote(branch)}")
    return len(r.stdout.split()) if r.returncode == 0 else 0


def jail_git() -> str:
    return jail.real_git()


def do_fetch(a, repo: str, branch: str) -> str:
    """Bring the worktree's commits into the engine-owned repo as refs/heads/work-<name>; its head sha ('' = failed).
    The worker's branch NAME is never passed to git on the owner's side (a name like `--upload-pack=...` ran a command):
    the worktree makes a bundle of origin/<branch>..HEAD and the owner fetches HEAD from that file."""
    state = shared_state(a)
    bundle = state / f"work-{a.name}.bundle"
    q = shlex.quote
    git_locks.clear(lambda s: as_worker(a, s), str(a.worktree), a.name, git=jail_git())  # #8308
    r = as_worker(a, f"mkdir -p {q(str(state))} && rm -f {q(str(bundle))} && {q(jail_git())} -C {q(str(a.worktree))} bundle create "
                     f"{q(str(bundle))} origin/{q(branch)}..HEAD && chmod a+r {q(str(bundle))}")
    ref = f"refs/heads/work-{a.name}"
    _git(repo, "fetch", "-q", "--no-tags", "origin", branch)  # the bundle's base may be newer than this mirror (2026-11-10: "lacks these prerequisite commits"); a mirror with no origin just fails here
    if r.returncode or _git(repo, "fetch", "-q", "--no-tags", "--", str(bundle), f"+HEAD:{ref}").returncode:
        return ""
    return _git(repo, "rev-parse", "--verify", f"{ref}^{{commit}}").stdout.strip()


_LANE = threading.local()
DRAINING = [lambda: __import__("fichero_builder.queue", fromlist=["check_drain"]).check_drain()]  # #8091: the loop drains for a re-exec: no ladder starts


def _activity(**kw) -> None:
    journal.append("activity", lane=getattr(_LANE, "name", ""), **kw)


def pinned_approvals(t: str) -> list[str]:
    """The approvals a pinned-checks refusal needs, one per reason it lists (a reason with none was unapprovable: 2026-11-02)."""
    return [k for k, hit in (("maintainer", "a pinned check file was" in t or " is pinned by name anywhere (" in t),
                             ("approve_weakened", "weakens existing tests" in t),
                             ("approve_pinned_new", "a new file under a pinned path" in t)) if hit]


REVIEW_RETRY_WAITS_S = (60, 300)  # a review that never reached its API is tried again after these waits
UNREACHABLE = re.compile(r"API Error: (Unable to connect|Connection error|Request timed out)|\b(Overloaded|overloaded_error)\b|\b529\b|ECONNRESET|ETIMEDOUT")


def unreachable(text: str) -> bool:
    """The reviewer's output is a transport failure, not a verdict: an API connection, timeout or overload error and no READY or
    NOT READY line of its own."""
    lines = [x for x in (text or "").splitlines() if x.strip()]
    verdict = any(x.startswith(("READY", "NOT READY")) for x in lines)
    return bool(lines) and not verdict and bool(UNREACHABLE.search(text))


def blocking(text: str, last: str) -> str:
    """What blocked: the first review group whose own closing line is NOT READY, named by its `[group n of m]` header with that
    line quoted. The file's last line alone says READY when a later group passed (alert -75 read 'not READY: READY', 2026-11-02)."""
    parts = re.split(r"(?m)^(?=\[group \d+ of \d+)", text or "")
    for part in parts:
        lines = [ln for ln in part.strip().splitlines() if ln.strip()]
        if lines and lines[-1].startswith("NOT READY"):
            head = lines[0] if lines[0].startswith("[group") else ""
            return (f"{head.split(']')[0]}] " if head else "") + lines[-1]
    return last


def green_before_approve(ladder: str, since: str, head: str, pinned) -> dict:
    """An approve resumes the SAME batch at the rung it excused (manager 2026-11-02): the rungs green in the last ladder file, for this
    head, this base and this pinned copy, stand and only the red rung and those after it run. Any difference = {} (start over)."""
    try:
        prev = json.loads(Path(ladder).read_text())
    except (OSError, ValueError):
        return {}
    if prev.get("ok") or (prev.get("head"), prev.get("since"), prev.get("pinned")) != (head, since, str(pinned)):
        return {}
    green = {}
    for row in prev.get("rungs") or []:
        if not row.get("ok"):
            break
        green[row["name"]] = row
    return green


SECURITY_INPUTS = ("osv-scanner.toml", "scripts/gitleaks.toml", "scripts/bandit_baseline.json", "scripts/gitleaks_baseline.json",
                   "scripts/security_scan_run.py", "scripts/install_security_tools.sh")


def fix_reuse(repo: str, ladder: str, since: str, head: str, pinned) -> dict:
    """local.check.fix-round-reuses-verdicts: the green rungs of this lane's last ladder that a fix commit cannot change, for a head that
    descends from the one that ladder judged, on the same base and the same pinned copy; each row carries `reused` (the judged head).
    A rung is kept only when no path the new commits change is one of its inputs: red-on-base (the changed tests, `[check].red_paths`,
    `conftest.py`), guards (every guard has declared inputs, none touched, no guard script touched), build (`[check].build_paths`),
    contract-current (`[check].contract_paths` and its guards), since-guards (each guard's prefixes and script), security (its scanned
    dirs, its config, baselines and scan scripts). A red rung, the instant rungs and the rest always run. {} = run the whole ladder."""
    try:
        prev = json.loads(Path(ladder).read_text())
    except (OSError, ValueError):
        return {}
    old = prev.get("head") or ""
    if (prev.get("since"), prev.get("pinned")) != (since, str(pinned)) or not old or old == head or \
            _git(repo, "merge-base", "--is-ancestor", old, head).returncode:
        return {}
    fix = _git(repo, "diff", "--name-only", old, head).stdout.split()
    cfg = check_tool.load(pinned)
    tree = Path(pinned)
    guards = sorted(tree.glob(cfg.guard_glob)) if cfg.guard_glob else []

    keep = {
        "red-on-base": not any(affected.is_test(cfg.test_globs, f) or (cfg.red_paths and f.startswith(tuple(cfg.red_paths))) for f in fix)
        and bool(cfg.red_paths),
        "guards": bool(guards) and len(check_tool.untouched_guards(guards, tree, cfg, fix)) == len(guards),
        "build": bool(cfg.build_paths) and not any(f.startswith(tuple(cfg.build_paths)) for f in fix),
        "contract-current": bool(cfg.contract_paths) and not any(f.startswith(tuple(cfg.contract_paths)) or f in cfg.contract_guards for f in fix),
        "since-guards": bool(cfg.since_guards) and not any(
            f in cfg.since_guards or f.startswith(tuple(p for v in cfg.since_guards.values() for p in ([v] if isinstance(v, str) else v))) for f in fix),
        "security": bool(cfg.security) and not any(
            f.startswith(tuple(cfg.security.get("dirs") or ("",))) or f in SECURITY_INPUTS for f in fix),
    }
    return {row["name"]: {**row, "reused": old} for row in prev.get("rungs") or []
            if row.get("ok") and not row.get("skipped") and keep.get(row.get("name"), False)}


def kept_rows(ladder: str, old_base: str, old_head: str, pinned) -> dict:
    """The rung rows of a GREEN ladder file for exactly this old head, base and pinned copy ({} otherwise): what a kept rebase leaves standing."""
    try:
        prev = json.loads(Path(ladder).read_text())
    except (OSError, ValueError):
        return {}
    if not prev.get("ok") or (prev.get("head"), prev.get("since"), prev.get("pinned")) != (old_head, old_base, str(pinned)):
        return {}
    return {row["name"]: row for row in prev.get("rungs") or [] if row.get("ok")}


MESSAGE_RUNGS = ("ready", "guards")  # rungs that read commit messages (lane_ready_check's trailers; guards such as check_spec_acceptance)


def _check_key(a) -> dict:
    """What a ladder verdict holds for besides its base, head and pinned copy: the approvals and the flags that change which rungs run."""
    return {k: (list(v) if isinstance(v, tuple) else v) for k, v in (
        ("maintainer", bool(getattr(a, "maintainer", False))), ("approve_weakened", getattr(a, "approve_weakened", False)),
        ("approve_red", getattr(a, "approve_red", False)), ("approve_pinned_new", bool(getattr(a, "approve_pinned_new", False))),
        ("guard_data", list(getattr(a, "guard_data", ()) or ())), ("train_guards", list(getattr(a, "train_guards", ()) or ())), ("retry", bool(getattr(a, "retry", False))),
        ("train", bool(getattr(a, "train", False))), ("owe_scans", bool(getattr(a, "owe_scans", False))),
        ("owe_whole", bool(getattr(a, "owe_whole", False))), ("ids", list(getattr(a, "ids", []) or [])))}


def remembered(a, repo: str, since: str, head: str, ladder: str) -> tuple[dict | None, dict | None]:
    """local.perf.verdict-remembered and local.perf.rungs-keyed-by-tree (#6875, #6876): the lane's last ladder file, when it judged
    the same base, pinned copy and key (`_check_key`; no approval in either) and its head has the same tree as `head`. The same head:
    (that verdict, None), nothing runs. Another head with that tree (an amend of messages only): (None, its rows to reuse), every row,
    red ones too, but those of MESSAGE_RUNGS, and red-on-base's when the `Already built` files it reads from messages differ.
    Anything else: (None, None), the ladder runs."""
    try:
        prev = json.loads(Path(ladder).read_text())
    except (OSError, ValueError):
        return None, None
    old, key = prev.get("head") or "", _check_key(a)
    approved = any(v for k, v in key.items() if k not in ("train", "owe_scans", "owe_whole", "ids"))
    if approved or not old or (prev.get("since"), prev.get("pinned"), prev.get("key")) != (since, str(a.pinned), key):
        return None, None
    tree = _git(repo, "rev-parse", "--verify", "-q", f"{head}^{{tree}}").stdout.strip()
    if not tree or tree != _git(repo, "rev-parse", "--verify", "-q", f"{old}^{{tree}}").stdout.strip():
        return None, None
    if old == head:
        return prev, None
    cfg = check_tool.load(a.pinned)
    rerun = {*MESSAGE_RUNGS, *(("red-on-base",) if check_tool.already_built_files(repo, since, old, cfg)
                                != check_tool.already_built_files(repo, since, head, cfg) else ())}
    return None, {row["name"]: {**row, "reused": old} for row in prev.get("rungs") or [] if row.get("name") not in rerun}


def _remembered_head(a, repo: str, branch: str, head: str, ladder: str) -> bool:
    """True when do_check will return a remembered verdict for this head (no ladder file: nothing is; a range git cannot read: the
    check runs and do_check says why)."""
    if not Path(ladder).is_file():
        return False
    try:
        return remembered(a, repo, check_since(a, repo, branch, head), head, ladder)[0] is not None
    except RuntimeError:
        return False


def do_check(a, repo: str, branch: str, head: str, ladder: str, partial: tuple | None = None) -> dict:
    """The ladder over <branch>..head; the range is the same refusal `builder check` has, `since` is a sha, not a name.
    `partial` = (rows that stand, rungs to run again, the kept row's words): a kept rebase; the rest of the ladder is reused, red-on-base
    runs its head-green half only, never the base run."""
    since = check_since(a, repo, branch, head)
    if not since:
        raise RuntimeError(f"{branch!r} is not a branch in {repo}")
    if gone := landed.unresolved_issues(repo, since, head, getattr(a, "gh", "gh")):  # #7817: before any rung or train, not after the push
        msg = f"the commits cite {', '.join('#' + str(n) for n in gone)}, which resolve to no issue: cite the issue the step is for"
        journal.append("check", repo=str(repo), since=since, head=head, ok=False, failed="issues", detail=msg)
        return {"ok": False, "failed": "issues", "rungs": [{"name": "issues", "argv": [], "exit_code": 1, "ok": False, "timed_out": False, "seconds": 0,
                                                            "stdout_tail": "", "stderr_tail": msg}]}
    maintainer = bool(getattr(a, "maintainer", False))  # the manager approved a pinned-file change (dev-workflows.run.loop-needs-maintainer)
    approve = getattr(a, "approve_weakened", False)  # the manager approved weakened tests (an alert's approve); a tuple: only those files
    approve = approve if isinstance(approve, tuple) else bool(approve)
    red_ok = getattr(a, "approve_red", False)
    red_ok = red_ok if isinstance(red_ok, tuple) else bool(red_ok)  # a tuple: only the test files the approved alert named
    _LANE.name = a.name  # per chain thread: two ladders at once each write their own lane's rows (speed 3)
    check_tool.ACTIVITY = _activity
    check_tool.GUARD_CACHE[0] = journal.STATE / "guard-cache.json"  # speed 5
    pin_new = bool(getattr(a, "approve_pinned_new", False))  # the manager approved a new file under a pinned path
    guard_data = tuple(getattr(a, "guard_data", ()) or ())
    approved = maintainer or approve or bool(red_ok) or pin_new or bool(guard_data) or bool(getattr(a, "retry", False))  # a retry resumes at the failed rung too (2026-11-11)
    same, by_tree = remembered(a, repo, since, head, ladder) if not partial else (None, None)
    if same is not None:  # the same head, base, pinned copy and approvals: the old verdict, no second ladder
        journal.append("check", repo=str(repo), since=since, head=head, ok=bool(same.get("ok")), failed=same.get("failed", ""), remembered=True)
        return {**same, "remembered": True}
    check_tool.REUSE[0] = (partial[0] if partial else by_tree if by_tree is not None else green_before_approve(ladder, since, head, a.pinned) if approved
                           else (fix_reuse(repo, ladder, since, head, a.pinned) or None) if check_tool.load(a.pinned).reuse_fix_verdicts else None)
    check_tool.HEAD_GREEN_ONLY[0] = bool(partial)
    check_tool.SKIP_RUNGS[0] = ("build", "ui") if getattr(a, "train", False) else ()  # a merge train runs them once for many steps
    check_tool.SCANS_OWED[0] = bool(getattr(a, "owe_scans", False))  # [train].security_perf (local.train.security-and-perf-once)
    check_tool.OWE_WHOLE[0] = bool(getattr(a, "owe_whole", False))  # [train].whole_tests: so are the whole-tests dirs (local.check.red-on-base-changed-tests-only)
    try:
        r = check_tool.ladder_over(repo, since, head, a.pinned, getattr(a, "ids", []), maintainer=maintainer, approve_weakened=approve, approve_red=red_ok,
                                   approve_pinned_new=pin_new, guard_data=guard_data, lane=a.name,
                                   train_guards=tuple(getattr(a, "train_guards", ()) or ()))
    finally:
        check_tool.REUSE[0] = None
        check_tool.HEAD_GREEN_ONLY[0] = False
        check_tool.SKIP_RUNGS[0] = ()
        check_tool.OWE_WHOLE[0] = False
        check_tool.SCANS_OWED[0] = False
    Path(ladder).write_text(json.dumps({**r, "head": head, "since": since, "pinned": str(a.pinned), "key": _check_key(a)}, indent=1))
    journal.append("check", repo=str(repo), since=since, head=head, ok=bool(r.get("ok")), failed=r.get("failed", ""), maintainer=maintainer, approve_weakened=approve, approve_red=red_ok,
                   **({"kept": partial[2], "reran": list(partial[1])} if partial else {}))
    return r


def spec_untouched(repo: str, head: str) -> list[str]:
    """local.review.pre-review-spec-check (#8481): the `Behaviour: <id>` trailer ids of the range whose spec bullet the range does not
    change (its tag, a Built note or a test path counts). The review checklist makes that a finding, so it never reaches a paid review."""
    base = _git(repo, "merge-base", head, f"origin/{client.land_branch()}").stdout.strip()
    if not base:
        return []
    ids = landed.BEHAVIOUR_ID.findall(_git(repo, "log", "--format=%B", f"{base}..{head}").stdout)
    out = _git(repo, "diff", "-U0", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/", base, head, "--", str(landed.SPECS)).stdout
    added: dict[str, set[int]] = {}  # spec file -> the line numbers (in head) the range added
    cur = ""
    for ln in out.splitlines():
        if ln.startswith("+++ "):
            cur = ln[6:] if ln.startswith("+++ b/") else ""
        elif m := re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", ln):
            first, n = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            added.setdefault(cur, set()).update(range(first, first + n) if n else (first,))  # a pure deletion marks the line it follows
    touched = set()  # a bullet is what `landed.bullet_spans` says (the landing's rule), so a note on an indented continuation line counts
    for f, nums in added.items():
        if not f:  # a deleted spec file
            continue
        for bid, span in landed.bullet_spans(_git(repo, "show", f"{head}:{f}").stdout.splitlines()):
            if any(n in nums for n in range(span.start + 1, span.stop + 1)):
                touched.add(bid)
    return sorted(set(ids) - touched)


def do_review(a, repo: str, head: str, ladder: str, verdicts: str, model: str, holder: dict | None = None) -> tuple[bool, str]:
    """The review script; with `holder`, its process is kept there so a later red rung can kill it (speed 2). A `Behaviour:` trailer whose
    spec bullet is unchanged is refused first, with no reviewer call (#8481)."""
    if missing := spec_untouched(repo, head):
        return False, ("NOT READY: the spec bullet of " + ", ".join(f"`{i}`" for i in missing) + " is unchanged in this step. Edit it before DONE: set its tag "
                       "to [OK] (or [PARTIAL] if not all built) and add a Built note; or drop the `Behaviour:` trailer if the commit builds no behaviour.")
    key = f"review {head[:9]}"
    journal.append("activity", kind="review", key=key, state="start", lane=a.name, model=model)  # which reviewer (6a)
    argv = [sys.executable, "-B", str(client.script(a.pinned, "harness_review.py", SCRIPTS / "harness_review.py")), repo, head, "--pinned", a.pinned, "--verdicts", verdicts, "--ladder", ladder, "--model", model]
    # the review's review-scratch folder is under the state dir; this loop may have got its state dir from --state, so say it, or the sweep looks elsewhere
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, client.state_env(): str(journal.STATE)})
    if holder is not None:
        holder["proc"] = p
    out = (p.communicate()[0] or "").strip()
    ok = p.returncode == 0
    groups = re.findall(r"^\[group (\d+) of (\d+)", out or "", re.M)
    journal.append("activity", kind="review", key=key, state="end", ok=ok, groups=len(groups) or 1)
    return ok, out or "the reviewer said nothing"  # the whole text: a queue sends the findings back to the worker


def do_land(a, repo: str, head: str, verdicts: str, log: str) -> tuple[bool, str]:
    """The check step just wrote the green row for this head: the verdict and the boundary, no second ladder (land_tool.gate)."""
    try:
        return land_tool.gate(repo, head, a.pinned, verdicts, log)
    except OSError as e:  # in-process since the ladder stopped running twice: a bad log at the end of the work is a question, not a traceback
        return False, f"REFUSED: {e}"


def base_of(brief: str, given: str) -> str:
    """--base, else `(base <sha>)` on the brief's first line (brief_tool.cluster writes it)."""
    if given:
        return given
    m = re.search(r"\(base ([0-9a-f]{7,40})\)", Path(brief).read_text().split("\n", 1)[0])
    if not m:
        raise ValueError(f"no --base and no `(base <sha>)` on the first line of {brief}")
    return m.group(1)


def ensure_pinned(root: str, brief: str, base: str) -> str:
    """[land].pinned_dir/pinned-<base7> of root's harness.toml, a worktree of [check].engine_repo on branch pinned-<base7>
    (the shape `builder landed` makes and later removes); made when missing, found otherwise."""
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    try:
        repo, pinned_dir = rules["check"]["engine_repo"], Path(rules["land"]["pinned_dir"])
    except KeyError as e:
        raise ValueError(f"harness.toml of {root} lacks {e.args[0]!r}: the pinned copy needs [check].engine_repo and [land].pinned_dir") from None
    if not pinned_dir.is_absolute():
        raise ValueError(f"[land].pinned_dir {str(pinned_dir)!r} must be an absolute path")
    name = f"pinned-{base_of(brief, base)[:7]}"
    dest = pinned_dir / name
    with journal.Lock("pin", what=f"making {name}"):  # #6381: the landing's `pin` may be making this very copy: wait for it, never read a half one
        if dest.is_dir() and not (dest / "harness.toml").is_file():  # cut short: made again
            _git(repo, "worktree", "remove", "--force", str(dest))
            if dest.is_dir() and dest.parent == pinned_dir and dest.name.startswith("pinned-"):  # never a registered tree: a bare dir
                shutil.rmtree(dest)
                _git(repo, "worktree", "prune")
        if not dest.is_dir():
            pinned_dir.mkdir(parents=True, exist_ok=True)
            _git(repo, "worktree", "prune")  # local.reliable.pruned-pin-is-a-row: a folder removed by hand stays registered and blocks its branch
            for args in (("branch", "-f", name, name[7:]), ("worktree", "add", "-q", str(dest), name)):
                r = _git(repo, *args)
                if r.returncode:
                    raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return str(dest)


def refusal_why(tail: str) -> str:
    """The alert line of a red-on-base refusal: its START, which names the reason and the test file ("NOT RED ON BASE: <file> passes
    at <base> ..."). The end is pytest's last lines (the KNOWN BROKEN banner), so a [-300:] cut showed the banner and hid the file
    (manager 2026-12-14: research 1.4/2.1 and reader-views pane-menu read as passing runs)."""
    t = tail.replace("needs-approval", "").strip()
    return t if len(t) <= 300 else t[:297].rstrip() + "..."


def _tail(r: dict) -> str:
    """What a red rung said, for the worker's fix brief: every red rung of the ladder, each named when more than one is red."""
    keys = ("reason", "stdout_tail", "stderr_tail", "errors", "log")  # errors and the log path LAST: the 3000-character cut keeps the end

    def said(row: dict) -> str:
        red = [f"{x.get('name')}: " + "\n".join(str(x[k]) for k in keys if x.get(k)) for x in row.get("results") or [] if not x.get("ok")]  # a guards rung
        return "\n".join([*(str(row[k]) for k in keys if row.get(k)), *red])
    rungs = r.get("rungs") or [{}]
    reds = [x for x in rungs if x.get("name") and not x.get("ok")]
    if len(reds) < 2:
        return said(reds[0] if reds else rungs[-1])[-3000:]  # cheap rungs after the one red may be green rows
    return "\n".join(f"[{x['name']} red]\n{said(x)}" for x in reds)[-3000:]


def hints(r: dict, repo: str, head: str, cfg) -> list[str]:
    """`autofix.fix_hints` over a red ladder's guard results (each as a `FAIL: <guard path>` block, the ready script's shape), files
    read at `head` in `repo`."""
    from fichero_builder import autofix
    glob_dir = str(Path(cfg.guard_glob).parent) if cfg.guard_glob else "scripts"
    blocks = []
    for rung in r.get("rungs") or []:
        for x in rung.get("results") or []:
            if not x.get("ok") and not x.get("timed_out"):  # a guard the load timed out judged nothing: no fix for it (2026-11-25)
                path = x["name"] if x["name"].endswith(".py") else f"{glob_dir}/{x['name']}.py"
                blocks.append(f"FAIL: {path}\n{x.get('stdout_tail') or ''}\n{x.get('stderr_tail') or ''}")
        if rung.get("name") == "ready" and not rung.get("ok"):
            blocks.append(f"{rung.get('stdout_tail') or ''}\n{rung.get('stderr_tail') or ''}")
    return autofix.fix_hints("\n".join(blocks), lambda f: _git(repo, "show", f"{head}:{f}").stdout, regen_shown(cfg), tuple(cfg.contract_guards), cfg.rebake_issue)


def timed_out_only(r: dict) -> list[str]:
    """The guards of a red guards rung when every one of its failures is a timeout (the rung's own retry included) and no other rung
    failed; [] otherwise."""
    if r.get("failed") != "guards" or r.get("also_failed"):
        return []
    bad = [x for rung in r.get("rungs") or [] if rung.get("name") == "guards" for x in rung.get("results") or [] if not x.get("ok")]
    return [x["name"] for x in bad] if bad and all(x.get("timed_out") for x in bad) else []


def regen_shown(cfg) -> tuple:
    """[check].regen as a lane runs it by hand: `{python}` is the lane's own engine venv."""
    return tuple(x.replace("{python}", ".venv/bin/python") for x in cfg.regen)


def r_since(repo: str, branch: str) -> str:
    return land_tool.resolve_branch(repo, branch) or branch


def lane_diff(repo: str, since: str, head: str, *opts: str, paths: tuple = ()) -> str:
    """git diff of what the lane changed: `since...head` compares with the merge-base, so a file the base moved and the lane did
    not touch is no part of it (#6853: `since head` showed it reversed, and a pinned-checks refusal named it)."""
    return _git(repo, "diff", *opts, f"{since}...{head}", *(["--", *paths] if paths else [])).stdout


MOVES = 6  # ponytail: a busier landing branch than six moves in one chain is a row for a person; a kept rebase costs one rung, not a ladder

# What a base delta can change, by where it lands: the rungs that must run again for it (manager 2026-11-24 throughput review).
# A path in none of these classes has no cheap answer, so the whole ladder runs.
_RERUN = (("guards",), ("build", "compile"), ("red-on-base", "guards", "unit"))


def _delta_class(path: str) -> int:
    """Index into _RERUN for one delta path, -1 for none: .md alone re-runs the guards; fichero/ the build; fichero-server/src the head-green half
    of red-on-base plus the guards."""
    if path.endswith(".md"):
        return 0
    if path.startswith("fichero/"):
        return 1
    if path.startswith("fichero-server/src/"):
        return 2
    return -1


def keep_green(repo: str, old_base: str, old_files: list[str], new_base: str, files: list[str], cfg, old_head: str = "", head: str = "") -> tuple[str, tuple]:
    """Stale base (manager 2026-11-02, 2026-11-24): a green check survives a clean rebase when the base delta (old..new) shares no file with
    the batch, touches no test the batch ran (a changed test, a whole-tests dir) and no pinned check file or guard, and the rebased batch is
    the same patch as the checked one (review 2026-11-02: file names alone let new content ride a green). Returns (the row's words, the rungs
    the delta can change and that must run again); ('', ()) = check again."""
    no = ("", ())
    if not files or sorted(files) != sorted(old_files) or not old_base or new_base == old_base or not old_head or not head:
        return no
    old_patch, new_patch = _git(repo, "diff", old_base, old_head), _git(repo, "diff", new_base, head)
    if old_patch.returncode or new_patch.returncode or old_patch.stdout != new_patch.stdout:
        return no
    if _git(repo, "merge-base", "--is-ancestor", old_base, new_base).returncode:
        return no
    delta = _git(repo, "diff", "--name-only", old_base, new_base).stdout.split()
    ran = check_tool._whole_tests(files, cfg)  # the dirs and files the batch's green run took whole
    if not delta or any(p in files or p.startswith(ran) or p.startswith(tuple(cfg.check_paths)) or (cfg.guard_glob and fnmatch.fnmatch(p, cfg.guard_glob))
                        for p in delta):
        return no
    classes = {_delta_class(p) for p in delta}
    if -1 in classes:
        return no
    rerun = tuple(n for n in check_tool.RUNGS if any(n in _RERUN[c] for c in classes))
    return f"kept across rebase onto {new_base[:9]}: base delta disjoint ({len(delta)} file(s)); re-running {', '.join(rerun)}", rerun


def _base_moved(a, branch: str, head: str) -> bool:
    """As the worker: has origin/<branch> moved past the base `head` was made on? (fetch; is it still an ancestor of HEAD)"""
    g, wt = shlex.quote(jail_git()), shlex.quote(str(a.worktree))
    r = as_worker(a, f"{g} -C {wt} fetch -q origin && {g} -C {wt} merge-base --is-ancestor origin/{shlex.quote(branch)} HEAD")
    return r.returncode == 1


# The files a route change regenerates (the outputs of `[check].regen` and its sync script). Two batches that share only these do not
# wait for each other: landing rebases and regenerates them, and the contract-current rung catches a stale one.
GENERATED_CLASH_FREE = frozenset({
    "docs/contributor_manual/api-reference/openapi.json",
    "fichero-cli/src/fichero_cli/openapi_surface_generated.py",
    "fichero-mcp/src/fichero_mcp/openapi_tools_generated.py",
    "fichero-server/tests/contracts/endpoints.json",
    "fichero-server/tests/contracts/openapi.json",
    "fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json",
    "fichero/fichero-api-client/Sources/FicheroAPIClient/ContractIdentity.generated.swift",
    "fichero-server/src/fichero_server/api/contract_identity_generated.py",
    "fichero/fichero.xcodeproj/xcshareddata/FicheroEngineEmbedInputs.xcfilelist",
})
CONTRACT_OUTPUTS = ("fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json", "fichero/fichero-api-client/Sources/FicheroAPIClient/ContractIdentity.generated.swift")


def app_changed(files: list[str], build_paths: tuple) -> bool:
    """local.train.generated-contract-only-is-other: a path under `build_paths` other than the two generated client contract outputs."""
    return bool(build_paths) and any(f.startswith(tuple(build_paths)) and f not in CONTRACT_OUTPUTS for f in files)


def in_train_slot(tid: str, n: int, run):
    """#8592: a train holds a ladder slot only when TRAIN_RESERVE is above 0, and then only a reserve slot (past the ordinary count), so
    a check never waits behind a train and a train never waits behind checks. With no reserve the train runs at once, holding none."""
    base, reserve = SLOTS[0], TRAIN_RESERVE[0]  # read once: count_slots may change either while the train waits, so ladder_slot gets this pair
    if not (reserve and base):
        return run()
    with ladder_slot(f"train {tid}", [], n, by_file=False, reserve=(base, reserve)):
        return run()


def train_enabled(root) -> bool:
    """`[train].enabled` of the rules at `root` (the pinned copy): the merge train judges steps that share a file together."""
    from fichero_builder import train
    try:
        return train.load(tomllib.loads((Path(root) / "harness.toml").read_text())).enabled
    except (OSError, ValueError):
        return False


SLOTS: list = [0]  # local.flow.check-slots-from-runners: the loop's count from the runners this tick; 0 = [check].parallel
TRAIN_RESERVE: list = [0]  # #8592: the slots after SLOTS[0] that only a train's own ladder_slot(reserve=...) takes (count_slots sets it)


@contextlib.contextmanager
def ladder_slot(name: str, files: list[str], n: int, sleep=time.sleep, by_file: bool = True, reserve: tuple[int, int] | None = None):
    """Speed 3 (manager 2026-11-02): up to n ladders at once ([check].parallel), never two whose batches share a file (an
    unknown file list shares every file). The slot's files sit beside its lock while it runs; a slot whose lock is free is
    not running, whatever file it left. A wait over Lock.WARN_S is one row, like the single lock's.
    `by_file=False` (local.check.no-same-file-wait: the train is on, and its candidate merge and rungs judge two steps that share a
    file together): any free slot is taken, whatever files the running ladders hold.
    `reserve=(base, n)` (#8592): the train's own run takes only the n slots past the base ordinary count; a check never does."""
    base, reserve = reserve or (SLOTS[0], 0)
    t0, said, clashed, state = time.time(), False, False, Path(journal.STATE)
    if not reserve:  # a train never waits for its reserve slot, so it never holds back the queue
        SLOT_WAITING[name] = {"since": t0, "busy": True}  # the queue starts no other chain while one waits here for a busy slot (it pins a chain worker)
    try:
        while True:
            with journal.Lock("ladder-pick"):  # pick and claim as one step: two chains never both see the other's slot empty
                free, clash, shared, busy = None, "", set(), []
                for slot in journal.ladder_slots((base or n) + reserve)[base if reserve else 0:]:  # a train takes only the reserve slots
                    lk = journal.Lock(slot, wait=False, what=f"the check of {name}")
                    try:
                        lk.__enter__()
                    except BlockingIOError:
                        busy.append(slot)
                        other = state / f"{slot}.files"
                        try:
                            o = json.loads(other.read_text())
                        except (OSError, ValueError):
                            o = {"name": "?", "files": []}
                        if o.get("train"):  # a train's reserve slot is no clash: its empty file list would read as every file
                            continue
                        if by_file and (not files or not o["files"] or (both := (set(files) & set(o["files"])) - GENERATED_CLASH_FREE)):
                            clash, shared = o["name"], (both if files and o["files"] else {"(an unknown file list)"})
                        continue
                    if free is None:
                        free = (slot, lk)
                    else:
                        lk.__exit__()
                # 2026-12-03: a chain held by a file clash while a slot was free held every other ready chain for 2 h; only a
                # wait for a busy slot is one another chain would share
                if not reserve:
                    SLOT_WAITING[name]["busy"] = free is None
                if free and clash:
                    free[1].__exit__()
                    free = None
                    if not clashed:  # a slot was free and the batch still waited: one row, so the cost of the rule can be measured
                        clashed = True
                        journal.append("lock", state="clash", name="ladder", holder=clash, what=f"the check of {name}", pid=os.getpid(),
                                       detail=f"a ladder slot is free, but its batch shares {', '.join(sorted(shared))} with the check of {clash}")
                if free:
                    (state / f"{free[0]}.files").write_text(json.dumps({"name": name, "files": files, "train": bool(reserve)}))
            if free or reserve:  # one pass only for a train: a busy reserve slot means it runs holding none
                break
            if not said and time.time() - t0 > journal.Lock.WARN_S:
                why = f"its batch shares files with the check of {clash}" if clash else f"all {n} ladder slot(s) are busy"
                journal.append("lock", state="waiting", name="ladder", holder=clash or journal.holders(busy) or "?", what=f"the check of {name}", pid=os.getpid(), detail=why)  # the busy slots' lock files say who (owner 2026-11-27: "held by ?")
                said = True
            sleep(1)
    finally:
        SLOT_WAITING.pop(name, None)
    if free is None:
        yield None
        return
    if said:
        journal.append("lock", state="acquired", name="ladder", what=f"the check of {name}", pid=os.getpid(), seconds=int(time.time() - t0))
    prev, check_tool.SLOT[0] = check_tool.SLOT[0], journal.ladder_slots(max(n, base or n) + reserve).index(free[0])  # the slot's own runner first
    check_tool.HELD.add(check_tool.SLOT[0])
    try:
        yield free[0]
    finally:
        check_tool.HELD.discard(check_tool.SLOT[0])
        check_tool.SLOT[0] = prev
        (state / f"{free[0]}.files").unlink(missing_ok=True)
        free[1].__exit__()


SLOT_WAITING: dict = {}  # name -> {since, busy}: the chains waiting for a ladder slot now, busy = no slot was free at their last look (2026-11-27: 9 chain workers on 4 slots, up to 5 pinned waiting)


_EARLY = __import__("concurrent.futures").futures.ThreadPoolExecutor(max_workers=6)  # early reviews (speed 2); sized by early_pool
REVIEW_AT_ONCE = 6  # #9189: `[review].at_once` default; was a fixed 2 across all lanes


def early_pool(pinned):
    """The early-review pool, `[review].at_once` wide (#9189, default 6) as the pinned rules say; a changed width makes a new pool, the old one finishes its reviews.
    A value that is not a whole number of at least 1 keeps the current width and writes one row: a typo in the rules never stops a lane's chain."""
    global _EARLY
    n = REVIEW_AT_ONCE
    try:
        n = tomllib.loads((Path(pinned) / "harness.toml").read_text()).get("review", {}).get("at_once", REVIEW_AT_ONCE)
    except (OSError, ValueError):
        pass
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        if getattr(early_pool, "told", None) != n:
            early_pool.told = n
            journal.append("work", step="review-pool", ok=False, detail=f"[review].at_once = {n!r} is not a whole number of at least 1: the pool stays {_EARLY._max_workers} wide")
        return _EARLY
    if _EARLY._max_workers != n:
        _EARLY = type(_EARLY)(max_workers=n)
    return _EARLY
# #9190 (owner 2026-12-30): the trust boundary only (jail, policy hook, land, the harness scripts that review and land, harness.toml); the rest gets the fast reviewer
OPUS_PATHS = ("fichero-builder/fichero_builder/jail", "fichero-builder/fichero_builder/policy_hook", "fichero-builder/fichero_builder/land", "scripts/harness_", "scripts/lane_ready_check.sh", "harness.toml")


def pick_reviewer(a, repo: str, branch: str, head: str, full: str) -> str:
    """The review model (dev-workflows.models.review-by-path, manager 2026-11-02): `[models].reviewer_fast` (sonnet) by default;
    the full reviewer (opus) when the range touches the harness, land or jail paths (`[models].reviewer_paths`), and for a
    worker lane's last step of its milestone (one opus pass per milestone)."""
    fast = getattr(a, "reviewer_fast", "") or full
    if fast == full or getattr(a, "last_step", False):
        return full
    names = lane_diff(repo, r_since(repo, branch), head, "--name-only").split()
    return full if any(n.startswith(tuple(getattr(a, "opus_paths", OPUS_PATHS))) for n in names) else fast


def milestone_end(lane: dict, step: dict | None) -> bool:
    """#8219: the full reviewer reads only the last step of a multi-step milestone, never a `burn-N` step or a one-step lane."""
    steps = lane.get("steps") or ()
    return bool(step) and lane.get("kind") != "external" and len(steps) > 1 and step is steps[-1] and not str(step.get("step", "")).startswith("burn-")


EARLY_AFTER = "since-guards"  # the rung after which the review starts: the last before the build (check_tool.RUNGS)
BESIDE_AFTER = "diff-bound"  # local.review.beside-the-ladder: with [review].beside_ladder, the review starts after the instant rungs


def beside_ladder(pinned) -> bool:
    """`[review].beside_ladder` of the pinned rules (default false: the review starts after the cheap rungs, as before)."""
    try:
        return bool(tomllib.loads((Path(pinned) / "harness.toml").read_text()).get("review", {}).get("beside_ladder", False))
    except (OSError, ValueError):
        return False


def red_and_not_ready(red: dict, ok: bool, text: str) -> dict:
    """A red ladder and a NOT READY at one head: one fix round holding both, each under its own heading (local.review.beside-the-ladder).
    A READY beside a red ladder changes nothing: the red goes back as before."""
    if ok:
        return red
    return {**red, "why": red["why"] + " and the review is NOT READY",
            "findings": f"## The check is red\n{red['findings']}\n\n## The review: NOT READY\n{text}"}


def after_run(a, repo: str, branch: str, reviewer: str, stage=lambda name: None) -> dict:
    """Rebase, patches, fetch, check, review, land gate: one journal row each; {ok, head, out} or {ok: False, kind, why,
    findings}. kind red / not-ready / refused can go back to the worker; error needs a person. `stage` hears checking, reviewing."""
    issues = list(a.issues)

    def step(name: str, ok: bool, detail: str) -> bool:
        journal.append("work", name=a.name, issues=issues, step=name, ok=ok, detail=detail, worktree=str(a.worktree))
        return ok

    def no(kind: str, why: str, findings: str = "", evidence: str = "") -> dict:
        return {"ok": False, "kind": kind, "why": why, "findings": findings, "evidence": evidence}

    state = Path(journal.STATE)
    state.mkdir(parents=True, exist_ok=True)
    ladder, verdicts, log = (str(state / f"{k}-{a.name}.{e}") for k, e in (("ladder", "json"), ("verdicts", "json"), ("land", "log")))
    moved = 0
    carry = None  # (base, files, head) of a green check whose base moved before its review
    green = state / f"green-{a.name}.json"  # the last READY's range: a later chain of the lane (its result lost, or not landed) keeps it
    stacked = getattr(a, "stack_base", "")  # local.step.stacks-on-a-waiting-step: checked from the head under it; the lane's green is that step's
    with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
        if not stacked:
            g = json.loads(green.read_text())
            carry = (g["base"], list(g["files"]), g["head"])
    if not stacked:
        green.unlink(missing_ok=True)  # read once: a later READY writes it again
    while True:  # dev-workflows.run.loop-chain: a ready range whose base moved is rebased and re-checked
        why = "" if stacked else do_rebase(a, branch)
        if not step("rebase", not why, why.split(REBASE_CONFLICT)[0] if why else f"stacked on {stacked[:9]}: not rebased" if stacked else f"on top of origin/{branch}"):
            if REBASE_CONFLICT in why:  # the lane's worker gets a fix round (run.rebase-conflict-fix-round)
                head_line, text = why.split(REBASE_CONFLICT, 1)
                return no("conflict", head_line, findings=text)
            return no("error", why)
        n = do_export(a, branch)
        if not step("patches", n > 0, f"{n} patch(es) under patches-{a.name} in the shared state"):
            return no("already-landed", f"the worktree has no commits over origin/{branch}")  # #6466: the loop lands the step as it is
        head = do_fetch(a, repo, branch)
        if not step("fetch", bool(head), head or f"could not fetch the worktree branch into {repo}"):
            return no("error", f"could not fetch the worktree's branch into {repo}")
        if (others := getattr(a, "foreign_heads", ())) and (foreign := foreign_commits(repo, branch, head, others, f"origin/{branch}")):
            # 2026-11-27 05:14: told of a train conflict, kg-readable 2.3's worker MERGED the training lane's branch; the rebase after it
            # flattened ~25 training commits into the step. A step never carries another lane's unlanded commits into a check
            step("foreign", False, f"{len(foreign)} commit(s) of another lane's unlanded step")
            text = (f"Your branch holds commits of another lane's step that has not landed ({', '.join(sorted({k for k, _c in foreign}))}):\n"
                    + "\n".join(f"- {c}" for _k, c in foreign[:30])
                    + f"\nRebuild the branch from origin/{branch} with only this step's own commits (`git rebase -i origin/{branch}` dropping "
                    "those, or a new branch and `git cherry-pick` of yours). Never merge, pull or cherry-pick another lane's branch: a "
                    "conflict with a step that has not landed waits for it to land, then you rebase onto origin.")
            return no("refused", f"the head {head[:9]} holds {len(foreign)} commit(s) of another lane's unlanded step", findings=text)
        if getattr(a, "after_fetch", None):  # the queue's premerge against the steps waiting for the train (local.check.conflict-told-at-done)
            a.after_fetch(head)
        try:
            since_now = check_since(a, repo, branch, head) or branch  # #8799: origin's tip when the local land ref lags it, so a guard data file landed since the pin is no part of the batch
            files = lane_diff(repo, since_now, head, "--name-only").split()
        except (RuntimeError, OSError):
            since_now, files = "", []  # unknown: shares every file, so it runs alone
        kept, rerun = keep_green(repo, carry[0], carry[1], since_now, files, check_tool.load(a.pinned), carry[2], head) if carry else ("", ())
        held = kept_rows(ladder, carry[0], carry[2], a.pinned) if kept else {}  # the old ladder's rows: without them the whole ladder runs
        carry = None
        # nothing to run again: no file-overlap hold to wait behind (2026-11-25, seg-inspector waited on seg-hang's shared test file)
        # a verdict remembered for this head runs nothing either (local.perf.verdict-remembered)
        slot = contextlib.nullcontext() if (kept and held and not rerun) or (not (kept and held) and _remembered_head(a, repo, branch, head, ladder)) else ladder_slot(a.name, files, check_tool.load(a.pinned).parallel,
                                                                                         by_file=not train_enabled(a.pinned))
        with contextlib.ExitStack() as held_slot:  # speed 3: [check].parallel ladders, disjoint batches only; #9189: closed once the checks are green, so a wait for the reviewer holds none
            held_slot.enter_context(slot)
            if DRAINING[0]():  # #8091: a chain that waited for its slot into a drain starts no ladder on the old code; the step goes again
                return no("drain-held", "new code on disk: the check waits for the loop's re-exec")
            if getattr(a, "repin", None):  # another lane's landing may have removed the copy this one started from; the lock keeps it from here on
                a.pinned = a.repin()
            stage("checking")
            beside = beside_ladder(a.pinned)
            trigger = BESIDE_AFTER if beside else EARLY_AFTER
            early: dict = {}  # speed 2: the review starts once every cheap rung is green, beside the build

            def on_rung(name, ok, rungs):
                # after the last rung before the build (manager 2026-11-04: reviews 199, 207, 263, 275 started after red-on-base, read a
                # ladder with no guard results, and answered 'no guards ran'): the reviewer sees every guard's result; only the build runs beside it
                if name == trigger and ok and not getattr(a, "hold_review", False) and all(x["ok"] for x in rungs) and "fut" not in early and land_tool.unreviewed(repo, branch, head, verdicts):
                    partial = f"{ladder}.partial"
                    # the rungs still to come are named, so the reviewer never reads them as missing (reviews 199 and 207, 2026-11-03)
                    pending = [n for n in check_tool.RUNGS[check_tool.RUNGS.index(trigger) + 1:] if n not in {x["name"] for x in rungs}]  # only after the trigger: one before it with no row is not run at all
                    Path(partial).write_text(json.dumps({"ok": None, "failed": "", "rungs": rungs, "pending": pending}))
                    model = pick_reviewer(a, repo, branch, head, reviewer)
                    early["model"] = model
                    early["fut"] = early_pool(a.pinned).submit(do_review, a, repo, head, partial, verdicts, model, early)
            check_tool.ON_RUNG[0] = on_rung
            try:
                if kept and held:  # the green check of the same batch on the old base stands; only what the delta can change runs again
                    step("kept", True, kept)
                    r = do_check(a, repo, branch, head, ladder, partial=({n: row for n, row in held.items() if n not in rerun}, rerun, kept))
                else:
                    r = do_check(a, repo, branch, head, ladder)
            except (RuntimeError, OSError, ValueError) as e:
                step("check", False, str(e))
                return no("error", f"the check could not run: {e}")
            finally:
                check_tool.ON_RUNG[0] = None
            if not r.get("ok") and beside and early.get("fut"):  # beside the ladder: the review ends too, and a NOT READY rides the red's round
                ok_review, review_text = early.pop("fut").result()
                early.pop("proc", None)
                red_review = (ok_review, review_text)
            else:
                red_review = None
            if not r.get("ok") and early.get("proc"):  # a later rung went red: the early review is cancelled, its verdict never written
                early["proc"].kill()
                journal.append("activity", kind="review", key=f"review {head[:9]}", state="end", ok=False, failed="cancelled: a later rung red")
            if not step("check", bool(r.get("ok")), f"failed: {r.get('failed') or '-'}"):
                if r.get("failed") == "red-on-base" and "needs-approval" in _tail(r):  # a refusal, not a red test: the manager's call
                    return {**no("red-on-base", f"red-on-base at {head[:9]}: {refusal_why(_tail(r))}", _tail(r), ladder),
                            "approvals": ["approve_red"], "judged": head}
                if r.get("failed") == "pinned-checks" and "needs-maintainer" in _tail(r):
                    # ONE alert for every reason the refusal lists, and one approve carries them all (manager 2026-11-02: an approve
                    # re-ran with maintainer only and refused again on the weakened tests it had already listed)
                    t = _tail(r)
                    approvals = pinned_approvals(t)
                    paths = list(check_tool.load(a.pinned).check_paths) + [f":(glob)**/{g}" for g in check_tool.load(a.pinned).test_globs]
                    diff = state / f"pinned-{a.name}.diff"
                    diff.write_text(lane_diff(repo, r_since(repo, branch), head, paths=tuple(paths)))
                    kind = "needs-maintainer" if "maintainer" in approvals else "weakened-tests" if "approve_weakened" in approvals else "pinned-new"
                    return {**no(kind, f"pinned-checks at {head[:9]}: {t[-300:]}", t, str(diff)), "approvals": approvals, "judged": head}
                if r.get("failed") == "guards":
                    # a guard reads an allowlist beside itself (a .json under a check path): pinned, it judges head's routes against the
                    # OLD list, so a batch that changes the list can never pass. The manager's approve, by file name, lays head's copy over it.
                    # An approve that named FEWER data files than the batch now changes (a later commit touched another) is widened to the
                    # union at this head, never a plain red (manager 2026-11-11).
                    cfg_now = check_tool.load(a.pinned)
                    have = tuple(getattr(a, "guard_data", ()) or ())
                    stricter = check_tool.stricter_files(repo, since_now, head, cfg_now, a.pinned)  # only entries removed: judged by head's copy already
                    data = [f for f in files if f.endswith(".json") and f.startswith(tuple(cfg_now.check_paths)) and f not in stricter]
                    more = [f for f in data if f not in have]
                    if more and "guard-data-added-routes" in cfg_now.auto and not any(check_tool.known_gaps_added_only(repo, since_now, head, f, cfg_now) for f in more):
                        for f in more:  # speed: the rule decides; head's copy of exactly these files under the pinned guards, then the ladder again
                            journal.append("auto", rule="guard-data-added-routes", head=head, file=f, detail="only added entries: engine routes with an issue or step")
                        a.guard_data = tuple(sorted({*have, *more}))
                        continue
                    if more:
                        union = sorted({*have, *more})
                        diff = state / f"guard-data-{a.name}.diff"
                        diff.write_text(lane_diff(repo, since_now, head, paths=tuple(union)))
                        widen = f" (the approval at this head named only {', '.join(have)}; widened to all of them)" if have else ""
                        return {**no("guard-data", f"guards red at {head[:9]} with guard data changed by the batch: {', '.join(union)}; approve lays HEAD's copy of "
                                     f"exactly these files under the pinned guards (the scripts stay pinned){widen}", _tail(r), str(diff)), "approvals": ["approve_guard_data"]}
                if (slow := timed_out_only(r)) and not getattr(a, "timeout_rerun", False):
                    # local.check.guard-timeout-is-not-red (2026-11-25, builder-fixes reliab-1: check_openapi_route_set_current printed all
                    # [ok], timed out twice at load 66, and the worker was told to regenerate the contracts; it could not, and WAITED):
                    # a red whose every failed guard timed out judged nothing. The ladder runs once more, never a fix round
                    a.timeout_rerun = True
                    step("check", False, f"guards timed out under load ({', '.join(slow)}): the ladder runs once more")
                    continue
                if slow:
                    return no("timed-out", f"guards timed out twice under load at {head[:9]} ({', '.join(slow)}): they judged nothing; retry when the machine is quieter",
                              _tail(r), ladder)
                fixes = hints(r, repo, head, check_tool.load(a.pinned))  # the exact command for a mechanical red (2026-11-14)
                fix = ("\nFix: " + "\nFix: ".join(fixes)) if fixes else ""
                also = r.get("also_failed") or []
                red = no("red", f"the check is red at {head[:9]} (failed: {', '.join([r.get('failed') or '?', *also])}); ladder in {ladder}{fix}",
                         f"failed rung{'s' if also else ''}: {', '.join([r.get('failed') or '?', *also])}\n{_tail(r)}{fix}", ladder)
                return red_and_not_ready(red, *red_review) if red_review else red
            # #9189: the checks are done (2026-12-29: finished steps waited 32-38 min for a slot held through the 2-wide review pool). The review reads
            # the lane's own ladder file and the head's sha, and the pin stays in use (pin_prune.referenced: a ladder json under 2 h, the review's argv)
            held_slot.close()
            # never review a range that cannot land; with a train (local.train.no-rebase-before-review, 12-18: 10 of 11 passed checks were
            # rebased and checked again before any review) the train merges the step onto the tip and judges the merge: it goes on as it is
            if moved < MOVES and since_now and not stacked and not train_enabled(a.pinned) and _base_moved(a, branch, head):
                moved += 1
                if early.get("proc"):
                    early["proc"].kill()
                carry = (since_now, files, head)
                step("rebase", True, f"origin/{branch} moved under {head[:9]} before its review: rebasing first ({moved}/{MOVES})")
                continue
            if getattr(a, "hold_review", False) and not stacked:  # local.speed.one-review-per-stage: the stage's one review (`stage_review`) reads this range with its siblings
                if since_now:
                    green.write_text(json.dumps({"base": since_now, "files": files, "head": head}))
                if Path(ladder).is_file():  # the lane's next step overwrites `ladder`: the stage review reads this head's copy
                    shutil.copyfile(ladder, held_ladder(a.name, head))
                return {"ok": True, "head": head, "held": True, "out": "held for the stage review", "owed": list(r.get("owed") or [])}
            stage("reviewing")
            reviewed = True
            if early.get("fut"):  # started beside the ladder: its result
                ok, text = early["fut"].result()
                model = early["model"]
            elif land_tool.unreviewed(repo, branch, head, verdicts, "", train_enabled(a.pinned)):
                model = pick_reviewer(a, repo, branch, head, reviewer)
                ok, text = do_review(a, repo, head, ladder, verdicts, model)
            else:
                reviewed = False
            if reviewed:
                for wait in REVIEW_RETRY_WAITS_S:  # 2026-11-07: an SSL error after wake spent a batch's 3 send-backs on no review at all; #9189: the early review's result too
                    if ok or not unreachable(text):
                        break
                    step("review", False, f"the reviewer could not reach its API: {text.strip().splitlines()[-1][:160]}; again in {wait} s")
                    time.sleep(wait)
                    ok, text = do_review(a, repo, head, ladder, verdicts, model)
                if not ok and unreachable(text):  # still no review: an alert for a person, never findings sent back to the lane
                    (state / f"review-{a.name}.txt").write_text(text)
                    return no("review-unreachable", f"no review: the reviewer could not reach its API ({len(REVIEW_RETRY_WAITS_S) + 1} tries): "
                              f"{text.strip().splitlines()[-1][:200]}", text, str(state / f"review-{a.name}.txt"))
            else:  # same input, same model: this exact range has its READY (a queue restarted in `reviewing` lands here)
                ok, text = True, "READY (the verdict this range already has; no second model pass)"
            last = text.splitlines()[-1] if text else "the reviewer said nothing"
            if not step("review", ok, last):
                (state / f"review-{a.name}.txt").write_text(text)
                return no("not-ready", f"the review is not READY: {blocking(text, last)}", text, str(state / f"review-{a.name}.txt"))
            # a stacked step's range lands after the step under it, so its gate is the one `builder landed` runs then
            ok, out = (True, f"stacked on {stacked[:9]}: gated when it lands") if stacked else do_land(a, repo, head, verdicts, log)
            if not step("land", ok, out[-300:]):
                if moved < MOVES and _base_moved(a, branch, head):
                    moved += 1  # another lane landed after our rebase: rebase and judge the new range, never a person's hand step
                    carry = (since_now, files, head)  # green and READY: keep_green judges the new base's delta
                    step("rebase", True, f"origin/{branch} moved under {head[:9]}: rebased and checked again ({moved}/{MOVES})")
                    continue
                return no("refused", f"the land gate refused: {out[-300:]}", out[-2000:])
        if since_now and not stacked:
            green.write_text(json.dumps({"base": since_now, "files": files, "head": head}))
        return {"ok": True, "head": head, "out": out, "owed": list(r.get("owed") or []), "review": text}


def held_ladder(name: str, head: str) -> str:
    """The copy of a held step's ladder file that the stage review reads (the lane's own `ladder-<name>.json` is the next step's)."""
    return str(Path(journal.STATE) / f"ladder-{name}-{head[:12]}.json")


def stage_review(a, repo: str, branch: str, heads: list[str], reviewer: str) -> dict:
    """local.speed.one-review-per-stage: ONE review of the range from the branch to the stage's last head, then a READY verdict for each
    distinct head's own range, in order, so each step lands by the usual gate. {ok, text}. ponytail: a merge train and a base that moves
    between this review and the landing are not handled; a land refusal then comes back as the step's own block."""
    state = Path(journal.STATE)
    verdicts, ladder = str(state / f"verdicts-{a.name}.json"), held_ladder(a.name, heads[-1])
    def drop_copies() -> None:  # the copies were written for this review only; a fix round writes new ones for its own head
        for h in dict.fromkeys(heads):
            Path(held_ladder(a.name, h)).unlink(missing_ok=True)
    if not land_tool.unreviewed(repo, branch, heads[-1], verdicts):  # a queue restarted after the verdict: same input, same model
        drop_copies()
        return {"ok": True, "text": "READY (the verdict this range already has; no second model pass)"}
    model = pick_reviewer(a, repo, branch, heads[-1], reviewer)
    ok, text = do_review(a, repo, heads[-1], ladder, verdicts, model)
    for wait in REVIEW_RETRY_WAITS_S:  # 2026-11-07: an SSL error after wake spent a batch's send-backs on no review at all
        if ok or not unreachable(text):
            break
        journal.append("work", name=a.name, step="review", ok=False, worktree=str(a.worktree),
                       detail=f"the reviewer could not reach its API: {text.strip().splitlines()[-1][:160]}; again in {wait} s")
        time.sleep(wait)
        ok, text = do_review(a, repo, heads[-1], ladder, verdicts, model)
    if not ok and unreachable(text):  # no review happened: keep the copies for the retry, and never send findings to the lane
        return {"ok": False, "error": True, "text": text}
    drop_copies()
    if not ok:
        return {"ok": False, "text": text}
    prev = land_tool.resolve_branch(repo, branch)
    keys = land_tool.commit_keys(repo, prev, heads[-1])
    shadow = json.loads(land_tool.safe_read(verdicts)).get(land_tool.range_key(keys, prev), {}).get("allow_shadow", [])
    for h in dict.fromkeys(heads):  # a fix round's head covers the steps after it: one verdict
        land_tool.write_verdict(verdicts, repo, prev, h, shadow)
        prev = h
    return {"ok": True, "text": text}


def main(a) -> int:
    """The chain; a pinned copy another lane's landing removed takes the rules with it, which is a row and a question, not a traceback."""
    try:
        return _chain(a)
    except jail.JailMissing as e:
        journal.append("work", name=a.name, issues=list(a.issues), step="rules", ok=False, detail=str(e), worktree=str(a.worktree))
        print(f"QUESTION: the rules this chain started from are gone or refuse: {e}")
        return 2


def _chain(a) -> int:
    issues = list(a.issues)

    def step(name: str, ok: bool, detail: str) -> bool:
        journal.append("work", name=a.name, issues=issues, step=name, ok=ok, detail=detail, worktree=str(a.worktree))
        return ok

    def question(why: str) -> int:
        print(f"QUESTION: {why}")
        return 2

    try:
        if not a.pinned:
            a.pinned = ensure_pinned(a.root, a.brief, getattr(a, "base", ""))
            a.repin = lambda: ensure_pinned(a.root, a.brief, getattr(a, "base", ""))
            step("pinned", True, a.pinned)
        cfg = check_tool.load(a.pinned)
        rules = tomllib.loads((Path(a.pinned) / "harness.toml").read_text())
        mdl = models.load(a.pinned)
        builder = a.model or models.for_role(mdl, "builder").model
        reviewer = models.for_role(mdl, "reviewer").model
        branch = rules["land"]["branch"]
    except (models.Question, ValueError, OSError, KeyError, RuntimeError) as e:
        step("rules", False, str(e))
        return question(f"the rules file cannot run the chain: {e}")
    repo = a.repo or cfg.engine_repo
    if not repo:
        step("rules", False, "no --repo and no [check].engine_repo")
        return question("no --repo and no [check].engine_repo in the pinned rules")
    Path(journal.STATE).mkdir(parents=True, exist_ok=True)
    if problem := land_tool.log_problem(Path(journal.STATE) / f"land-{a.name}.log"):  # before the worker and the ladder, not after
        step("rules", False, problem)
        return question(f"the land log cannot be written: {problem}")

    try:
        end = do_run(a, builder)
    except (RuntimeError, OSError, ValueError) as e:  # JailMissing is a RuntimeError: a start that raised is a question, not a traceback
        step("run", False, str(e))
        return question(f"the worker could not run: {e}")
    if not step("run", end in ("done", "done-unsaid"), end):
        return question(f"the worker ended {end!r}, not done; read its handoff and the journal, then decide")
    r = after_run(a, repo, branch, reviewer)
    if not r["ok"]:
        return question(r["why"])
    out = r["out"]
    print(next((x for x in out.splitlines() if x.startswith("READY TO LAND")), out))
    return 0
