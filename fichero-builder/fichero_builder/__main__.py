"""`python -m fichero_builder run --worktree W --brief FILE ...` starts and watches a worker (run AS the worker user);
`python -m fichero_builder check REPO SINCE HEAD --pinned DIR [--id ID ...]` runs the project's ladder and prints typed JSON;
`python -m fichero_builder land REPO HEAD --pinned DIR --verdicts FILE --log FILE` runs the land gate and prints the push."""
from __future__ import annotations

import argparse
import contextlib
import os
import sys
import time
from pathlib import Path

import json

from fichero_builder import check_tool, cli_worker, client, journal, models, spec_tool, steps, pytest_slots, try_run, waiting, work
from fichero_builder import run as run_mod

# `builder selftest`: its own file plus the existing tests of the rules it guards, by id (never copied into test_selftest.py)
SELFTEST = ("tests/test_selftest.py",
            "tests/test_swift_not_run.py::test_the_probe_counts_a_background_session_of_the_ssh_user_as_usable",
            "tests/test_swift_not_run.py::test_the_train_rung_holds_on_a_swift_not_run_after_one_retry_elsewhere_and_sends_nobody_back")


def state_dir(rules_root, explicit) -> Path:
    """For `run`: --state, else $FICHERO_BUILDER_STATE, else `<[jail].workroot>/state` from the rules file (the shared area
    both users can read, so the owner reads the worker's journal without sudo), else the XDG default."""
    if explicit:
        return Path(explicit)
    env = client.state_env()  # the checkout's name, as journal.STATE reads it
    if os.environ.get(env):
        return Path(os.environ[env])
    f = Path(rules_root) / "harness.toml"
    if f.is_file():
        import tomllib

        workroot = tomllib.loads(f.read_text()).get("jail", {}).get("workroot")
        if workroot:
            return Path(workroot) / "state"
    return journal.STATE


def resolve(repo, rev: str) -> str:
    import subprocess

    r = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "-q", f"{rev}^{{commit}}"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""  # unknown rev = no sha, never the rev's own text (review 1 N9)


def checked(repo, pinned, head: str) -> bool:
    """The green `check` row of exactly <[land].branch>..head in the journal (dev-workflows.run.review-and-land: check before review and land)."""
    from fichero_builder import land_tool

    try:
        since = land_tool.resolve_branch(repo, tomllib_land_branch(pinned))
    except (RuntimeError, OSError, KeyError, ValueError):
        return False
    return land_tool.green_row(journal.read(), head, since) is not None


