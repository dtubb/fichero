"""`builder try` (#8091, owner-approved 2026-12-18): a worker runs its tests or guards on GitHub's hosted runners, through the loop.

A try never lands anything, and the worker never holds a credential. The worker (`request`) bundles its committed work (origin/<land
branch>..HEAD) into the shared state dir and writes `try-<lane>.req.json`; the loop (`tick`, one thread per lane) fetches the bundle
into `refs/heads/try-<lane>`, refuses it unless the public-boundary check and a gitleaks scan pass (`check_tool.push_blocker`, fail
closed), pushes it to `builder/try-<lane>` (a ref no push trigger names) and dispatches python-check.yml (`--tests`) or guards.yml
(`--guards`) from the pinned land-branch commit: only workflows in ALLOWED, none of which reads a secret or deploys (a test checks).
Its tries hold at most `[ci].try_share` of GitHub's `[ci].max_concurrent` jobs; when the share or the cap stays full for
`[ci].try_wait_s` x QUEUE_X the result says `none` and the worker tries again; only the manager's switch `[ci].try_local_fallback` makes it say
`fell_back: "local"` after `try_wait_s`, and the verb then runs the same tests or guards in the worker's own tree.
The result is `try-<lane>.result.json` beside the request: {ok, state, kind, head, run_url, why, seconds, fell_back}."""
from __future__ import annotations

import json
import math
import re
import subprocess
import threading
import time
from pathlib import Path

from fichero_builder import ci, client

ALLOWED = ("python-check.yml", "guards.yml", "swift.yml")  # the only workflows a try may start: no secrets, no deploy (test_try_run checks each file)
KINDS = ("tests", "guards", "compile", "swift-tests", "swift-core")  # compile / swift-tests: swift.yml on the free xcode-27 runner (owner 12-18, hosted.swift-try)
SWIFT = {"compile": "compile", "swift-tests": "tests", "swift-core": "core"}  # a Swift kind -> swift.yml's mode
PACKAGE_NAME = re.compile(r"^fichero-[a-z0-9][a-z0-9-]*$")  # swift-core: a local package under fichero/ (#8260)
SWIFT_ID = re.compile(r"^FicheroTests(/[A-Za-z_][A-Za-z0-9_]*){0,2}$")
SWIFT_SHARE = 2  # the most of GitHub's 5 macOS jobs the Swift tries hold at once (integration's swift.yml holds at most 2 more)
LANE = re.compile(r"^[A-Za-z0-9][\w.-]{0,63}$")
TEST_PATH = re.compile(r"^fichero-(server|builder)/[\w./-]+$")
GUARD = re.compile(r"^check_\w+$")
POLL_S = 15.0
WAIT_MAX_MIN = 9  # #8256: a worker's shell ends a command at 10 min; `builder try` returns before that and the result is collected with --collect
SWIFT_CAP_MIN = 25  # local.try.always-a-verdict (#8489): a Swift try's wait for its GitHub run; past it the try is a result, never a silence
ENDED = re.compile(r"\bended (cancelled|timed_out)\b")  # a GitHub run that ended without judging the head
RUNNING: dict[str, threading.Thread] = {}  # lane -> its try's thread; one try per lane
INFRA_SWITCH_N, INFRA_WINDOW_S = 3, 3600.0  # #8422: this many infra results within the window send the default Swift dispatch to the builder's runners
INFRA_AT: list[float] = []  # when each recent GitHub infra result came; a GitHub run that ends green or red empties it (ponytail: the window's end is the probe back to GitHub)
LEGS: dict[str, int] = {}  # lane -> the jobs its running try may hold on GitHub (the share counts these)
SWIFT_LANES: set[str] = set()  # lanes whose running try is a Swift one (a macOS job)
_LOCK = threading.Lock()


def paths(state: Path, lane: str) -> tuple[Path, Path, Path]:
    """(request, result, bundle) of `lane` in the shared state dir."""
    return state / f"try-{lane}.req.json", state / f"try-{lane}.result.json", state / f"try-{lane}.bundle"


def legs(kind: str, args: list[str]) -> int:
    """The most jobs the try can hold at once: guards.yml one; python-check.yml its plan job and up to 12 legs of about 600 tests."""
    return 1 if kind in ("guards", *SWIFT) else 1 + min(12, max(1, math.ceil(len(args) / 4)))


def refusal(lane: str, kind: str, args: list[str]) -> str:
    """Why the request may not run, or ''. Every string a worker gives is checked here before git or gh sees it."""
    if not LANE.match(lane or ""):
        return f"not a lane name: {lane!r}"
    if kind not in KINDS:
        return f"a try runs {' or '.join('--' + k for k in KINDS)}, not {kind!r}"
    if kind == "compile" and args:
        return "--compile takes no arguments: it builds the app and its tests (build-for-testing)"
    pat = {"tests": TEST_PATH, "guards": GUARD, "swift-tests": SWIFT_ID, "swift-core": PACKAGE_NAME}.get(kind, GUARD)
    bad = [a for a in args if not pat.match(a) or ".." in a]
    if bad:
        what = {"tests": "test path under fichero-server/ or fichero-builder/", "guards": "guard name (check_*)", "swift-core": "package name (fichero-*)"}.get(kind, "FicheroTests id (FicheroTests/Suite[/test])")
        return f"not a {what}: {bad[:3]}"
    if kind == "tests" and not args:
        return "--tests needs at least one path"
    if kind == "swift-core" and not args:
        return "--swift-core needs at least one package name (fichero-core, fichero-api-client)"
    return ""


# ---- the worker's side (no credential: git in its own tree and two files in the shared state dir) ----------------------------------