def tomllib_land_branch(pinned) -> str:
    import tomllib

    return tomllib.loads((Path(pinned) / "harness.toml").read_text())["land"]["branch"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="builder")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="start a worker through the start path and watch its session file; `builder run -- <cmd>` runs a command where the router picks (local.flow.one-router)")
    r.add_argument("--worktree", required=True)
    r.add_argument("--brief", required=True, help="file holding the brief text")
    r.add_argument("--root", default=str(Path.cwd()))
    r.add_argument("--name", default=f"worker-{int(time.time())}")
    r.add_argument("--model", help="default [models].builder of --root's harness.toml (no model name is written in code)")
    r.add_argument("--kind", default="claude", choices=["claude", "pi", "codex", "agy"])
    r.add_argument("--provider", default="anthropic", help="pi: the provider in Pi's models.json")
    r.add_argument("--agent-dir", help="pi: an OWNER-owned Pi agent dir holding models.json (prices and base URLs the cap trusts); required for --kind pi")
    r.add_argument("--scratch", help="pi: the scratch path the policy allows writes under (default $TMPDIR)")
    r.add_argument("--session", default="harness")
    r.add_argument("--host", default="", help="the runner this lane's session runs on (queue start sets it, local.run.workers-on-a-runner); the watcher stays here")
    r.add_argument("--tick", type=float, default=30.0)
    r.add_argument("--handoff", help="the handoff file a successor reads (default <worktree>/HANDOFF.md)")
    r.add_argument("--feed", help="the queue's lane: a folder only the owner writes; DONE ends the step, not the session; msg-<seq+1>.txt is typed into the same pane; `stop` ends it")
    r.add_argument("--role", default="", help="the lane's model role in [models] (queue add --role): its context is the window the handoff mark is taken from")
    r.add_argument("--seq", type=int, default=0, help="with --feed: the first brief's message number")
    r.add_argument("--attach", default="", help="watch the live session in this tmux pane instead of starting one (a watcher that died; local.run.sessions-survive-watchers)")
    r.add_argument("--base", default="", help="with --attach: the head the step was sent at")
    r.add_argument("--resume", default="", help="start by resuming this Claude session in the worktree (#8491); a fresh session when it cannot")
    r.add_argument("--idle", action="store_true", help="with --attach: no step is out (the session waits for its next message)")
    r.add_argument("--pinned", help="the pinned copy the run starts from: the worker's red prediction judges with it and never makes one")
    r.add_argument("--rules", help="the queue's <feed>/rules.json: the caps and [models], re-read every tick in place of --root's (#6851)")
    r.add_argument("--state", help="where the journal lives (default $FICHERO_BUILDER_STATE, else <[jail].workroot>/state, else the XDG state home)")
    c = sub.add_parser("check", help="run the ladder over SINCE..HEAD from the pinned copy; exit 1 if red")
    c.add_argument("--repo", help="the engine-owned repo to judge from (default [check].engine_repo of the pinned rules)")
    c.add_argument("since"), c.add_argument("head")
    c.add_argument("--pinned", required=True)
    c.add_argument("--id", action="append", default=[])
    c.add_argument("--guard-data", action="append", default=[], help="a guard data file (a .json under a check path) whose HEAD copy the guards read instead of the pinned one; the script stays pinned")
    c.add_argument("--approve-pinned-new", action="store_true", help="the manager approved this range's new files under a pinned path: recorded in the pinned-checks row, not refused")
    c.add_argument("--approve-red", action="store_true", help="the manager approved this range's red-on-base refusal (a test that passes on base by design): recorded in the row")
    c.add_argument("--approve-weakened", action="store_true", help="the manager approved this range's weakened tests (an owner ruling): recorded in the pinned-checks row, not refused")
    c.add_argument("--maintainer", action="store_true", help="a maintainer batch: a changed pinned file is recorded in the pinned-checks row, not refused; point --pinned at the candidate's own tree")
    c.add_argument("--state", help="where the journal lives (default: see run --state)")
    ms = sub.add_parser("milestone", help="a milestone's open issues as one cluster brief per build-order step; questions, never guesses")
    ms.add_argument("name", nargs="?", help="the milestone (default: the first in specs/milestones.txt with open issues)")
    ms.add_argument("--spec", help="the APPROVED spec whose Build order places the issues (default: the spec whose `> Milestone:` line names the milestone)")
    ms.add_argument("--repo-dir", default=str(Path.cwd())), ms.add_argument("--out", required=True, help="where the brief files go")
    ms.add_argument("--base", help="the base sha the briefs name (default: origin/<[land].branch> in --repo-dir)")
    ms.add_argument("--gh", default="gh")
    ms.add_argument("--enqueue", action="store_true", help="queue each step brief in the milestone's lane (worktree <[jail].workroot>/wt-<lane>), in build order")
    ms.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    rv = sub.add_parser("review", help="a review is a step kind: start (a session in a review worktree), check (the report), approve (file the issues, land the spec, queue the steps); "
                                       "add, set, list: the owner's review page (what to test in each build, a verdict per item)")
    rv.add_argument("action", choices=["start", "check", "approve", "add", "set", "list"])
    rv.add_argument("area", nargs="?", help="start, check, approve: a word of letters, digits and dashes; add, set: the item's id")
    rv.add_argument("--title", help="add: the item's title"), rv.add_argument("--where", default="", help="add: the item's area (Mac · import)"), rv.add_argument("--build", default="", help="add: the build to test")
    rv.add_argument("--how", action="append", default=[], help="add: one step to try (repeat)"), rv.add_argument("--why", default="", help="add: why it is on the list")
    rv.add_argument("--issue", default="", help="add: the issue URL"), rv.add_argument("--order", type=int, help="add: higher lists first (default: above the highest)")
    rv.add_argument("--status", help="add (default to-test), set: to-test | works | polish | bug | n/a"), rv.add_argument("--note", help="set: the verdict's note")
    rv.add_argument("--changed-since", help="list: only items whose verdict was set after this ts (2026-11-24T10:00:00)")
    rv.add_argument("--repo-dir", default=str(Path.cwd())), rv.add_argument("--report", help="check: the report file (default review-<area>.md in the review worktree)")
    rv.add_argument("--base", help="start: the commit the review worktree is made from (default origin/<[land].branch>)"), rv.add_argument("--scope", default="", help="start: what the review covers, in the brief")
    rv.add_argument("--milestone", help="start: fetch this milestone's issues into the brief; approve: the milestone the issues are filed in"), rv.add_argument("--spec", help="start: fetch the issues of this spec's milestone into the brief; approve: the review's spec, relative to the worktree")
    rv.add_argument("--after", default="", help="approve: the milestones.txt line the milestone goes after (default last)")
    rv.add_argument("--written-by", default="", help="start, approve: the Written-By trailer's text (the model and harness, from the brief)")
    rv.add_argument("--gh", default="gh"), rv.add_argument("--enqueue", action="store_true", help="approve: after the spec commit has landed, queue the milestone's steps (builder milestone M --enqueue)")
    rv.add_argument("--state", help="where the journal, the queue and the approve's map live (default: the owner's journal dir)")
    land = sub.add_parser("land", help="the land gate after a green check row: a READY verdict for the exact range and the boundary, no second ladder; prints the push, never pushes")
    land.add_argument("--repo", help="the engine-owned repo (default [check].engine_repo of the pinned rules)")
    land.add_argument("head")
    land.add_argument("--pinned", required=True), land.add_argument("--verdicts", required=True), land.add_argument("--log", required=True)
    land.add_argument("--state", help="where the journal lives (default: see run --state)")
    ld = sub.add_parser("landed", help="after a READY verdict and a green check: push (--push only), refresh, pin, fast-forward the jail root, update the issues")
    ld.add_argument("sha")
    ld.add_argument("--root", default=str(Path.cwd()), help="the checkout holding harness.toml ([land].branch, [land].pinned_dir, [check].engine_repo, [jail])")
    ld.add_argument("--repo", help="the engine-owned repo (default [check].engine_repo)")
    ld.add_argument("--verdicts", help="the owner-owned verdict store (default: the verdicts*.json under --state that holds a READY for the range)")
    ld.add_argument("--gh", default="gh")
    ld.add_argument("--push", action="store_true", help="push sha to origin/<branch> first; nothing else ever sets this")
    ld.add_argument("--no-issues", action="store_true", help="leave the cited issues alone")
    ld.add_argument("--keep-worktree", action="store_true", help="leave the worktree the work rows name: the queue's session is still open in it")
    ld.add_argument("--lane", default="", help="the lane the landing is for: named on its spec-ok-proposed rows")
    ld.add_argument("--train", default="", help="a merge train's id: the train's green is the verdict and the check; sha is merged onto the land branch")
    ld.add_argument("--step", default="", help="the lane/step key being landed, for the issues it owes (else the lane's cursor step)")
    ld.add_argument("--train-step", default="", help="with --train: the lane/step key the train's row must list as landed")
    ld.add_argument("--state", help="where the owner's journal lives (default: the owner's journal dir)")
    tr = sub.add_parser("triage", help="clean up the repo's GitHub metadata directly by the rules in harness.toml [triage]; --dry reads only")
    tr.add_argument("--labels", action="store_true", help="the closed label set only (step, type, priority, phase, needs-*, status:blocked); any other label is reported, never deleted, and its issues get what [triage.labels] maps it to")
    tr.add_argument("--specs", action="store_true", help="needs-spec on an issue inside a spec milestone that no spec cites, off one a spec cites; buckets left alone")
    tr.add_argument("--milestones", action="store_true", help="an issue goes to the milestone of the spec that cites it and loses its spec:* hint; a spec-less bug to Next release; empty milestones close; a spec-less milestone gets a write-the-spec issue")
    tr.add_argument("--assignees", action="store_true", help="the gh login on needs-your-decision / needs-your-test only; other assignees cleared")
    tr.add_argument("--order", action="store_true", help="read specs/milestones.txt and print proposed lines for milestones it lacks; never writes it")
    tr.add_argument("--move", type=int, metavar="N", help="move issue N to the milestone --to, with --reason as its comment; never a close")
    tr.add_argument("--to", metavar="MILESTONE", help="the milestone --move moves the issue to (it must exist)")
    tr.add_argument("--close", type=int, metavar="N", help="close issue N as --as (not-planned default) with --reason as its comment; only with --owner-approved")
    tr.add_argument("--reason", default="", help="why the issue closes: its comment, word for word")
    tr.add_argument("--as", dest="close_as", choices=["not-planned", "completed", "duplicate"], default="not-planned")
    tr.add_argument("--owner-approved", action="store_true", help="the owner (or the manager by the owner's delegation) approved this close")
    tr.add_argument("--dry", action="store_true"), tr.add_argument("--gh", default="gh")
    tr.add_argument("--root", default=str(Path.cwd()), help="the checkout holding harness.toml and docs/contributor_manual/specs")
    tr.add_argument("--state", help="where the journal lives (default: the owner's journal dir)")
    dp = sub.add_parser("deps", help="the open Dependabot PRs against the land branch: merge a green grouped or Actions bump, queue a step for a major or red one; --dry-run prints only")
    dp.add_argument("--dry-run", action="store_true"), dp.add_argument("--gh", default="gh")
    dp.add_argument("--root", default=str(Path.cwd()), help="the checkout holding harness.toml; gh runs from it")
    dp.add_argument("--state", help="where the journal and queue live (default: the owner's journal dir)")
    ps = sub.add_parser("project-sync", help="keep Project 16's Order, Build order, Spec, Step, Wave and Status in step with the milestones, labels and queue (#8649); only changed fields are written, in batches; --dry-run prints only")
    ps.add_argument("--dry-run", action="store_true"), ps.add_argument("--full", action="store_true", help="read every issue and the whole Project again")
    ps.add_argument("--repo"), ps.add_argument("--owner"), ps.add_argument("--number", type=int)  # defaults: harness.toml [github]
    ps.add_argument("--state", help="where the cache, the lock and the queue live (default: the owner's journal dir)")
    gw = sub.add_parser("github-watch", help="one pass over GitHub (the tests and security workflows on the land branch, Xcode Cloud, the release branch's reds as info): alerts for what failed")
    gw.add_argument("--root", default=str(Path.cwd()), help="the checkout holding harness.toml; gh runs from it")
    gw.add_argument("--state", help="where the journal lives (default: the owner's journal dir)")
    q = sub.add_parser("queue", help="one long-running worker per lane, fed step by step: no action prints the steps; add; run (the owner-side loop; push only with --push); pause (no new step is fed); stop (the worker commits what is green and its session ends; the tree is kept); resume; hold-trains (the train running finishes, none starts: a hand landing or a restart waits for it; release-trains ends it); train-size N (the next train's size; editing train-memory.json by hand has no effect)")
    q.add_argument("action", nargs="?", choices=["add", "run", "pause", "resume", "tell", "stop", "move", "park", "unpark", "drop", "send-back", "landed", "moved", "said-done", "hold-trains", "release-trains", "train-size"])
    q.add_argument("size", nargs="?", type=int, help="train-size: the next train's size (the loop reads it each tick)")
    q.add_argument("--to", type=int, help="move: the step's new index in the lane's steps (below the cursor = next; past the end = last); with no --step, the lane's new index among the lanes")
    q.add_argument("--grace", type=float, default=300.0, help="stop: seconds the worker has to commit what is green before its session is closed")
    q.add_argument("--text", help="tell: the finding to put into the lane's live session"), q.add_argument("--file", help="tell: read the finding from this file")
    q.add_argument("--sha", help="landed: the commit a hand landing put on the branch"), q.add_argument("--lane"), q.add_argument("--worktree"), q.add_argument("--step"), q.add_argument("--brief"), q.add_argument("--issues", type=int, nargs="*", default=[])
    q.add_argument("--continues", default="", help="add: this brief repeats STEP's on purpose: a continuation (needs --left)")
    q.add_argument("--left", default="", help="add --continues: what is left of the step it continues; appended to the kept brief")
    q.add_argument("--alone", action="store_true", help="add: a step of its own, never a part of the lane's next batch (an urgent hang or crash)")
    q.add_argument("--hold", action="store_true", help="add: a milestone a person holds (the intake never takes this lane)")
    q.add_argument("--maintainer", action="store_true", help="add: a registered maintainer lane (the harness builder): its checks run --maintainer")
    q.add_argument("--role", default="", help="add: the lane's worker runs on this role of harness.toml [models] (and so do its handoff successors), not on `builder`")
    q.add_argument("--pane", default="", help="add: the external lane's tmux pane, told its findings and LANDED")
    q.add_argument("--kind", choices=["worker", "external"], default="worker", help="add: external = a branch the loop starts no worker for; `builder done` is its DONE")
    q.add_argument("--push", action="store_true"), q.add_argument("--once", action="store_true"), q.add_argument("--tick", type=float, default=30.0)
    q.add_argument("--gh", default="gh", help="resume: the gh that takes needs-your-decision off the resumed steps' issues")
    q.add_argument("--lanes", type=int, default=None, help="run (default 1; a flag wins over [loop].lanes): how many build-order milestones are worked at once, each by its own long-running worker; an empty one gives its lane the next milestone no lane holds; checks stay one at a time")
    q.add_argument("--root", default=str(Path.cwd())), q.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    lp = sub.add_parser("loop", help="the continuous loop (dev-workflows.run.loop): `queue run --push` forever with a heartbeat row a tick; lanes and rounds from [loop]")
    lp.add_argument("--root", default=str(Path.cwd())), lp.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    lp.add_argument("--tick", type=float, default=30.0), lp.add_argument("--lanes", type=int, help="default [loop].lanes, else 1")
    dn = sub.add_parser("done", help="an external lane's DONE (dev-workflows.run.loop-external-lane): its step at <sha> goes to the check, review and landing")
    dn.add_argument("lane"), dn.add_argument("sha", nargs="?", default=""), dn.add_argument("--sha", dest="sha_opt", default="")
    dn.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    dn.add_argument("--no-presubmit", action="store_true", help="skip the lane's ready check with guards (the manager's call, e.g. a known-red guard)")
    dn.add_argument("--root", default=".", help="the lane's worktree: a Swift diff there gets `builder swift build` before DONE (#8956)")
    cl = sub.add_parser("check-lane", help="the console's Run check (owner 2026-11-02): the pinned ladder over a lane's HEAD now, beside the loop; lands nothing")
    cl.add_argument("lane"), cl.add_argument("--root", default="."), cl.add_argument("--state", help="where the queue and the journal live")
    pc = sub.add_parser("precheck", help="the ladder's guards (every pinned guard the guards rung runs, the contract and since guards) over a worktree's HEAD in a scratch tree with the pinned copies laid over it, as the ladder does; each red with its exact fix when it is mechanical; lands nothing")
    pc.add_argument("worktree"), pc.add_argument("--head", default="HEAD"), pc.add_argument("--root", default=".", help="the checkout holding harness.toml (its [check].engine_repo and [land])")
    pc.add_argument("--pinned", default="", help="the pinned copy to judge with (default: the one the ladder uses for the current origin/<[land].branch>)")
    pc.add_argument("--state", help="where the journal lives")
    bc = sub.add_parser("build-check", help="the app's build rung over a lane's HEAD now, before its done: every error line with file:line and the log; a green result is reused by the ladder's build rung for the same tree; lands nothing")
    bc.add_argument("lane"), bc.add_argument("--root", default="."), bc.add_argument("--state", help="where the queue and the journal live")
    va = sub.add_parser("verify-all", help="everything on a checkout's HEAD verified before a dev DMG: every guard, the full engine suite (on [check].remote), the app build; one `verify` row; --build makes the dev DMG only after a green verdict")
    va.add_argument("--root", default="."), va.add_argument("--state", help="where the journal lives"), va.add_argument("--build", action="store_true"), va.add_argument("--full", action="store_true", help="also the guards [check].guard_skip leaves to the nightly"), va.add_argument("--no-jail", action="store_true", help="run as the calling user, not the jail user (the nightly's check on a remote Mac, where no jail user exists)")
    db = sub.add_parser("daily-builds", help="what the build rung never compiles ([check.daily_builds]: the iOS app, the Swift test target), on [check].build_remote only; exit 0 green, 1 red, 2 could not run (#6390)")
    db.add_argument("--root", default="."), db.add_argument("--state", help="where the journal lives")
    wst = sub.add_parser("worker-swift-test", help="a worker's named Swift suites on the iMac tester session ([check].worker_test_remote), in their own tree and derived data, under the runner's heavy lock: --suite Target/Suite [--suite ...]; exit 0 green, 1 red, 2 could not run")
    wst.add_argument("--suite", action="append", default=[]), wst.add_argument("--root", default="."), wst.add_argument("--state", help="where the journal lives")
    wst.add_argument("--local", action="store_true", help="run on the iMac tester session as before (default: GitHub's swift.yml through the loop, the iMac when GitHub is unavailable)")
    wst.add_argument("--lane", default="")
    wst.add_argument("--wait-min", type=float, default=20.0, help="how long to wait for the runner's lock before saying it is busy")
    wm = sub.add_parser("worker-measure", help="pages a minute of a worker's tree against the land branch's, on the runner ([check].worker_test_remote, [check].measure_folder) under its heavy lock: --steps regions,segment,read [--pages 30] [--base REF] [--wait-min N]; exit 0 measured, 2 could not run (no figure)")
    wm.add_argument("--steps", default="regions,segment,read"), wm.add_argument("--pages", type=int, default=30), wm.add_argument("--base", default=None, help="the land branch's tree; default origin/<[land].branch>"), wm.add_argument("--root", default="."), wm.add_argument("--state", help="where the journal lives")
    wm.add_argument("--wait-min", type=float, default=20.0, help="how long to wait for the runner's lock before saying it is busy")
    mr = sub.add_parser("model-report", help="per step kind and model: steps, first-time-green rate, rounds, seconds, USD and tokens before the first commit, from the queue's landed steps")
    mr.add_argument("--state", help="where the journal lives")
    tr_ = sub.add_parser("try", description=(_TRY_HELP := "run this worktree's committed tests (--tests PATH...) or guards (--guards check_x...) on GitHub's hosted runners, through the loop: "
                         "no credential here, a push scan first, one try per lane. A try NEVER lands anything: it only reports. When GitHub's share is full it runs here instead and says so (FELL BACK); exit 0 green, 1 red, 2 refused or no result"), help=_TRY_HELP)
    tr_.add_argument("--tests", nargs="+", default=[]), tr_.add_argument("--guards", nargs="+", default=[]), tr_.add_argument("--lane", default=""), tr_.add_argument("--root", default=".")
    tr_.add_argument("--compile", action="store_true", help="build the macOS app and its tests on GitHub's xcode-27 runner (you never run xcodebuild yourself)")
    tr_.add_argument("--swift-tests", nargs="*", default=None, help="the Swift unit tests (FicheroTests, or the given FicheroTests/Suite[/test] ids) on xcode-27")
    tr_.add_argument("--state", default="", help="the shared state dir; default <[jail].workroot>/state"), tr_.add_argument("--wait-min", type=float, default=try_run.WAIT_MAX_MIN, help="minutes to wait, at most 9 (the worker shell ends a command at 10)")
    tr_.add_argument("--collect", action="store_true", help="send nothing: wait for the result of this HEAD's try already sent")
    sw_ = sub.add_parser("swift", help="#8956: `builder swift build` builds the macOS app and its tests; `builder swift test [--only TestClass]` runs the Swift unit tests; both on GitHub's xcode-27 runner through the try path, and the compiler errors or failing tests come back as text")
    sw_.add_argument("what", choices=["build", "test"]), sw_.add_argument("--only", action="append", default=[], help="a Swift test class (FicheroTests/<Class>); repeat for more")
    sw_.add_argument("--lane", default=""), sw_.add_argument("--root", default=".")
    sw_.add_argument("--state", default="", help="the shared state dir; default <[jail].workroot>/state"), sw_.add_argument("--wait-min", type=float, default=try_run.WAIT_MAX_MIN, help="minutes to wait, at most 9 (the worker shell ends a command at 10)")
    hv = sub.add_parser("heavy", help="run a heavy command (xcodebuild, a full pytest run) under the machine's one-heavy-job lock; waits, and says who holds it after 30 s: builder heavy -- <cmd>")
    hv.add_argument("--state", help="where the journal and the lock live"), hv.add_argument("argv", nargs=argparse.REMAINDER)
    hb = sub.add_parser("heartbeat", help="the loop's watchdog: an alert row when the journal has no `loop` tick for more than --ticks ticks (once per silence); exit 1 while stale")
    hb.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    hb.add_argument("--tick", type=float, default=30.0), hb.add_argument("--ticks", type=int, default=3)
    hb.add_argument("--restart", metavar="ROOT", help="with no tick for 10 min kill the loop (loop.pid, with its children), dump its stacks and start `builder loop --root ROOT`, push once; the fourth restart in an hour pages instead (#9172)")
    stt = sub.add_parser("selftest", help="the builder's self-tests (SELFTEST: tests/test_selftest.py and the existing tests it names) and a dry pass of the velocity check over the live journal and queue (no row, no alert); exit 1 on a red test or a broken rule")
    stt.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    la = sub.add_parser("launchd", help="write the owner's three LaunchAgents (the loop and the console with KeepAlive, started at login; the heartbeat watchdog every 3 ticks); --load also loads them")
    la.add_argument("--root", default=str(Path.cwd())), la.add_argument("--state"), la.add_argument("--tick", type=float, default=30.0)
    la.add_argument("--port", type=int, default=8766, help="the console's port"), la.add_argument("--load", action="store_true", help="launchctl bootout + bootstrap each agent")
    la.add_argument("--out", default=str(Path.home() / "Library" / "LaunchAgents"))
    nr = sub.add_parser("nightly-run", help="one night's nightly in this process (the loop starts it detached, local.nightly.detached)")
    nr.add_argument("--root", default=str(Path.cwd())), nr.add_argument("--state"), nr.add_argument("--sha", required=True), nr.add_argument("--night", required=True)
    npf = sub.add_parser("nightly-preflight", help="what would make tonight's nightly red before any build (venv, jail user, ssh, the text); builds and publishes nothing")
    npf.add_argument("--root", default=str(Path.cwd())), npf.add_argument("--state")
    nst = sub.add_parser("nightly-status", help="the last nights' nightly rows; a red part shows the path of its whole log")
    nst.add_argument("--state"), nst.add_argument("--nights", type=int, default=3)
    rl = sub.add_parser("release", help="run (or resume) tonight's release stages; a model is started only when a stage is red (#6726)")
    rl.add_argument("--root", default=str(Path.cwd())), rl.add_argument("--state"), rl.add_argument("--run", help="the run id to resume (default: today's date)")
    rl.add_argument("--branch", required=True, help="the branch whose origin head is frozen as the candidate")
    rl.add_argument("--merge-branch", default="", help="the PR branch the merge stage squash-merges; no merge stage without it")
    rl.add_argument("--mac", default="local", help="candidate machines for the Mac chain, comma-separated, first usable wins"), rl.add_argument("--ios", default="local"), rl.add_argument("--check-runner", default="local")
    rl.add_argument("--floor-gb", type=int, default=60, help="the free disk a runner needs")
    al = sub.add_parser("alert", help="answer one alert row (dev-workflows.run.loop-alerts): retry | park | ask-owner, or approve | send-back for needs-maintainer")
    al.add_argument("id"), al.add_argument("action"), al.add_argument("--text", default="", help="send-back of a worker's question: the answer"), al.add_argument("--for-builder", action="store_true", help="the answer is a ruling for every lane, not only the step's (#8491)")
    al.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    al.add_argument("--gh", default="gh"), al.add_argument("--root", default=str(Path.cwd()), help="the checkout gh runs from (ask-owner)")
    bd = sub.add_parser("build", help="the dev DMG through the project's own script, as the owner: one journal row, the DMG's path and pass or fail; a full release is refused")
    bd.add_argument("--dev", action="store_true", help="required: the dev tier, no version stamp, no notarizing")
    bd.add_argument("--root", default=str(Path.cwd()), help="the checkout to build"), bd.add_argument("--state", help="where the journal and the log live (default: the owner's journal dir)")
    me = sub.add_parser("measure", help="run a script on a test machine against a lane's commit (git archive of its engine source): one measure row, told to the lane's pane")
    me.add_argument("--lane", required=True), me.add_argument("--machine", required=True), me.add_argument("--sha", default="")
    me.add_argument("--root", default=str(Path.cwd())), me.add_argument("--state"), me.add_argument("argv", nargs=argparse.REMAINDER)
    pf = sub.add_parser("perf", help="the performance sweep's hotspot table (#6600): `show [run]`, `diff <a> <b>`, `read --app-log F --engine-log F` (rows from logs a run already wrote)")
    pf.add_argument("action", choices=["show", "diff", "read", "profile"]), pf.add_argument("args", nargs="*"), pf.add_argument("--state")
    pf.add_argument("--app-log"), pf.add_argument("--engine-log"), pf.add_argument("--run"), pf.add_argument("--machine-model")
    pf.add_argument("--gate", help="profile: the gate dir on the Dev Disk"), pf.add_argument("--machine"), pf.add_argument("--root", default=str(Path.cwd()))
    pf.add_argument("--workload", default="logs"), pf.add_argument("--group-by", default="", help="comma-separated PERF context keys that split a span row")
    rs = sub.add_parser("rung-stats", help="per-rung duration (mean, p90, max, total) from the journal's rung rows")
    rs.add_argument("--since", default="", help="an ISO timestamp or date: only rows from then on"), rs.add_argument("--state")
    rs.add_argument("--flow", action="store_true", help="the check flow's targets (local.flow.report): one line each, ok or over; exit 1 when any is over")
    rs.add_argument("--root", default=".", help="where harness.toml's [flow] targets are read")
    rb = sub.add_parser("rollback", help="pin the loop's follow to the known-good builder sha (builder-good.json) or --to SHA: its next follow moves the checkout there, re-execs and follows no newer tip; --release follows the tip again (local.safe.known-good-sha)")
    rb.add_argument("--to", default="", help="the builder sha to pin (default: the known-good one)"), rb.add_argument("--release", action="store_true")
    rb.add_argument("--root", default="", help="the loop's checkout (default: the state dir's live-root)"), rb.add_argument("--state")
    tp = sub.add_parser("throughput", help="the builder throughput numbers a day and for the window, from the journal files (local.throughput.before-after-report)")
    tp.add_argument("--since", required=True, help="a date, e.g. 2026-12-10"), tp.add_argument("--until", required=True, help="a date, not included")
    tp.add_argument("--against", nargs=2, metavar=("SINCE", "UNTIL"), help="a second window printed beside the first, with the change")
    tp.add_argument("--json", action="store_true"), tp.add_argument("--issues", action="store_true", help="also count issues opened and closed (gh)")
    tp.add_argument("--state")
    mt = sub.add_parser("metrics", help="the one hourly line the owner reads: landings and closes per hour, tokens and USD per landing by tier, median queued-to-landed, busiest wait (plan.efficiency.hourly-line)")
    mt.add_argument("--hours", type=float, default=1.0), mt.add_argument("--json", action="store_true"), mt.add_argument("--state")
    mt.add_argument("--by-role", action="store_true", help="also print each day's tokens, USD and sessions per role, with the cache and output split where the rows carry it (#9268)")
    hl = sub.add_parser("health", help="the hourly builder numbers beside their targets: landings, trains, outcomes, waits, backlog, builds, waste (local.health.hourly-numbers)")
    hl.add_argument("--hours", type=float, default=1.0), hl.add_argument("--json", action="store_true"), hl.add_argument("--state")
    hl.add_argument("--strict", action="store_true", help="exit 1 when any number is off target")
    wt = sub.add_parser("watch", help="the manager's watch as a script (#9265): log the numbers, exit 10 (and print the cards) only when a model session is worth starting")
    wt.add_argument("--batch", type=int, default=5), wt.add_argument("--state")
    mc = sub.add_parser("machines", help="test machines: `sync <name>` installs the test plugins at the jail venv's exact pins into the machine's gate venv")
    mc.add_argument("action", choices=["sync", "scanners"]), mc.add_argument("machine", nargs="?", default=""), mc.add_argument("--install", action="store_true", help="scanners: install the pinned security scanners where missing first"), mc.add_argument("--root", default=str(Path.cwd())), mc.add_argument("--state")
    ins = sub.add_parser("install", help="copy the newest dev DMG to a [machines] test machine over ssh, install it in ~/Applications there, open it and say whether the app and its engine run")
    ins.add_argument("machine", nargs="?", default=""), ins.add_argument("dmg", nargs="?", default=""), ins.add_argument("--root", default=str(Path.cwd())), ins.add_argument("--state")
    ins.add_argument("--corpus", action="store_true", help="instead of a DMG: make every corpus in the manifest, hash-verified, under --dest (refused on a mismatch)")
    ins.add_argument("--manifest", default=""), ins.add_argument("--dest", default="")
    pw = sub.add_parser("perf-warnings", help="the ranked warnings list (#6610): xcode kinds, SwiftLint and ruff rules in one list; --file files one issue per kind, closing a kind at zero")
    pw.add_argument("--run", default=""), pw.add_argument("--state"), pw.add_argument("--gh", default="gh")
    pw.add_argument("--xcode", action="append", default=[], metavar="PLATFORM=PATH", help="a result bundle (or its build-results JSON) per platform: mac, ios, ipad")
    pw.add_argument("--swiftlint", help="check_swiftlint_warning_ratchet.py --json output"), pw.add_argument("--ruff", help="a JSON object {rule: count}")
    pw.add_argument("--pbxproj", help="a project.pbxproj: phases with no outputs are listed"), pw.add_argument("--file", action="store_true", help="file and close the issues")
    tl = sub.add_parser("tell", help="a message into a Claude Code pane, submitted; over 400 characters it goes to a file and the pane reads it")
    tl.add_argument("pane"), tl.add_argument("message", nargs="+"), tl.add_argument("--state"), tl.add_argument("--task"), tl.add_argument("--generation", type=int)
    lp = sub.add_parser("lane-preflight", help="report the worktree, its branch and whether the contract info.version equals pyproject; report only, never repairs; exit 1 stale, 2 unreadable")
    lp.add_argument("--worktree", default=str(Path.cwd()))
    ts = sub.add_parser("test", help="the pinned pytest over test paths on the land branch's tip (or --head) in a scratch tree, as the jail user, local or [check].remote; one test row")
    ts.add_argument("paths", nargs="+"), ts.add_argument("--head", default=""), ts.add_argument("--root", default=str(Path.cwd())), ts.add_argument("--state")
    ln = sub.add_parser("lane", help="ticked issues as one lane: a cluster brief from them, queued as a worker lane in the jail (the console's Start as one lane)")
    ln.add_argument("name"), ln.add_argument("--issues", type=int, nargs="+", required=True), ln.add_argument("--root", default=str(Path.cwd()))
    ln.add_argument("--gh", default="gh"), ln.add_argument("--state")
    od = sub.add_parser("order", help="the owner's build order (JSON {order, parked}) as one commit on branch build-order, queued as a tiny batch the loop lands")
    od.add_argument("--file", required=True), od.add_argument("--root", default=str(Path.cwd())), od.add_argument("--state")
    rm = sub.add_parser("roadmap", help="the plan as data (milestones.txt, the snapshot of GitHub's milestone order): `check` refuses a listed milestone not on GitHub and reports the gaps; `areas` prints a `Spec: <area>` title per code area with no spec; `questions` lists the specs' open questions")
    rm.add_argument("what", choices=("check", "questions", "areas")), rm.add_argument("--root", default=str(Path.cwd())), rm.add_argument("--gh", default="gh")
    rm.add_argument("--json", action="store_true"), rm.add_argument("--all", action="store_true", help="questions: answered ones too"), rm.add_argument("--state")
    tb = sub.add_parser("triage-bulk", help="the backlog triage in bulk: `plan` reads only; `apply` closes the next 50 with evidence, a tenth reviewed by a second model; `undo BATCH` reopens a batch")
    tb.add_argument("what", choices=("plan", "judge", "apply", "recheck", "undo")), tb.add_argument("batch", nargs="?", default="")
    tb.add_argument("--batches", type=int, default=1, help="judge: how many batches of 50 a worker reads (each one's cost is a row)")
    tb.add_argument("--newest", action="store_true", help="judge: the newest issues first")
    tb.add_argument("--cls", default="fixed", choices=("fixed", "residue", "duplicate", "obsolete", "spec-ok"), help="recheck: the held class to read one by one")
    tb.add_argument("--only", default="", help="plan: keep just these issue numbers (space or comma separated), e.g. the issues cited only by Part-of lines (#8090)")
    tb.add_argument("--only-class", default="", choices=("", "fixed", "residue", "duplicate", "obsolete", "spec-ok"), help="apply: take this class alone")
    tb.add_argument("--root", default=str(Path.cwd())), tb.add_argument("--gh", default="gh"), tb.add_argument("--state")
    et = sub.add_parser("eta", help="when the backlog reaches zero: each milestone's and the whole backlog's 20/50/80%% dates at the trailing 7- and 14-day net close rate (the console's, else read from GitHub)")
    et.add_argument("--json", action="store_true"), et.add_argument("--line", action="store_true", help="the status text's one line only")
    et.add_argument("--root", default=str(Path.cwd())), et.add_argument("--gh", default="gh"), et.add_argument("--state")
    hl = sub.add_parser("land-by-hand", help="before any hand push: fetch origin, refuse a head that does not fast-forward the land branch or whose new commits cross the boundary; prints the push (--push runs it)")
    hl.add_argument("head"), hl.add_argument("--repo", default=str(Path.cwd()), help="the engine checkout to push from")
    hl.add_argument("--root", default=str(Path.cwd()), help="where harness.toml is"), hl.add_argument("--push", action="store_true"), hl.add_argument("--state")
    au = sub.add_parser("auto", help="the day's auto decisions (the manager's audit): every `auto` journal row by rule, with head, file and why")
    au.add_argument("--day", default="", help="YYYY-MM-DD (default: today)"), au.add_argument("--state")
    au.add_argument("--root", default=str(Path(__file__).resolve().parents[2]), help="the checkout whose specs say what is folded")
    ss = sub.add_parser("sweep-scratch", help="the ladders' old scratch dirs in the jail's workroot: --list writes the list (deletes nothing), --delete FILE removes exactly those, each re-checked")
    g = ss.add_mutually_exclusive_group(required=True)
    g.add_argument("--list", action="store_true"), g.add_argument("--delete", metavar="FILE")
    ss.add_argument("--retain-h", type=float, default=6.0), ss.add_argument("--root", default=str(Path.cwd())), ss.add_argument("--state")
    sw = sub.add_parser("sweep", help="clean up one landed worktree through the landing's sweep: a patch first, git worktree remove, never rm; a jail tree as the worker")
    sw.add_argument("--worktree", required=True), sw.add_argument("--root", default=str(Path.cwd())), sw.add_argument("--state")
    cs = sub.add_parser("status", help="the owner's console on 127.0.0.1: lanes live, alerts with their actions, Build, loop start/stop; /api/status, /api/events, POST /api/action onto the existing verbs")
    cs.add_argument("--port", type=int, default=8766), cs.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    cs.add_argument("--root", default=str(Path.cwd()), help="the checkout whose harness.toml the verbs read")
    mcp = sub.add_parser("mcp", help="the builder's MCP server on stdio: the console's reads and controls as tools (status, lanes, alerts, now, review_list, thread; lane_pause, lane_resume, alert_answer, review_verdict, message_manager)")
    mcp.add_argument("--root", default=str(Path.cwd()), help="the checkout whose harness.toml the verbs read"), mcp.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    w = sub.add_parser("work", help="run, patches, fetch, check, review, land as one process; stops with QUESTION: (exit 2), never pushes")
    w.add_argument("--brief", required=True), w.add_argument("--worktree", required=True), w.add_argument("--name", required=True)
    w.add_argument("--kind", default="claude", choices=["claude"])
    w.add_argument("--issues", type=int, nargs="+", required=True)
    w.add_argument("--pinned", help="override: the pinned copy to read the rules from (default [land].pinned_dir/pinned-<base7> of --root's harness.toml, made from the engine repo when missing)")
    w.add_argument("--base", help="the base sha (default: the brief's first line `(base <sha>)`)")
    w.add_argument("--ids", nargs="+", default=[], help="the item's behaviour ids: protected from a rewrite of their spec acceptance")
    w.add_argument("--repo", help="the engine-owned repo (default [check].engine_repo of the pinned rules)")
    w.add_argument("--model", help="the builder's model (default [models].builder)")
    w.add_argument("--root", default=str(Path.cwd())), w.add_argument("--session", default="harness")
    w.add_argument("--tick", type=float, default=30.0)
    w.add_argument("--state", help="where the journal, patches, ladder and verdicts live (default: the owner's journal dir)")
    bn = sub.add_parser("burn", help="the burn-down: `add <milestone>` makes the lane burn-<milestone> with its [loop].only entry and first step (spec-1 when the milestone has no spec in the builder's format, else burn-1); `add '(none)'` is the pass over issues with no milestone; `owner` lists the awaiting-owner issues; `counts` prints each burn milestone's open and closed-this-week counts and verdicts")
    bn.add_argument("what", choices=["add", "owner", "counts"]), bn.add_argument("milestone", nargs="?", default="")
    bn.add_argument("--root", default=str(Path.cwd())), bn.add_argument("--gh", default="gh"), bn.add_argument("--state", help="where the queue and the journal live (default: the owner's journal dir)")
    st = sub.add_parser("steps", help="file one issue per build-order step of an APPROVED spec under its milestone; a second run updates")
    st.add_argument("--spec", required=True), st.add_argument("--gh", default="gh"), st.add_argument("--dry-run", action="store_true")
    st.add_argument("--state", help="where the journal lives (default: the owner's journal dir)")
    fl = sub.add_parser("file", help="a milestone and one issue under it from a brief (created if absent, edited by exact title otherwise); --dry-run writes nothing; never pushes")
    fl.add_argument("--milestone", required=True), fl.add_argument("--title", required=True), fl.add_argument("--body-file", required=True)
    fl.add_argument("--label", action="append", default=[]), fl.add_argument("--gh", default="gh"), fl.add_argument("--dry-run", action="store_true")
    fl.add_argument("--state", help="where the journal lives (default: the owner's journal dir)")
    wv = sub.add_parser("waves", help="`plan --milestone T [--workers N] [--simulate] [--json]`: what the builder would hand out now per spec track, wave by wave; read-only, changes nothing (#8653). `feed --dry-run`: what the feeder would queue, close or move aside on each idle or parked wave lane now, and why; `feed` without --dry-run is refused (the loop runs it) (#9520)")
    wv.add_argument("what", choices=["plan", "feed"]), wv.add_argument("--milestone"), wv.add_argument("--dry-run", action="store_true"), wv.add_argument("--root", default=str(Path.cwd())), wv.add_argument("--workers", type=int, default=11)
    wv.add_argument("--simulate", action="store_true"), wv.add_argument("--minutes-per-step", type=int, default=30), wv.add_argument("--json", action="store_true"), wv.add_argument("--gh", default="gh")
    sp = sub.add_parser("spec", help="write the spec-writer's brief for an issue to FILE; starts no worker")
    sp.add_argument("--issue", type=int, required=True), sp.add_argument("--out", required=True), sp.add_argument("--gh", default="gh")
    sp.add_argument("--root", default=str(Path.cwd()), help="the checkout holding harness.toml and the spec template")
    sp.add_argument("--state", help="where the journal lives (default: the owner's journal dir)")
    args = sys.argv[1:] if argv is None else list(argv)
    if args[:2] == ["run", "--"]:  # local.flow.one-router (manager msg-6): the builder decides where the command runs
        if not args[2:]:
            print("REFUSED: builder run -- <command>")
            return 2
        return check_tool.run_routed(args[2:], Path.cwd(), check_tool.load(check_tool.pinned_root(Path.cwd())))
    a = ap.parse_args(args)
    if a.cmd == "lane-preflight":
        from fichero_builder import lane_preflight

        return lane_preflight.main(Path(a.worktree))
    if a.cmd == "waves":
        from fichero_builder import queue as queue_mod, waves

        if a.what == "feed":
            if not a.dry_run:
                print("REFUSED: `waves feed` only runs as --dry-run; the loop feeds the lanes", file=sys.stderr)
                return 2
            try:
                print(waves.format_feed(waves.run_feed(a.root, waves.GhClient(a.gh), queue_mod, dry=True)))
            except (RuntimeError, ValueError, OSError) as e:
                print(f"REFUSED: {e}", file=sys.stderr)
                return 1
            return 0
        if not a.milestone:
            print("REFUSED: plan needs --milestone", file=sys.stderr)
            return 2
        try:
            issues = waves.read_milestone(a.milestone, waves.GhClient(a.gh))
        except (RuntimeError, ValueError, OSError) as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 1
        p = waves.plan(issues, a.workers)
        s = waves.simulate(issues, a.workers, a.minutes_per_step) if a.simulate else None
        if a.json:
            print(json.dumps({"plan": p, "simulation": s}, indent=1))
        else:
            print(waves.format_plan(p, {i["number"]: i["title"] for i in issues}))
            if s:
                print("\nsimulation (%d workers, %d min/step):" % (a.workers, a.minutes_per_step))
                print(waves.format_simulation(s))
        return 0
    if a.cmd == "burn":
        from fichero_builder import burn

        return burn.main(a)
    if a.cmd == "milestone":
        import tomllib

        from fichero_builder import brief_tool, codemap, milestone, queue, triage

        journal.STATE = Path(a.state) if a.state else journal.STATE
        if not (Path(a.repo_dir) / "harness.toml").is_file():  # a refusal with a row, never a traceback (real use 2026-11-02)
            print(f"REFUSED: {a.repo_dir} has no harness.toml: --repo-dir must be a checkout of the project")
            journal.append("milestone", refused="rules", detail=f"no harness.toml in {a.repo_dir}")
            return 1
        if not a.name:
            try:
                a.name, spec = triage.first_open(a.repo_dir, a.gh)
            except triage.Refused as e:
                print(f"REFUSED: {e}")
                return 1
            a.spec = a.spec or str(spec)
            print(f"milestone {a.name} (first in milestones.txt), spec {a.spec}")
        if not a.spec:
            print("REFUSED: --spec is needed when the milestone is named")
            return 1
        if not Path(a.spec).is_absolute():  # --spec is read against --repo-dir, never the cwd
            a.spec = str(Path(a.repo_dir) / a.spec)
        if not Path(a.spec).is_file():
            print(f"REFUSED: the spec {a.spec} is not a file (--spec is read against --repo-dir)")
            return 1
        order = milestone.build_order(a.spec, root=a.repo_dir)
        planned = milestone.plan(milestone.list_issues(a.name, gh=a.gh, cwd=str(a.repo_dir)), order, milestone.spec_slug(a.spec))
        planned = {**planned, "clusters": milestone.split_big(planned["clusters"])}
        rules_doc = tomllib.loads((Path(a.repo_dir) / "harness.toml").read_text())
        base = a.base or resolve(a.repo_dir, "origin/" + rules_doc.get("land", {}).get("branch", ""))
        rules = rules_doc.get("brief", {}).get("rules", "")
        try:
            written = milestone.write_briefs(planned, out=a.out, repo_dir=a.repo_dir, base=base, rules=rules,
                                             fetch=lambda n: brief_tool.fetch_issue(n, gh=a.gh, cwd=str(a.repo_dir)), cluster=brief_tool.cluster_for(a.repo_dir, need_tests="check" in rules_doc),
                                             spec_path=a.spec, binary=codemap.owner_binary(a.repo_dir), lane=queue.slug(a.name) if a.enqueue else "", queued=milestone.queued_steps(queue.slug(a.name)) if a.enqueue else ())
        except (brief_tool.Refused, RuntimeError) as e:  # a RuntimeError is an issue gh could not read: no brief is written (#7314)
            print(f"REFUSED: {e}")
            journal.append("milestone", refused="brief", detail=str(e))
            return 1
        for c, p in zip(planned["clusters"], written):
            print(f"Step {c['step']}: {', '.join('#%d' % i['number'] for i in c['issues'])} -> {p}")
        if a.enqueue:
            workroot = rules_doc.get("jail", {}).get("workroot", "")
            lane = queue.slug(a.name)
            for c, p in zip(planned["clusters"], written):
                queue.add(lane, str(Path(workroot) / f"wt-{lane}"), c["step"], str(p), [i["number"] for i in c["issues"]], waits=c["waits"])
        for q in planned["questions"]:
            print(f"QUESTION: {q}", file=sys.stderr)
        return 0 if not planned["questions"] else 2
    # run (as the worker) journals under the shared workroot; check and land (as the owner) keep the owner's own journal,
    # because land trusts the check row: a journal the worker can write would let a worker forge one.
    journal.STATE = state_dir(a.root, a.state) if a.cmd == "run" else (Path(a.state) if a.state else journal.STATE)
    if a.cmd == "work":
        return work.main(a)
    if a.cmd == "triage":
        from fichero_builder import triage

        return triage.main(a)
    if a.cmd == "github-watch":
        from fichero_builder import gh_watch

        return gh_watch.main(a)
    if a.cmd == "project-sync":
        from fichero_builder import project_sync

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return project_sync.main(a)
    if a.cmd == "deps":
        from fichero_builder import deps

        return deps.main(a)
    if a.cmd == "build":
        from fichero_builder import build

        return build.main(a)
    if a.cmd == "alert":
        from fichero_builder import queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, msg = queue.answer(a.id, a.action, gh=a.gh, cwd=a.root, text=a.text)
        if rc == 0 and a.action == "send-back" and (f := waiting.save_ruling(a.id, a.text, a.for_builder)):  # a person's answer is a ruling (#8491)
            msg += f"; saved as a ruling in {Path(f).name}"
        print(msg)
        return rc
    if a.cmd == "heavy":
        import subprocess

        argv = [x for i, x in enumerate(a.argv) if not (i == 0 and x == "--")]
        if not argv:
            print("REFUSED: builder heavy -- <command>")
            return 2
        with journal.heavy("heavy: " + " ".join(argv)[:80]):
            return subprocess.run(argv, env={**os.environ, journal.HEAVY_ENV: "1"}).returncode
    if a.cmd == "try":
        return _try(a)
    if a.cmd == "swift":
        return _swift(a)
    if a.cmd == "worker-swift-test":
        journal.STATE = Path(a.state) if a.state else journal.STATE
        import tomllib

        root = Path(a.root).resolve()
        old = lambda: check_tool.worker_swift_test(a.root, check_tool.load(root), a.suite, a.wait_min)  # noqa: E731
        rules = tomllib.loads((root / "harness.toml").read_text()) if (root / "harness.toml").is_file() else {}
        rc, msg = try_run.worker_swift_test(root, Path(a.state) if a.state else Path(rules.get("jail", {}).get("workroot", "")) / "state",
                                            a.lane or (root.name[3:] if root.name.startswith("wt-") else ""), a.suite, client.land_branch(root), 60.0, old, a.local)
        print(msg)
        return rc
    if a.cmd == "worker-measure":
        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, msg = check_tool.worker_measure(a.root, check_tool.load(Path(a.root)), [x for x in a.steps.split(",") if x], a.pages, a.wait_min, a.base)
        print(msg)
        return rc
    if a.cmd == "model-report":
        journal.STATE = Path(a.state) if a.state else journal.STATE
        from fichero_builder import queue
        for r in models.report([x for lane in queue.load() for x in lane["steps"]]):
            print(f"{r['kind']:13} {r['model']:7} steps={r['steps']} first-green={r['first_green']:.0%} rounds={r['rounds']} seconds={r['seconds']} usd={r['usd']} turns={r['turns']} tokens-first={r['tokens_first']}")
        return 0
    if a.cmd == "daily-builds":
        journal.STATE = Path(a.state) if a.state else journal.STATE
        cfg = check_tool.load(Path(a.root))
        res = check_tool.daily_builds(a.root, cfg)
        if cfg.daily_tests:  # every tree-scanning guardrail test on the checkout itself (2026-11-08: five sat red on integration for hours)
            res.append(("scan-tests", check_tool.green_runs(Path(a.root), list(cfg.daily_tests), (), cfg, 3600)))
        for i, (name, r) in enumerate(res):
            one = (r or {}).get("results", [r or {}])[0]  # a build has results; the green run is its own row
            bug = False
            if r is not None and not r["ok"] and not r.get("remote_env_red"):
                if name == "scan-tests" and not one.get("log"):  # the green run keeps tails only: they are its whole output
                    lg = journal.STATE / "build-logs" / f"daily-scan-tests-{time.strftime('%Y%m%d-%H%M%S')}-local.log"
                    lg.parent.mkdir(parents=True, exist_ok=True)
                    lg.write_text("\n".join(f"$ {' '.join(map(str, x.get('argv', [])))}\n{x.get('stdout_tail', '')}\n--- stderr ---\n{x.get('stderr_tail', '')}" for x in (r.get("runs") or [r])))
                    one = {**one, "log": str(lg)}
                try:
                    full = Path(one["log"]).read_text(errors="replace")
                except (KeyError, OSError):
                    bug = True
                why = "" if bug else check_tool.daily_red_why(full)
                r = {**r, "bug": bug}
            print(f"{name}: " + ("COULD NOT RUN (the remote is down)" if r is None
                                 else f"COULD NOT RUN on {r.get('remote', '?')}: {check_tool.env_red_why(one)} (log {one.get('log', '-')})" if r.get("remote_env_red")
                                 else "GREEN" if r["ok"] else "BUILDER BUG no log kept (the log is missing, so what failed is unknown)" if bug else f"RED {why} (log {one['log']})"))
            res[i] = (name, r)
        if any(r is not None and not r["ok"] and not r.get("remote_env_red") and not r.get("bug") for _, r in res):
            return 1
        if any(r is not None and r.get("bug") for _, r in res):
            return 2
        return 2 if not res or any(r is None or r.get("remote_env_red") for _, r in res) else 0
    if a.cmd == "verify-all":
        from fichero_builder import verify

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return verify.main(a)
    if a.cmd == "precheck":
        from fichero_builder import queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, msg = queue.precheck(a.root, a.worktree, a.head, a.pinned)
        print(msg)
        return rc
    if a.cmd == "build-check":
        from fichero_builder import queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, msg = queue.build_head(a.root, a.lane)
        print(msg)
        return rc
    if a.cmd == "check-lane":
        from fichero_builder import queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, msg = queue.check_head(a.root, a.lane)
        print(msg)
        return rc
    if a.cmd == "done":
        from fichero_builder import queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        if not a.no_presubmit:  # speed batch 2: the guards' reds die in the lane, before a ladder is spent
            ok, said = queue.presubmit(a.lane, a.sha_opt or a.sha)
            if not ok:
                print(f"REFUSED: the presubmit ([check].ready with its guards) is red; fix it, then done again:\n{said[-3000:]}")
                return 1
            if said.startswith(("presubmit skipped", "presubmit green but")):
                print(said.splitlines()[0])
        lane = next((x for x in queue.load() if x["id"] == a.lane), None)  # the sha lives in the lane's worktree, not in the builder's root
        if (swift_why := _done_swift_gate(Path(a.root).resolve(), a.sha_opt or a.sha or "HEAD", Path(lane["worktree"]) if lane else Path(a.root).resolve())):
            print(f"REFUSED: {swift_why}")
            return 1
        why = queue.done(a.lane, a.sha_opt or a.sha)
        paused = not why and any(x["id"] == a.lane and x.get("paused") for x in queue.load())
        print(f"REFUSED: {why}" if why else f"{a.lane}: DONE at {(a.sha_opt or a.sha or 'its HEAD')[:12]}, snapshot in land-{a.lane}; "
              + ("the lane is PAUSED: the head is recorded and waits for `builder queue resume`" if paused else "the loop checks it next tick"))
        return 1 if why else 0
    if a.cmd == "heartbeat":
        from fichero_builder import queue, watchdog

        journal.STATE = Path(a.state) if a.state else journal.STATE
        aid = queue.heartbeat_check(a.tick, a.ticks)
        if aid:
            print(f"ALERT {aid}: the loop's heartbeat is stale")
        if a.restart:  # #9172: its own rule, not once per alert: no tick for 10 min, at most 3 restarts an hour
            print(f"watchdog: {watchdog.watchdog_restart(a.restart, a.tick)}")
        return 1 if aid else 0
    if a.cmd == "selftest":
        import subprocess

        from fichero_builder import queue, watchdog

        journal.STATE = Path(a.state) if a.state else journal.STATE
        home = Path(__file__).resolve().parent.parent
        rc = subprocess.run([sys.executable, "-m", "pytest", *SELFTEST, "-q", "-p", "no:cacheprovider"],
                            cwd=home, env={**os.environ, "PYTHONPATH": str(home)}).returncode
        queue._train_memory()
        hits = watchdog.velocity(journal.read(), queue.load(), queue.TRAIN_SIZE[0], time.time())
        for h in hits:
            print(f"velocity: {h['metric']} {h['number']} (rule: {h['rule']})")
        print(f"selftest: tests {'green' if rc == 0 else f'red (pytest exit {rc})'}, {len(hits)} velocity rule(s) broken")
        return 1 if rc or hits else 0
    if a.cmd == "nightly-preflight":
        import tomllib

        from fichero_builder import nightly

        rules = tomllib.loads((Path(a.root) / "harness.toml").read_text())
        bad = nightly.preflight(a.root, nightly.load(rules), rules)
        print("\n".join(f"RED: {b}" for b in bad) or f"nightly preflight green (project venv {nightly.project_venv(a.root)})")
        return 1 if bad else 0
    if a.cmd == "nightly-status":
        from fichero_builder import nightly

        journal.STATE = Path(a.state) if a.state else journal.STATE
        print("\n".join(nightly.status(journal.read(), a.nights)) or "no nightly rows")
        return 0
    if a.cmd == "nightly-run":
        from fichero_builder import nightly, queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        ok = nightly.run_detached(a.root, journal.STATE, a.sha, a.night, lambda why: queue.alert("-", "nightly", why, str(journal.STATE), ["retry"]))
        return 0 if ok else 1
    if a.cmd == "release":
        from fichero_builder import release_run, start_tool

        journal.STATE = Path(a.state) if a.state else journal.STATE
        claude = start_tool.find_claude()
        if not claude:
            print("no claude on PATH: the manager session for a red stage cannot start")
            return 1
        run_id = a.run or time.strftime("%Y-%m-%d")
        st = release_run.real_stages(a.root, journal.STATE, run_id, branch=a.branch, mac=a.mac, ios=a.ios, check_runner=a.check_runner,
                                     floor_gb=a.floor_gb, text=release_run.notify, merge_branch=a.merge_branch)
        ok = release_run.run(run_id, st, release_run.manager_session(journal.STATE, claude),
                             lambda m: (print(m), release_run.notify(m)), plan=release_run.plan_for(bool(a.merge_branch)),
                             repair=release_run.real_repair(journal.STATE, a.root, run_id))
        return 0 if ok else 1
    if a.cmd == "launchd":
        from fichero_builder import queue

        paths = queue.launch_agents(a.root, a.out, state=a.state, tick_s=a.tick, port=a.port)
        for path in paths:
            print(f"wrote {path}" + ("" if a.load else f"\nload: launchctl bootstrap gui/$(id -u) {path}"))
        lines = queue.load_agents(paths) if a.load else []
        print("\n".join(lines)) if lines else None
        return 1 if any(ln.startswith("FAILED") for ln in lines) else 0
    if a.cmd == "loop":
        import tomllib

        from fichero_builder import queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        if pid := queue.other_loop():  # a launchd loop at login beside a hand-started one: never two (KeepAlive retries it)
            print(f"REFUSED: a loop already runs (pid {pid}, loop.pid)")
            return 1
        f = Path(a.root) / "harness.toml"
        cfg = tomllib.loads(f.read_text()).get("loop", {}) if f.is_file() else {}
        lanes_n = max(1, a.lanes or int(cfg.get("lanes", 1)))
        try:
            procs = queue.real_procs(a.root)
        except Exception as e:  # noqa: BLE001 - a rules file that cannot run the loop is a row and a line, never a traceback
            print(f"REFUSED: the rules file cannot run the loop: {e}")
            journal.append("loop", state="refused", detail=str(e)[-300:])
            return 1
        # manager 2026-11-04: a fresh loop (the LaunchAgent) took an old build-order milestone the hand loop had long skipped and started a
        # worker on steps lane-sharing had landed: the lanes are named in [loop].only, and milestones are taken only when feed_milestones is on
        queue.apply_loop_cfg(cfg)  # and again at every tick (#6589)
        return queue.run(procs, workers_n=queue.worker_slots(a.root, lanes_n), push=True, lanes_n=lanes_n, tick_s=a.tick, forever=True, heartbeat=True,
                         feed_milestones=bool(cfg.get("feed_milestones", False)), lanes_flag=bool(a.lanes))
    if a.cmd == "queue":
        from fichero_builder import queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return queue.main(a)
    if a.cmd == "measure":
        from fichero_builder import measure

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return measure.main(a)
    if a.cmd == "perf":
        from fichero_builder import perf_sweep

        return perf_sweep.main(a)
    if a.cmd == "rung-stats":
        from fichero_builder import rung_stats

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return rung_stats.main(a)
    if a.cmd == "rollback":
        from fichero_builder import safety

        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, msg = safety.rollback(a.root or safety.live_root(), a.to, release=a.release)
        print(msg)
        return rc
    if a.cmd == "throughput":
        from fichero_builder import throughput

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return throughput.main(a)
    if a.cmd == "metrics":
        from fichero_builder import efficiency

        return efficiency.main(a)
    if a.cmd == "watch":
        from fichero_builder import watch

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return watch.main(a)
    if a.cmd == "health":
        from fichero_builder import health

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return health.main(a)
    if a.cmd == "perf-warnings":
        from fichero_builder import perf_warnings

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return perf_warnings.main(a)
    if a.cmd == "machines":
        from fichero_builder import measure

        journal.STATE = Path(a.state) if a.state else journal.STATE
        if a.action == "scanners":  # the security rung's runner preflight (manager 2026-11-27)
            rc, out = measure.scanners(a.root, a.install, a.machine)
        elif not a.machine:
            rc, out = 2, "machines sync: name the machine"
        else:
            rc, out = measure.sync(a.root, a.machine)
        print(out)
        return rc
    if a.cmd == "install" and a.corpus:
        from fichero_builder import perf_corpus

        if not a.dest:
            print("install --corpus: --dest is the runner's corpus folder")
            return 2
        manifest = Path(a.manifest or Path(a.root) / "scripts" / "perf_corpus.json")
        try:
            held = perf_corpus.install(perf_corpus.load(json.loads(manifest.read_text())), a.root, a.dest)
        except ValueError as e:  # CorpusMismatch is one
            print(f"corpus refused: {e}")
            return 1
        print("\n".join(f"{n}: {p}" for n, p in held.items()))
        return 0
    if a.cmd == "install":
        if not a.machine:
            print("install: a machine name, or --corpus")
            return 2
        from fichero_builder import measure

        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, out = measure.install(a.root, a.machine, a.dmg)
        print(out)
        return rc
    if a.cmd == "tell":
        from fichero_builder import tell

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return tell.main(a)
    if a.cmd == "test":
        import subprocess
        import tomllib

        journal.STATE = Path(a.state) if a.state else journal.STATE
        doc = tomllib.loads((Path(a.root) / "harness.toml").read_text())
        repo, branch = doc["check"]["engine_repo"], doc["land"]["branch"]
        subprocess.run(["git", "-C", repo, "fetch", "-q", "origin", branch], capture_output=True)
        head = a.head or f"origin/{branch}"
        r = check_tool.run_tests(repo, head, a.root, a.paths)
        journal.append("test", head=head, paths=a.paths, ok=bool(r.get("ok")), seconds=r.get("seconds"), remote=r.get("remote", ""),
                       detail=(r.get("stdout_tail") or "")[-600:])
        print(r.get("stdout_tail", "")[-3000:])
        return 0 if r.get("ok") else 1
    if a.cmd == "lane":
        from fichero_builder import queue

        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, out = queue.lane_from_issues(a.root, a.name, a.issues, gh=a.gh)
        print(out)
        return rc
    if a.cmd == "order":
        from fichero_builder import order

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return order.main(a)
    if a.cmd == "roadmap":
        from fichero_builder import roadmap
        journal.STATE = Path(a.state) if a.state else journal.STATE
        return roadmap.main(a)
    if a.cmd == "triage-bulk":
        from fichero_builder import bulk_triage
        journal.STATE = Path(a.state) if a.state else journal.STATE
        return bulk_triage.main(a)
    if a.cmd == "eta":
        import time as _t
        import urllib.request

        from fichero_builder import eta
        journal.STATE = Path(a.state) if a.state else journal.STATE
        try:  # the console's copy, when it runs and has one (worked out hourly); else one gh read here
            v = json.loads(urllib.request.urlopen("http://127.0.0.1:8766/api/roadmap", timeout=3).read())
            est, flow = v["estimates"], v.get("flow", "")
        except (OSError, ValueError, KeyError):
            rows = eta.fetch(a.root, a.gh)
            est, flow = eta.estimate(rows, _t.strftime("%Y-%m-%d")), eta.flow(rows, _t.strftime("%Y-%m-%d"))
        if a.line:
            print(eta.line(est, flow))
        elif a.json:
            print(json.dumps(est, indent=1, sort_keys=True))
        else:
            for g, e in sorted(est.items(), key=lambda x: (x[0] != eta.ALL, x[0])):
                r = e["14"]
                print(f"{g:32} {e['open']:5} open  " + ("not converging" if r.get("not_converging") else f"{r['p20']} / {r['p50']} / {r['p80'] or 'later'}"))
        return 0
    if a.cmd == "land-by-hand":
        import subprocess as _sp

        from fichero_builder import land_tool
        journal.STATE = Path(a.state) if a.state else journal.STATE
        ok, said, argv = land_tool.hand_gate(a.repo, a.head, a.root)
        print(said if not ok else ("pushing: " if a.push else "READY: ") + said)
        if ok and a.push:
            return _sp.run(argv).returncode
        return 0 if ok else 1
    if a.cmd == "auto":
        import collections
        import time as _t

        journal.STATE = Path(a.state) if a.state else journal.STATE
        day = a.day or _t.strftime("%Y-%m-%d")
        rows = [r for r in journal.read() if r.get("event") == "auto" and str(r.get("ts", "")).startswith(day)]
        by = collections.defaultdict(list)
        for r in rows:
            by[r.get("rule", "?")].append(r)
        print(f"{len(rows)} auto decision(s) on {day}" + ("" if rows else ": none"))
        for rule, rs in sorted(by.items()):
            print(f"\n{rule}: {len(rs)}")
            for r in rs:
                print(f"  {r.get('ts', '')[11:19]} {str(r.get('head', ''))[:9]} {r.get('file', '')}: {r.get('detail', '')}")
        from fichero_builder import landed
        open_ = landed.unfolded_proposals(a.root, journal.read())
        print(f"\nspec-ok proposals not folded yet (any day): {len(open_)}")
        for r in open_:
            print(f"  {r.get('lane') or '?'} {str(r.get('sha', ''))[:9]} {r['file']}: `{r['id']}` [OK]" + (f" Tests: {', '.join(r.get('tests') or [])}" if r.get("tests") else ""))
        return 0
    if a.cmd == "sweep-scratch":
        from fichero_builder import scratch

        journal.STATE = Path(a.state) if a.state else journal.STATE
        return scratch.main(a)
    if a.cmd == "sweep":
        from fichero_builder import landed

        journal.STATE = Path(a.state) if a.state else journal.STATE
        rc, out = landed.sweep_one(a.root, a.worktree)
        print(out)
        return rc
    if a.cmd == "status":
        from fichero_builder import console

        return console.main(a)
    if a.cmd == "mcp":
        from fichero_builder import mcp_server

        return mcp_server.main(a)
    if a.cmd == "review":
        from fichero_builder import review

        journal.STATE = Path(a.state) if a.state else journal.STATE
        if a.action in ("add", "set", "list"):
            from fichero_builder import review_page

            return review_page.main(a)
        if not a.area:
            print(f"REFUSED: review {a.action} needs an area")
            return 1
        return review.main(a)
    if a.cmd == "landed":
        from fichero_builder import landed

        return landed.main(a)
    if a.cmd == "spec":
        try:
            model = models.for_role(models.load(a.root), "spec-writer")
            spec_tool.run(a.issue, a.out, a.root, gh=a.gh)
        except models.Question as e:
            print(f"QUESTION: {e}")
            return 2
        except (RuntimeError, OSError) as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 1
        journal.append("spec", issue=a.issue, out=a.out, model=model.model)
        print(f"wrote {a.out} for the spec-writer ({model.provider}/{model.model}); start it with `builder run --brief {a.out}`")
        return 0
    if a.cmd == "steps":
        try:
            steps.run(a.spec, gh=a.gh, dry_run=a.dry_run)
        except (steps.Refused, OSError, ValueError) as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 1
        return 0
    if a.cmd == "file":
        from fichero_builder import file_tool

        try:
            file_tool.run(milestone=a.milestone, title=a.title, body=Path(a.body_file).read_text(), labels=a.label, gh=a.gh, dry_run=a.dry_run)
        except (steps.Refused, OSError, ValueError) as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 1
        return 0
    if a.cmd == "land":
        from fichero_builder import land_tool

        if problem := land_tool.log_problem(a.log):  # first: every later refusal writes here
            print(f"REFUSED (log): {problem}", file=sys.stderr)
            journal.append("land", head=a.head, refused="log", detail=problem)
            return 1
    if a.cmd in ("check", "land") and not a.repo:
        try:
            a.repo = check_tool.load(a.pinned).engine_repo
        except (ValueError, OSError) as e:  # a bad rules file is a refusal with a row, never a traceback
            print(f"REFUSED (rules file):\n  {e}", file=sys.stderr)
            if a.cmd == "land":
                with open(a.log, "a") as f:
                    f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "refused": "rules", "detail": [str(e)]}) + "\n")
            return 1
        if not a.repo:
            print("REFUSED: no --repo and no [check].engine_repo in the pinned rules", file=sys.stderr)
            return 1
    if a.cmd == "land":  # the green check row is the ladder's result for this head; the verb adds the verdict and the boundary only
        from fichero_builder import land_tool

        if problems := check_tool.rules_problems(a.pinned):  # the rules file first: cheap and fail-closed, before any read of the journal
            print("REFUSED (rules file):\n  " + "\n  ".join(problems), file=sys.stderr)
            land_tool.safe_append(a.log, json.dumps({"at": time.time(), "land": a.head, "refused": "rules", "detail": problems}) + "\n")
            return 1
        head = resolve(a.repo, a.head)
        if problem := land_tool.journal_problem(journal.path()):  # land trusts this file: it must be the caller's own (review 1 N2)
            print(f"REFUSED (journal): {problem}; land reads only the owner's journal", file=sys.stderr)
            return 1
        if not head or not checked(a.repo, a.pinned, head):
            print(f"REFUSED: no green `builder check` row over the land branch..{head[:9] or a.head} in {journal.path()}; run builder check first", file=sys.stderr)
            return 1
        ok, out = land_tool.gate(a.repo, head, a.pinned, a.verdicts, a.log)
        print(out, file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1
    if a.cmd == "check":
        head = resolve(a.repo, a.head)  # before the ladder: a commit made meanwhile never gets the row (review 1 M5)
        if not head:
            print(f"builder check: {a.head!r} is not a commit in {a.repo}", file=sys.stderr)
            return 1
        since = resolve(a.repo, a.since)
        if not since:
            print(f"builder check: {a.since!r} is not a commit in {a.repo}", file=sys.stderr)
            return 1
        try:
            check_tool.ACTIVITY = lambda **kw: journal.append("activity", lane="by hand", **kw)  # console view A sees a check run by hand
            check_tool.GUARD_CACHE[0] = journal.STATE / "guard-cache.json"  # speed 5: a guard's green is reused for the same inputs
            r = check_tool.ladder_over(a.repo, since, head, a.pinned, a.id, maintainer=a.maintainer, approve_weakened=a.approve_weakened, approve_red=a.approve_red,
                                       approve_pinned_new=a.approve_pinned_new, guard_data=tuple(a.guard_data))
        except check_tool.EmptyRange:  # the shared refusal, also `builder work`'s
            print(f"REFUSED: {a.since}..{a.head} is empty: nothing to check", file=sys.stderr)
            return 1
        print(json.dumps(r, indent=1))
        journal.append("check", repo=str(a.repo), since=since, head=head, ok=bool(r.get("ok")), failed=r.get("failed", ""), maintainer=a.maintainer,
                       approve_weakened=a.approve_weakened)
        return 0 if r.get("ok") else 1
    if a.cmd == "run" and not a.model:
        from fichero_builder import models as models_mod

        try:
            a.model = models_mod.for_role(models_mod.load(a.root), "builder").model
        except models_mod.Question as e:
            print(f"builder run refuses: {e}", file=sys.stderr)
            return 1
    if a.kind == "pi":
        from fichero_builder import pi_rpc

        if not a.agent_dir:
            print("builder run refuses: --kind pi needs --agent-dir (an owner-owned dir; the worker's own ~/.pi/agent could set its own prices)", file=sys.stderr)
            return 1
        agent_dir = Path(a.agent_dir)
        if not pi_rpc.priced(agent_dir, a.provider, a.model):
            print(f"builder run refuses: {agent_dir / 'models.json'} has no cost for {a.provider}/{a.model}: unknown price, no start", file=sys.stderr)
            return 1
        scratch = Path(a.scratch or os.environ.get("TMPDIR", "/tmp"))
        procs = pi_rpc.pi_procs(root=a.root, scratch=scratch, provider=a.provider, session_dir=scratch / "pi-sessions" / a.name,
                                agent_dir=agent_dir)
    elif a.kind in cli_worker.KINDS:  # #8216: codex and antigravity, headless in the worktree
        from fichero_builder import jail as jail_mod, profiles, start_tool
        prov = cli_worker.PROVIDER[a.kind]
        scratch = Path(a.scratch or os.environ.get("TMPDIR", "/tmp"))
        procs = cli_worker.cli_procs(root=a.root, provider=prov, model=a.model, cfg=cli_worker.config(a.root), log_dir=scratch / "cli-sessions" / a.name,
                                     trailer=profiles.trailer(a.model, cli_worker.HARNESS[prov], a.root), wall=lambda r: start_tool.refusals(r, jail_mod.load(r)))
    else:
        procs = run_mod.real_procs(Path.home(), a.worktree, a.root, a.pinned)
        if a.host:
            from fichero_builder import check_tool as ct, remote_lane
            import tomllib
            procs = run_mod.remote_procs(ct._ssh, remote_lane.load(tomllib.loads((Path(a.root) / "harness.toml").read_text())), a.host, a.worktree, a.name, a.pinned)
            procs.predict = lambda head: ""
    end = run_mod.run(a.root, a.worktree, a.brief, name=a.name, model=a.model, kind=a.kind, tmux_session=a.session,
                      tick_s=a.tick, procs=procs, handoff=a.handoff, feed=a.feed, seq=a.seq, role=a.role, rules=a.rules,
                      provider=a.provider if a.kind == "pi" else cli_worker.PROVIDER.get(a.kind, "claude-code"), attach=a.attach, outstanding=not a.idle, base_sha=a.base, resume=a.resume)
    return 0 if end in ("done", "done-unsaid", "lane-done", "gone", "parked") else 1  # a clean end is 0; "refused" is the 1


def _done_swift_gate(root: Path, sha: str, repo: Path) -> str | None:
    """#8956: a Swift diff gets `builder swift build` before its DONE is recorded. Returns the refusal text (the compiler errors), or None.
    `repo` is the lane's worktree, which holds `sha`; its diff base is the fetched land branch, as the presubmit's is."""
    import contextlib
    import io
    import subprocess
    land = f"origin/{client.land_branch(root)}"  # a worker's worktree has only the fetched land branch, no local one
    diff = subprocess.run(["git", "-C", str(repo), "diff", "--name-only", f"{land}...{sha}"], capture_output=True, text=True)
    if diff.returncode != 0:
        return f"git diff {land}...{sha} failed, so the Swift gate cannot tell whether this is a Swift diff: {diff.stderr.strip()[-500:]}"
    names = diff.stdout.split()
    if not any(n.endswith(".swift") for n in names):
        return None
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = _swift(argparse.Namespace(what="build", only=[], lane="", root=str(root), state="", wait_min=try_run.WAIT_MAX_MIN))
    return None if rc == 0 else f"the Swift build is red; fix it, then done again:\n{buf.getvalue()[-3000:]}"


def _swift(a) -> int:
    """`builder swift build|test` (#8956): the same request as `builder try --compile` / `--swift-tests`, with the suites named by --only."""
    as_try = argparse.Namespace(tests=[], guards=[], lane=a.lane, root=a.root, compile=a.what == "build", swift_tests=None if a.what == "build" else [f"FicheroTests/{o}" for o in a.only],
                                state=a.state, wait_min=a.wait_min, collect=False)
    return _try(as_try)


def _try(a) -> int:
    """`builder try` (try_run.py): the worker's side. Prints the run's URL and verdict, or FELL BACK and the local run's."""
    import subprocess
    import tomllib
    from fichero_builder import try_run
    root = Path(a.root).resolve()
    wait_min = min(a.wait_min, try_run.WAIT_MAX_MIN)
    asked = [(k, list(v)) for k, v in (("tests", a.tests or None), ("guards", a.guards or None), ("compile", [] if a.compile else None), ("swift-tests", a.swift_tests)) if v is not None]
    refuse = a.collect and asked  # --collect stands alone
    if a.collect and not asked:
        asked = [("collect", [])]
    if refuse or len(asked) != 1:
        print("REFUSED: builder try --tests PATH... | --guards check_x... | --compile | --swift-tests [FicheroTests/Suite...] | --collect (alone)")
        return 2
    kind, args = asked[0]
    lane = a.lane or (root.name[3:] if root.name.startswith("wt-") else "")
    rules = tomllib.loads((root / "harness.toml").read_text()) if (root / "harness.toml").is_file() else {}
    state = Path(a.state or Path(rules.get("jail", {}).get("workroot", "")) / "state")
    if kind != "collect" and (why := try_run.request(root, state, lane, kind, args, client.land_branch(root))):
        print(f"REFUSED: {why}")
        return 2
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    print(f"try {kind} of {head[:9]} {'asked earlier' if kind == 'collect' else 'sent'} for lane {lane}; waiting up to {wait_min:g} min (a try never lands anything)", flush=True)
    res = try_run.wait_result(state, lane, head, wait_min * 60)
    if res is None:
        print(f"STILL RUNNING: try {head[:9]} has no result after {wait_min:g} min; collect it with: builder try --collect")
        return 2
    kind, args = (res.get("kind") or kind), (res.get("args") or args)
    if res.get("fell_back") == "local":
        print(f"FELL BACK: not run on GitHub ({res.get('why')}); running locally in {root}", flush=True)
        with pytest_slots.hold(root, "try tests", pytest_slots.OWNER_WAIT_S) if kind == "tests" else contextlib.nullcontext():  # #8262
            return 0 if try_run.run_local(root, kind, args, sys.executable) == 0 else 1
    print(try_run.report(res, str(try_run.paths(state, lane)[1])))  # the reds themselves: a worker has no gh to open the run
    return 0 if res.get("ok") is True else 1 if res.get("ok") is False else 2


if __name__ == "__main__":
    sys.exit(main())