def request(worktree: Path, state: Path, lane: str, kind: str, args: list[str], land: str = "") -> str:
    """Bundle the committed work and write the request; '' or why not. Uncommitted changes are not sent (a try runs a commit)."""
    if why := refusal(lane, kind, args):
        return why
    req, res, bundle = paths(state, lane)
    head = subprocess.run(["git", "-C", str(worktree), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["git", "-C", str(worktree), "bundle", "create", str(bundle), f"origin/{land or client.land_branch()}..HEAD"], capture_output=True, text=True)
    if r.returncode or not head:
        return f"could not bundle the worktree's commits: {(r.stderr or '').strip()[-200:]}"
    bundle.chmod(0o644)
    res.unlink(missing_ok=True)
    tmp = req.with_suffix(".tmp")
    tmp.write_text(json.dumps({"lane": lane, "kind": kind, "args": args, "head": head, "asked_at": time.time()}))
    tmp.chmod(0o644)
    tmp.replace(req)
    return ""


def wait_result(state: Path, lane: str, head: str, timeout_s: float, sleep=time.sleep, clock=time.monotonic) -> dict | None:
    """The result of this head's try, or None when none came within `timeout_s`."""
    _req, res, _b = paths(state, lane)
    t0 = clock()
    while clock() - t0 < timeout_s:
        try:
            got = json.loads(res.read_text())
            if got.get("head") == head:
                return got
        except (OSError, ValueError):
            pass
        sleep(POLL_S)
    return None


def run_local(worktree: Path, kind: str, args: list[str], python: str) -> int:
    """The fallback: the same tests or guards in the worker's own tree."""
    if kind == "tests":
        return subprocess.run([python, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args], cwd=str(worktree)).returncode
    return max([subprocess.run([python, f"scripts/{g}.py"], cwd=str(worktree)).returncode for g in args] or [0])


def worker_swift_test(worktree: Path, state: Path, lane: str, suites: list[str], land: str, wait_min: float, local, local_only: bool = False) -> tuple[int, str]:
    """local.worker.swift-on-github (#8426): `builder worker-swift-test` sends the step's Swift suites to swift.yml through the loop (the free
    macOS runner), waits and maps the verdict: (0, green) (1, red with its reds) (2, no verdict). `local()` is the old iMac tester path, run for
    `local_only` (--local), for a suite outside FicheroTests, and when GitHub is unavailable (the request is refused, or the loop answers
    fell-back or `none`)."""
    if not suites or not all(re.match(r"^[\w.+-]+/[\w.+-]+$", x) for x in suites):
        return 2, "REFUSED: --suite Target/Suite (one or more), e.g. --suite FicheroTests/AppSourceTests"
    if local_only or not all(SWIFT_ID.match(x) for x in suites):
        return local()
    if request(worktree, state, lane, "swift-tests", suites, land):
        return local()
    head = subprocess.run(["git", "-C", str(worktree), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    res = wait_result(state, lane, head, wait_min * 60)
    if res is None:
        return 2, f"NO RESULT within {wait_min:g} min: the loop has not answered (--local runs it on the iMac)"
    if res.get("state") == "none" and res.get("infra"):  # #8422: GitHub's fault, not a red: the builder's runner path, said so
        rc, msg = local()
        return rc, f"GitHub infra, rerun on the builder's runner ({res['why']})\n{msg}"
    if res.get("fell_back") or res.get("state") == "none":
        return local()
    msg = report(res, str(paths(state, lane)[1]))
    return (0, f"GREEN on GitHub: {', '.join(suites)}\n{msg}") if res.get("ok") is True else (1 if res.get("ok") is False else 2, msg)


# ---- the loop's side ------------------------------------------------------------------------------------------------------------

def share_free(h, ccfg, lane: str) -> str:
    """'' when the try may dispatch now, else why it waits: GitHub's running jobs plus its legs over `max_concurrent`, or the tries'
    jobs plus its legs over `try_share`."""
    with _LOCK:
        mine, others = LEGS.get(lane, 0), sum(n for k, n in LEGS.items() if k != lane and k in RUNNING)
        swift = sum(1 for k in SWIFT_LANES if k != lane and k in RUNNING)
    if others + mine > ccfg.try_share:
        return f"the tries' share is full: {others} of {ccfg.try_share:g} jobs held by other tries, this one needs {mine}"
    if lane in SWIFT_LANES and swift + 1 > SWIFT_SHARE:
        return f"the Swift tries' share is full: {swift} of {SWIFT_SHARE} macOS jobs held by other tries"
    runs = {r["id"]: r for status in ("in_progress", "queued") for r in h._api(f"actions/runs?status={status}&per_page=100").get("workflow_runs", [])}
    busy = ci.busy_jobs(list(runs.values()), h.jobs)  # live from the API each time; the count is in every refusal below (#8324)
    if busy + mine > ccfg.max_concurrent:
        return f"GitHub's concurrency cap is full: {busy} of {ccfg.max_concurrent:g} jobs running, this try needs {mine}"
    return ""


QUEUE_CAP_S = 55 * 60  # #8262: a queued try answers within this of its ask: before `builder try`'s 60 min --wait-min, whenever the loop picked it up
QUEUE_X = 6  # #8262: with no local fallback a try queues this many times [ci].try_wait_s (at most QUEUE_CAP_S from its ask) before it answers "not run"


def unrun(ccfg, kind: str, why: str) -> dict:
    """The result fields of a try that GitHub did not run. Swift never runs locally; a Python try falls back to the worker's tree only
    when the manager's switch `[ci].try_local_fallback` is on (#8262: the fallback grew the Mac's swap); otherwise it says so and the worker tries again."""
    if kind in SWIFT:
        return dict(state="none", why=f"not run: {why} (a worker never runs xcodebuild itself)")
    if ccfg.try_local_fallback:
        return dict(state="fell-back", fell_back="local", why=f"ran in the worker's tree, not on GitHub: {why}")
    return dict(state="none", why=f"not run on GitHub: {why}; no local fallback ([ci].try_local_fallback is off), run `builder-try` again")


def run_one(repo: str, pin, state: Path, req: dict, h=None, scan=None, clock=time.monotonic, sleep=time.sleep, land: str = "", gate: bool = True, wall=time.time) -> dict:
    """One try, start to result (the result file written; also returned). `pin(base)` is the pinned copy of the land-branch commit the
    head stands on: its harness.toml gives the check settings, its scripts judge; [ci] comes from pin(<the land tip>). Never raises."""
    import tomllib
    from fichero_builder import actions, ci, check_tool, journal, push_gate
    lane, kind, args, t0 = req.get("lane", ""), req.get("kind", ""), list(req.get("args") or []), clock()
    _r, res_path, bundle = paths(state, lane)
    out = {"lane": lane, "kind": kind, "args": args, "head": req.get("head", ""), "ok": None, "state": "refused", "run_url": "", "fell_back": "", "why": ""}
    try:
        if why := refusal(lane, kind, args):
            raise ValueError(why)
        ref = f"refs/heads/try-{lane}"
        g = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True)  # noqa: E731
        if g("fetch", "-q", "--no-tags", "--", str(bundle), f"+HEAD:{ref}").returncode:
            raise ValueError("the try's bundle could not be fetched")
        head = g("rev-parse", "--verify", f"{ref}^{{commit}}").stdout.strip()
        if head != out["head"]:
            raise ValueError(f"the bundle's head {head[:9]} is not the requested {out['head'][:9]}")
        land = land or client.land_branch()
        base = g("merge-base", head, f"origin/{land}").stdout.strip()
        if not base:
            raise ValueError(f"the head {head[:9]} shares no commit with origin/{land}")
        pinned, tip = pin(base), g("rev-parse", "--verify", "-q", f"origin/{land}^{{commit}}").stdout.strip() or base
        # the share and the wait are the loop's settings NOW: the land tip's pinned copy (12-18: a worker based before try_share
        # landed read the base's copy, 0, and was told tries are off); the base's copy still gives the checks that judge
        cfg, ccfg = check_tool.load(Path(pinned)), ci.load(tomllib.loads((Path(pin(tip) if tip != base else pinned) / "harness.toml").read_text()))
        if ccfg.try_share <= 0:
            raise ValueError("tries are off: [ci].try_share is 0")
        tree = check_tool._scratch_tree(repo, head, pinned, cfg, overlay=False)
        try:
            row = scan(tree, base, head) if scan else push_gate.gitleaks_scan(tree, base, head, cfg)
            if blocked := check_tool.push_blocker(tree, pinned, base, head, row):  # fail closed: no clean scan, no push
                raise ValueError(f"not pushed: {blocked}")
        finally:
            check_tool.drop_tree(repo, tree)
        h = h or ci.Hosted(ci.Cfg(wait_min=ccfg.wait_min, start_min=ccfg.start_min, repo=ccfg.repo), repo)
        with _LOCK:
            LEGS[lane] = legs(kind, args)
            if kind in SWIFT:
                SWIFT_LANES.add(lane)
        # hosted.swift-try's order, manager ruling 2026-12-18 on velocity: (b) GitHub's xcode-27 first; (a) a free iMac/Pro gate only while
        # the GitHub share is full or GitHub cannot run it (the iMac's slots are the bottleneck); (c) Xcode Cloud off at 0 hours
        got, gated, infra_why = None, not (kind in SWIFT and gate), ""
        while why := share_free(h, ccfg, lane):
            if not gated:
                gated = True
                got, out["where"] = gate_route(repo, head, pinned, kind, args, cfg)
                if got is not None:
                    break
            if clock() - t0 >= (ccfg.try_wait_s if ccfg.try_local_fallback or kind in SWIFT else min(ccfg.try_wait_s * QUEUE_X, QUEUE_CAP_S - max(0.0, wall() - req.get("asked_at", wall())))):  # #8262: queued on GitHub's capacity, not spilled into the worker's tree
                out.update(unrun(ccfg, kind, f"{why} for {clock() - t0:g} s"))
                return out
            sleep(POLL_S)
        pin = (check_tool._lines(pinned, "rev-parse", "HEAD") or [""])[0]
        if got is not None:
            pass  # a gate built it while GitHub's share was full
        elif kind in SWIFT and (not gated and len([t for t in INFRA_AT if clock() - t < INFRA_WINDOW_S]) >= INFRA_SWITCH_N) and \
                (g := gate_route(repo, head, pinned, kind, args, cfg))[0] is not None:
            got, out["where"] = g  # #8422: GitHub's infra keeps failing: the builder's runners until a GitHub run succeeds
            n = len([t for t in INFRA_AT if clock() - t < INFRA_WINDOW_S])
            journal.append("try-switch", lane=lane, to=out["where"], infra=n, detail=f"{n} GitHub infra results in the last hour: the Swift try goes to {out['where']} (report-only)")
        elif kind in SWIFT:
            got, out["where"] = actions.fetch_swift(repo, head, f"try-{lane}", land, SWIFT[kind], args, SWIFT_CAP_MIN * 60, h=h), "github"
            if got.get("infra"):
                INFRA_AT.append(clock())
            elif got["state"] in ("green", "red"):
                INFRA_AT.clear()
            if got["state"] not in ("green", "red") and not gated and (g := gate_route(repo, head, pinned, kind, args, cfg))[0] is not None:
                infra_why = "GitHub infra, rerun on " + g[1] if got.get("infra") else ""
                got, out["where"] = g  # GitHub could not run it
        elif kind == "tests":
            got = actions.fetch_python(repo, head, f"try-{lane}", pin, base, args, [], ccfg.start_min, ccfg.wait_min, h=h)
        else:
            got = actions.fetch_guards(repo, head, f"try-{lane}", pin, args, ccfg.wait_min * 60, h=h, judge=head)  # local.try.guards-from-branch
        if got.get("run"):
            ci.record(h.jobs(got["run"]), head, ccfg, workflow=ci.WORKFLOW_OF_TRY[kind])
        repo_name = ccfg.repo or "dtubb/fichero"
        out.update(state=got["state"], ok={"green": True, "red": False}.get(got["state"]), why=infra_why or got.get("why", ""),
                   run_url=f"https://github.com/{repo_name}/actions/runs/{got['run']}" if got.get("run") else "")
        if got["state"] not in ("green", "red") and ENDED.search(got.get("why", "")):  # local.try.always-a-verdict: nothing judged the head
            out.update(state="cancelled", infra=True, why=f"{got['why']}: nothing judged this head; run `builder-try` again")
        elif got["state"] not in ("green", "red"):
            out["infra"] = bool(got.get("infra"))
            out.update(unrun(ccfg, kind, got.get("why", "")))
        elif got["state"] == "red" and (fault := ci.runner_fault(h.jobs(got["run"]))):  # #8324: the runner's fault is not a red
            out.update(ok=None, fault=fault, **unrun(ccfg, kind, f"runner fault, not a red: {fault}"))
        elif got["state"] == "red":  # the worker has no gh: the run's URL tells it nothing, so the reds ride in the result
            out["failed"] = got["failed"] if "failed" in got else details(h, got["run"], kind)
            if kind == "guards" and out["failed"] and all("timed out after" in f["tail"] for f in out["failed"]):
                out.update(ok=None, fault="every red guard timed out on the runner", **unrun(ccfg, kind, "runner fault, not a red: every red guard timed out"))
                out.pop("failed")
            elif kind == "guards" and (names := [f["guard"] for f in out["failed"]]):
                at_tip = base_red_guards(repo, tip, pin, names, lane, ccfg, h)
                for f in out["failed"]:
                    f["red_on_integration"] = f["guard"] in at_tip
    except (ValueError, OSError, subprocess.SubprocessError, RuntimeError, KeyError, TypeError, ci.Down) as e:
        out.update(why=str(e)[:300])
    finally:
        with _LOCK:
            LEGS.pop(lane, None)
            SWIFT_LANES.discard(lane)
        out["seconds"] = round(clock() - t0, 1)
        _store(res_path, out)
    return out


def _store(res_path: Path, out: dict) -> None:
    """The result file the worker's wait reads (written whole), and its `try` row."""
    from fichero_builder import journal
    tmp = res_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(out))
    tmp.chmod(0o644)
    tmp.replace(res_path)
    journal.append("try", **{k: v for k, v in out.items()})


def orphans(state: Path) -> list[str]:
    """local.try.always-a-verdict (#8489): a taken request no thread of this loop runs (the loop restarted mid-try) gets a `cancelled`
    result, so the worker's wait and `--collect` end with a verdict; a taken request whose result is written is cleared. The lanes answered."""
    answered = []
    for taken in sorted(Path(state).glob("try-*.req.taken")):
        lane = taken.name[len("try-"):-len(".req.taken")]
        with _LOCK:
            if lane in RUNNING and RUNNING[lane].is_alive():
                continue
        try:
            req = json.loads(taken.read_text())
        except (OSError, ValueError):
            continue
        res_path = paths(state, lane)[1]
        try:
            done = json.loads(res_path.read_text()).get("head") == req.get("head")
        except (OSError, ValueError):
            done = False
        if not done:
            _store(res_path, {"lane": lane, "kind": req.get("kind", ""), "args": req.get("args") or [], "head": req.get("head", ""), "ok": None,
                              "state": "cancelled", "infra": True, "run_url": "", "fell_back": "",
                              "why": "the builder's loop restarted while this try ran: nothing judged this head; run `builder-try` again"})
            answered.append(lane)
        taken.unlink(missing_ok=True)
    return answered


GATE_WAIT_S = 10.0  # a gate slot is free when its locks come within this; else the try goes to GitHub


def gate_route(repo: str, head: str, pinned: str, kind: str, ids: list[str], cfg) -> tuple[dict | None, str]:
    """Route (a) of a Swift try, taken only while GitHub's share is full or GitHub cannot run it: the first gate (`[check].worker_test_remote`, then each of `build_remotes`) whose locks are free within
    GATE_WAIT_S builds the head's tree in its own `worker-tree` / `derived-worker-test` (as `builder worker-swift-test` does), never a
    train's tree. (result as fetch_swift gives it, where) or (None, "") when no gate is free or reachable (an offline Pro is not free)."""
    from dataclasses import replace
    from fichero_builder import check_tool
    hosts = [x for x in dict.fromkeys([cfg.worker_test_remote, *cfg.build_remotes]) if x and x != "local" and not check_tool._host_marked(x.partition(":")[0])]
    if not hosts or not cfg.swift_tests or kind == "swift-core":  # swift-core's Mac fallback is the rung's own (check_tool.swift_core), not a try's
        return None, ""
    base = cfg.swift_tests if "-derivedDataPath" in cfg.swift_tests else (*cfg.swift_tests, "-derivedDataPath", "derived")
    cmd = (*base, "build-for-testing") if kind == "compile" else (*base, *(f"-only-testing:{x}" for x in ids or ["FicheroTests"]), "test")
    for host in hosts:
        tree = check_tool._scratch_tree(repo, head, pinned, cfg, overlay=False)
        try:
            r = check_tool._remote_build(tree, replace(cfg, build_remote=host, build_tree=""), cmd, check_tool.WORKER_TEST, reuse=False,
                                         timeout_s=cfg.build_timeout_s, lock_wait_s=GATE_WAIT_S)
        except TimeoutError:  # this Mac's build lock is held (a train or a check builds): not free
            r = None
        finally:
            check_tool.drop_tree(repo, tree)
        if not r or r.get("lock_busy") or r.get("remote_env_red"):
            continue
        row = (r.get("results") or [{}])[0]
        where = next((w for w in ("imac", "pro") if w in host.split(":")[0].lower()), host.split(":")[0])
        if r["ok"]:
            return {"state": "green"}, where
        try:
            full = Path(row["log"]).read_text(errors="replace") if row.get("log") and Path(row["log"]).is_file() else ""
        except OSError:
            full = ""
        full = full or (row.get("stdout_tail") or "") + "\n" + (row.get("stderr_tail") or "")
        lines = list(dict.fromkeys([*check_tool.failing_cases(full), *(ln.strip() for ln in full.splitlines() if check_tool.ISSUE_LINE.search(ln))]))
        return {"state": "red", "failed": [{"test": x[:300], "error": "", "job": where} for x in lines[:TAIL_LINES]]}, where
    return None, ""


_LOG_PREFIX = re.compile(r"^(?:[^\t]*\t){2}")  # `gh run view --log-failed`: "<job>\t<step>\t<time> <text>"
_STAMP = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ?")
TAIL_LINES = 40


def _clean(log: str) -> list[str]:
    return [_STAMP.sub("", _LOG_PREFIX.sub("", ln)) for ln in log.splitlines()]


_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_ECHO = re.compile(r"^\x1b\[36;1m")  # GitHub's log echoes a step's script lines in cyan: the command, never its output
SWIFT_RED = re.compile(r"^\S+:\d+(?::\d+)?: error: |Test Case '.*' failed|✘ Test .*(?:failed|recorded an issue)|\*\* (?:BUILD|TEST) FAILED")


def swift_reds(lines: list[str]) -> list[str]:
    """A red swift.yml run's compiler errors and failed cases, as written: the `Failing tests:` ids first, then the issue lines of the
    `issues` group swift.yml prints (or, with no group, of the whole log). Never a line GitHub echoes from the step's script (the grep
    command itself) and never an app log line that only mentions an error."""
    from fichero_builder import check_tool
    raw = [_ANSI.sub("", ln) for ln in lines if not _ECHO.match(ln)]
    kept = [ln.strip() for ln in raw]
    if "##[group]issues" in kept:
        start = kept.index("##[group]issues") + 1
        end = next((i for i in range(start, len(kept)) if kept[i] == "##[endgroup]"), len(kept))
        body = kept[start:end]
    else:
        body = kept
    return list(dict.fromkeys([*check_tool.failing_cases("\n".join(raw)), *(ln for ln in body if SWIFT_RED.search(ln))]))


def details(h, run_id, kind: str) -> list[dict]:
    """What a red run says, for a worker with no gh: each red guard with the last TAIL_LINES lines of its own output (guards.yml prints
    `== <name>` before a guard and `GUARD <name> red` after it), or each failing test id with its error line (pytest -rfE)."""
    out: list[dict] = []
    for j in h.jobs(run_id):
        if j.get("conclusion") != "failure":
            continue
        lines = _clean(h.failed_log(run_id, j["id"]))
        if kind == "guards":
            for i, ln in enumerate(lines):
                if m := re.match(r"GUARD (check_\w+) red", ln):
                    start = max((k for k in range(i) if lines[k] == f"== {m.group(1)}"), default=i)
                    out.append({"guard": m.group(1), "tail": "\n".join(lines[start + 1:i][-TAIL_LINES:] or [ln])})
        elif kind in SWIFT:  # xcodebuild: each compiler error and each failed test case, as written
            out += [{"test": h_[:300], "error": "", "job": j.get("name", "")} for h_ in swift_reds(lines)][:TAIL_LINES]
        else:
            for ln in lines:
                if m := re.match(r"(?:FAILED|ERROR) (\S+)(?: - (.*))?$", ln):
                    out.append({"test": m.group(1), "error": (m.group(2) or "")[:300], "job": j.get("name", "")})
    return out


def base_red_guards(repo: str, tip: str, pin: str, names: list[str], lane: str, ccfg, h) -> set[str]:
    """Of `names`, the guards red on the land branch's tip too (one guards.yml run of the tip per tip, cached in try-tip-guards.json);
    empty when the tip's run could not be had (the worker then reads every red as its own)."""
    from fichero_builder import actions, journal
    cache = journal.STATE / "try-tip-guards.json"
    try:
        seen = json.loads(cache.read_text())
    except (OSError, ValueError):
        seen = {}
    have = seen.get(tip, {})
    if missing := [n for n in names if n not in have]:
        got = actions.fetch_guards(repo, tip, f"try-{lane}", pin, missing, ccfg.wait_min * 60, h=h, judge=tip)  # the tip by its own guards, as the try
        if got["state"] not in ("green", "red"):
            return {n for n in names if have.get(n) is False}
        red = {f["guard"] for f in details(h, got["run"], "guards")} if got["state"] == "red" else set()
        have.update({n: n not in red for n in missing})
        seen = {tip: have}  # one tip at a time: the land branch moves on
        cache.write_text(json.dumps(seen))
    return {n for n in names if have.get(n) is False}


OUTPUT_CHARS = 6000  # the one character budget for what a worker is shown of a try or of review findings (output-budget, #8216)
LINE_CHARS = 500  # no line of it is longer than this
HANDOFF_CHARS = 3000  # a HANDOFF.md as a successor or a reopened session reads it (handoff-slim, #8216)
MAX_NAMES = 50  # failing names listed before a count


def bound(text: str, log: str = "", limit: int = OUTPUT_CHARS) -> str:
    """`text` within `limit` characters: each line cut to LINE_CHARS, whole lines kept from the top (ids and first errors come first),
    then one line saying how many were left out and where the full text is (`log`)."""
    lines = [ln if len(ln) <= LINE_CHARS else f"{ln[:LINE_CHARS]} ... [{len(ln)} characters]" for ln in text.splitlines()]
    kept, used = [], 0
    for i, ln in enumerate(lines):
        left = f"[{len(lines) - i} more lines left out; full text: {log or 'not kept'}]"
        if used + len(ln) + 1 + len(left) > limit and (i < len(lines) - 1 or used + len(ln) + 1 > limit):
            return "\n".join([*kept, left])
        kept.append(ln)
        used += len(ln) + 1
    return "\n".join(kept)


def bound_kept(text: str, keep_dir: Path, name: str, limit: int = OUTPUT_CHARS) -> str:
    """`text` as is when it fits the budget; else the bounded text, with the full text written under `keep_dir` and named in it."""
    if len(text) <= limit and all(len(ln) <= LINE_CHARS for ln in text.splitlines()):
        return text
    full = keep_dir / f"{name}.txt"  # one file per name, overwritten each time
    full.write_text(text)
    return bound(text, str(full), limit)


def reopen_text(brief: str, handoff: str, note: str, keep_dir: Path, name: str) -> str:
    """A reopened step's brief: its own text (any earlier handoff note cut), then `note` and the one handoff, bounded. The full text goes
    under one of two names: the one not written yet, else the older; the newer stays for a session that points at it."""
    pick = min((f"{name}-{i}" for i in (0, 1)), key=lambda n: (p := keep_dir / f"{n}.txt").exists() and p.stat().st_mtime_ns)
    return brief.split(note)[0].rstrip("\n") + "\n\n" + note + "\n\n" + bound_kept(handoff, keep_dir, pick, HANDOFF_CHARS)


def report(res: dict, log: str = "") -> str:
    """The worker's printout of a result: the verdict and URL, then each red guard (its tail) or failing test (its error), within
    OUTPUT_CHARS. Past it the failing test ids come first, one per line with no error, and `log` (the full result file) is named."""
    lines = [f"{res.get('state', '?').upper()}: {res.get('run_url') or ''} {res.get('why') or ''}".rstrip()]
    failed = res.get("failed") or []
    for f in failed:
        if "guard" in f:
            also = " (red on integration too: not yours)" if f.get("red_on_integration") else ""
            lines += [f"--- GUARD {f['guard']} red{also}", f.get("tail", "")]
        else:
            lines.append(f"FAILED {f['test']}" + (f" - {f['error']}" if f.get("error") else ""))
    full = "\n".join(lines)
    if len(full) <= OUTPUT_CHARS:
        return full
    ids = [ln for ln in lines if ln.startswith(("FAILED ", "--- GUARD "))]
    ids = [ln.split(" - ", 1)[0] for ln in ids]
    ids = [*ids[:MAX_NAMES], *([f"... and {len(ids) - MAX_NAMES} more failing"] if len(ids) > MAX_NAMES else [])]
    return bound("\n".join([lines[0], *ids, *(ln for ln in lines[1:] if ln not in ids)]), log)


SWIFT_RUNGS = {"build", "build-ios", "swift-core", "test", "ui"}  # a check row's `failed` that is a Swift build or test rung
LIES = "try-lies.json"  # the (head, kind) pairs already alerted


def disagreements(rows):
    """A green Swift try whose head the ladder then failed on a Swift rung (owner 12-18: "that is how we find a route that lies"):
    one entry per (head, kind) with the try's `where`, the check's failed rung and when."""
    tries = {}
    for r in rows:
        if r.get("event") == "try" and r.get("kind") in SWIFT and r.get("state") == "green" and r.get("head"):
            tries[r["head"]] = r
        elif r.get("event") == "check" and r.get("ok") is False and r.get("failed") in SWIFT_RUNGS and (t := tries.get(r.get("head", ""))):
            yield_ = {"head": r["head"], "kind": t["kind"], "where": t.get("where", ""), "rung": r["failed"], "lane": t.get("lane", ""), "ts": r.get("ts", "")}
            tries.pop(r["head"])
            yield yield_


def lies_when_due() -> list[str]:
    """One alert per green Swift try the ladder contradicted on the same sha (never twice for one head and kind)."""
    from fichero_builder import journal, queue
    seen_p = journal.STATE / LIES
    try:
        seen = set(json.loads(seen_p.read_text()))
    except (OSError, ValueError):
        seen = set()
    out = []
    for d in disagreements(journal.read_cached(keep=lambda r: r.get("event") in ("try", "check"), markers=(b'"event": "try"', b'"event": "check"'))):
        if (k := f"{d['head']}:{d['kind']}") in seen:
            continue
        seen.add(k)
        queue.alert(d["lane"] or "-", "try-lies", f"a green Swift try ({d['kind']} on {d['where'] or '?'}) of {d['head'][:9]} was red on the ladder's {d['rung']} rung "
                    "for the same sha: that route may be lying", str(journal.STATE / "journal.jsonl"), ["dismiss"])
        out.append(k)
    if out:
        seen_p.write_text(json.dumps(sorted(seen)))
    return out


def when_due(procs) -> list[str]:
    """The loop's hook: the tries asked in `<[jail].workroot>/state`, for the engine repo of the loop's harness.toml."""
    import tomllib
    from fichero_builder import work
    if not getattr(procs, "workroot", "") or not getattr(procs, "root", ""):
        return []
    rules = tomllib.loads((Path(procs.root) / "harness.toml").read_text())
    lies_when_due()
    return tick(rules["check"]["engine_repo"], lambda base: work.ensure_pinned(procs.root, "", base), Path(procs.workroot) / "state")


def tick(repo: str, pin, state: Path) -> list[str]:
    """Start a thread for each new request whose lane runs no try; the lanes started. A request is taken (renamed) when it starts."""
    started = []
    orphans(state)  # before any new request of the lane is taken under the same name
    for req_path in sorted(Path(state).glob("try-*.req.json")):
        lane = req_path.name[len("try-"):-len(".req.json")]
        with _LOCK:
            if lane in RUNNING and RUNNING[lane].is_alive():
                continue  # one try per lane: the next request waits for this one's result
        try:
            req = json.loads(req_path.read_text())
            taken = req_path.with_suffix(".taken")
            req_path.replace(taken)
        except (OSError, ValueError):
            continue
        req["lane"] = lane  # the file's name, never the body's, says whose try it is
        t = threading.Thread(target=run_one, args=(repo, pin, Path(state), req), name=f"try-{lane}", daemon=True)
        with _LOCK:
            RUNNING[lane] = t
        t.start()
        started.append(lane)
    return started
