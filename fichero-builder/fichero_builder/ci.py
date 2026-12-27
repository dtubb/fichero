"""local.ci.*: hosted CI in the flow. A train pushes its candidate to `train/<id>` on the land remote, GitHub Actions (and Xcode Cloud
when its hours allow) run the whole suites there, and the train reads the check runs of that sha: in `report` mode it records them
beside its local result, in `required` mode it lands only on green. Caps, a fallback to the local runners, one re-run of a red, and
a red judged against the train's base. The nightly gates on the frozen sha the same way; TestFlight can come from Xcode Cloud.
The GitHub repo is public: standard Actions minutes are free, so only Xcode Cloud hours must be capped; the Actions cap is optional."""
from __future__ import annotations

import json
import math
import re
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from fichero_builder import journal

KEYS = {"train", "nightly", "testflight", "required", "wait_min", "start_min", "xcode_workflow", "xcode_cloud_on", "actions_minutes_month",
        "xcode_cloud_hours_month", "macos_multiplier", "testflight_refs", "testflight_wait_min", "local_guards", "remote", "repo", "workflow", "hosted_red_alerts", "hosted_swift", "hosted_python", "max_concurrent", "try_share", "try_wait_s", "try_local_fallback", "hosted_whole", "daily_hosted", "python_shards", "train_macos_jobs"}
HOSTED_DAILY = {"ios-sim": "ios-sim", "tests": "compile"}  # a daily build -> swift.yml's mode
TEST_STEP = re.compile(r"test|pytest|shard|xcodebuild|guard", re.I)  # a job step that runs tests: a failure before one is set-up
INFRA = ("cancelled", "timed_out", "startup_failure", "stale")  # check conclusions that are the runner's, never the code's


@dataclass
class Cfg:
    train: str = "off"  # off | report | required (local.ci.train-candidate-on-a-branch)
    nightly: bool = False  # local.ci.nightly-gate-on-the-frozen-sha
    testflight: str = "local"  # local | xcode-cloud (local.ci.testflight-from-xcode-cloud)
    required: tuple = ("train-gate",)  # the check names a train lands on, by GitHub's check-run name
    wait_min: float = 45.0
    start_min: float = 10.0
    xcode_workflow: str = ""  # the Xcode Cloud workflow; its check runs are named from it
    xcode_cloud_on: tuple = ("nightly", "release")
    actions_minutes_month: float = 0.0  # optional (a public repo's standard minutes are free); 0 = no cap
    xcode_cloud_hours_month: float = 0.0  # required before train or nightly CI runs
    macos_multiplier: float = 10.0
    testflight_refs: str = "testflight/{version}"  # the ref pushed for the Xcode Cloud archive; {version} is the release version
    testflight_wait_min: float = 60.0
    local_guards: tuple = ()  # guards the nightly keeps in its local verify (history or a local tool)
    remote: str = "origin"
    repo: str = ""  # owner/name for the GitHub API; "" = gh's default for the checkout
    workflow: str = "tests.yml"
    hosted_swift: str = "off"  # off | report | rung (swift-shards.yml) | report-yml (swift.yml, the train's own selection: local.train.swift-rung-also-on-github)
    hosted_python: str = "off"  # off | report | rung: the Python test rungs of a check on hosted Linux (local.throughput.python-rungs-on-hosted-linux)
    hosted_whole: str = "off"  # off | report: a train's whole-tests also on hosted Linux, journalled beside the Macs' (hosted_whole.py, #8091) | rung: the first green of GitHub or the Macs answers (#9171)
    python_shards: int = 8  # ci.python-sharded-on-linux: the head legs a hosted whole Python run is dealt to, by test count (1 to 12)
    max_concurrent: int = 20  # GitHub's concurrent-job cap for the account (more on a paid plan): a worker's try waits under it (try_run.py)
    try_share: int = 0  # the most of those jobs the workers' tries hold at once; 0 = tries off
    try_wait_s: float = 600.0  # a try that cannot start on GitHub within this (x6 queued) answers "not run"; with try_local_fallback it falls back to the worker's own tree, saying so
    try_local_fallback: bool = False  # the manager's switch (#8262): a Python try may run in the worker's tree when GitHub cannot
    train_macos_jobs: int = 3  # local.runner.github-is-a-build-slot: a swift.yml run is a free build runner while fewer than this many of its jobs run
    daily_hosted: tuple = ()  # daily builds (names of [check].daily_builds: ios-sim, tests) built by swift.yml on xcode-27, not on the Macs (#8091)


def load(rules: dict) -> Cfg:
    """`[ci]` of the rules; a missing table is off; an unknown key or a bad value refuses."""
    c = rules.get("ci", {})
    if unknown := sorted(set(c) - KEYS):
        raise ValueError(f"harness.toml [ci]: unknown keys {unknown}")
    d = Cfg()
    cfg = Cfg(train=str(c.get("train", d.train)), nightly=bool(c.get("nightly", d.nightly)), testflight=str(c.get("testflight", d.testflight)),
              required=tuple(c.get("required", d.required)), wait_min=float(c.get("wait_min", d.wait_min)), start_min=float(c.get("start_min", d.start_min)),
              xcode_workflow=str(c.get("xcode_workflow", d.xcode_workflow)), xcode_cloud_on=tuple(c.get("xcode_cloud_on", d.xcode_cloud_on)),
              actions_minutes_month=float(c.get("actions_minutes_month", 0)), xcode_cloud_hours_month=float(c.get("xcode_cloud_hours_month", 0)),
              macos_multiplier=float(c.get("macos_multiplier", d.macos_multiplier)), testflight_refs=str(c.get("testflight_refs", d.testflight_refs)),
              testflight_wait_min=float(c.get("testflight_wait_min", d.testflight_wait_min)), local_guards=tuple(c.get("local_guards", ())),
              remote=str(c.get("remote", d.remote)), repo=str(c.get("repo", "")), workflow=str(c.get("workflow", d.workflow)), hosted_swift=str(c.get("hosted_swift", d.hosted_swift)),
              hosted_python=str(c.get("hosted_python", d.hosted_python)), hosted_whole=str(c.get("hosted_whole", d.hosted_whole)),
              python_shards=int(c.get("python_shards", d.python_shards)),
              max_concurrent=int(c.get("max_concurrent", d.max_concurrent)), try_share=int(c.get("try_share", d.try_share)), try_wait_s=float(c.get("try_wait_s", d.try_wait_s)), try_local_fallback=bool(c.get("try_local_fallback", d.try_local_fallback)),
              daily_hosted=tuple(c.get("daily_hosted", ())), train_macos_jobs=int(c.get("train_macos_jobs", d.train_macos_jobs)))
    if cfg.train_macos_jobs < 0:
        raise ValueError("harness.toml [ci].train_macos_jobs is 0 or more")
    if bad := sorted(set(cfg.daily_hosted) - set(HOSTED_DAILY)):
        raise ValueError(f"harness.toml [ci].daily_hosted names daily builds swift.yml cannot build: {bad} (it builds {sorted(HOSTED_DAILY)})")
    if not 0 <= cfg.try_share <= cfg.max_concurrent:
        raise ValueError("harness.toml [ci].try_share is between 0 and [ci].max_concurrent")
    if cfg.hosted_whole not in ("off", "report", "rung"):
        raise ValueError('harness.toml [ci].hosted_whole is "off", "report" or "rung"')
    if not 1 <= cfg.python_shards <= 12:
        raise ValueError("harness.toml [ci].python_shards is 1 to 12")
    if cfg.hosted_python not in ("off", "report", "rung"):
        raise ValueError("harness.toml [ci].hosted_python is off, report or rung")
    if str(c.get("hosted_red_alerts", "each")) not in ("each", "daily"):
        raise ValueError('harness.toml [ci].hosted_red_alerts is "each" or "daily"')
    if cfg.train not in ("off", "report", "required"):
        raise ValueError("harness.toml [ci].train is off, report or required")
    if cfg.hosted_swift not in ("off", "report", "rung", "report-yml"):
        raise ValueError('harness.toml [ci].hosted_swift is "off", "report", "rung" or "report-yml"')
    if cfg.testflight not in ("local", "xcode-cloud"):
        raise ValueError("harness.toml [ci].testflight is local or xcode-cloud")
    return cfg


def xcode_on(cfg: Cfg, where: str) -> bool:
    return bool(cfg.xcode_workflow) and where in cfg.xcode_cloud_on


def required_names(cfg: Cfg, where: str = "train") -> tuple:
    return tuple(cfg.required) + ((cfg.xcode_workflow,) if xcode_on(cfg, where) else ())


# --- caps (local.ci.caps-and-fallback) -----------------------------------------------------------------------------------------

def problems(cfg: Cfg, rows: list[dict], now: float | None = None) -> list[str]:
    """What the rules check refuses: train or nightly CI with no Xcode Cloud hours cap (as a metered provider with no weekly cap is),
    and `required` before seven days of `report` rows earned it."""
    out = []
    for what, on in (("train", cfg.train != "off"), ("nightly", cfg.nightly)):
        if on and cfg.xcode_cloud_hours_month <= 0:
            out.append(f"harness.toml [ci].{what} is on and [ci].xcode_cloud_hours_month is not set: Xcode Cloud hours are capped before CI runs")
    if cfg.train == "required" and (why := required_unearned(cfg, rows, now)):
        out.append(f"harness.toml [ci].train = \"required\" is refused: {why}; run `report` until `builder rung-stats --flow` shows it")
    return out


def required_unearned(cfg: Cfg, rows: list[dict], now: float | None = None) -> str:
    """'' when the last seven days of `report` train rows show CI's 90th percentile under wait_min and at most one train in twenty
    where CI disagreed with the local result; else why not."""
    now = time.time() if now is None else now
    rep = [r for r in rows if r.get("event") == "train" and (r.get("ci") or {}).get("mode") == "report" and _ts(r) >= now - 7 * 86400]
    if not rep or now - min(_ts(r) for r in rep) < 6.5 * 86400:
        return "fewer than seven days of report rows"
    mins = sorted(r["ci"].get("minutes", 0) for r in rep)
    p90 = mins[min(len(mins) - 1, math.ceil(0.9 * len(mins)) - 1)]
    if p90 >= cfg.wait_min:
        return f"CI's 90th percentile is {p90:.0f} min, not under [ci].wait_min = {cfg.wait_min:g}"
    bad = sum(1 for r in rep if r["ci"].get("agreed") is False)
    if bad * 20 > len(rep):
        return f"CI disagreed with the local result on {bad} of {len(rep)} trains (more than one in twenty)"
    return ""


def _ts(r: dict) -> float:
    try:
        return datetime.strptime(r["ts"][:19], "%Y-%m-%dT%H:%M:%S").timestamp()
    except (KeyError, ValueError, TypeError):
        return 0.0


def billed(job: dict, cfg: Cfg) -> float:
    """One job's billed minutes: GitHub rounds each job up to the minute; a macOS job counts `macos_multiplier` times."""
    m = math.ceil(max(0.0, float(job.get("seconds", 0))) / 60)
    return m * (cfg.macos_multiplier if str(job.get("os", "")).startswith("macos") else 1)


def record(jobs: list[dict], sha: str, cfg: Cfg, seen: set | None = None, workflow: str = "") -> None:
    """One `ci` row `job` per completed job the builder started (by id, once): its billed minutes, or an Xcode Cloud build's hours;
    `workflow` (a file name, "" when not known) says whose minutes they are (#8324)."""
    if not jobs:
        return
    have = seen if seen is not None else {r.get("job") for r in journal.read_cached(markers=(b'"event": "ci"',)) if r.get("event") == "ci" and r.get("state") == "job"}
    for j in jobs:
        if j.get("id") in have or j.get("status") != "completed":
            continue
        have.add(j.get("id"))
        xc = j.get("kind") == "xcode"
        journal.append("ci", state="job", job=j.get("id"), sha=sha, name=j.get("name", ""), kind="xcode" if xc else "actions", workflow=workflow,
                       minutes=0 if xc else billed(j, cfg), hours=round(float(j.get("seconds", 0)) / 3600, 3) if xc else 0)


def month(rows: list[dict], now: float | None = None) -> dict:
    """{"actions": billed minutes, "xcode": hours} of this calendar month's `ci` job rows."""
    key = time.strftime("%Y-%m", time.localtime(time.time() if now is None else now))
    got = [r for r in rows if r.get("event") == "ci" and r.get("state") == "job" and str(r.get("ts", ""))[:7] == key]
    return {"actions": sum(float(r.get("minutes", 0)) for r in got), "xcode": sum(float(r.get("hours", 0)) for r in got)}


def busy_jobs(runs: list[dict], jobs_of: Callable[[str], list[dict]]) -> int:
    """#8324: the jobs GitHub is running or holding right now, from the parsed `workflow_runs` of the runs list and `jobs_of(run id)`:
    the not-completed jobs of the not-completed runs, counted from what the API says this moment, never from a tally. A completed run
    is not asked about, whatever list it came in."""
    return sum(1 for r in runs if r.get("status") != "completed" for j in jobs_of(r["id"]) if j.get("status") != "completed")


def _setup_failed(job: dict) -> bool:
    """A failed job whose first failed step comes before the step that runs the tests or guards (checkout, set-up, install)."""
    steps = job.get("steps", [])
    bad = next((i for i, s in enumerate(steps) if s.get("conclusion") == "failure"), None)
    work = next((i for i, s in enumerate(steps) if TEST_STEP.search(s["name"])), None)
    return bad is not None and (work is None or bad < work)


def runner_fault(jobs: list[dict]) -> str:
    """#8324: why a failed run is the runner's, not the code's: a job cancelled, timed out or never started, or every failed job failed
    in set-up (the same test as `_failed`). '' when any job failed in the tests' own step (even beside a timed-out one) or the steps are not known."""
    if any(j.get("conclusion") == "failure" and not _setup_failed(j) for j in jobs):  # a real red in one job is never hidden by an infra job
        return ""
    for j in jobs:
        if j.get("conclusion") in INFRA:
            return f"{j['conclusion']} ({j.get('name', '')})"
    if failed := [j for j in jobs if j.get("conclusion") == "failure"]:  # every failed job failed in set-up: the early return took the rest
        j = failed[0]
        return f"step '{next(s['name'] for s in j['steps'] if s.get('conclusion') == 'failure')}' failed before the tests ran"
    return ""


WORKFLOW_OF_TRY = {"tests": "python-check.yml", "guards": "guards.yml", "compile": "swift.yml", "swift-tests": "swift.yml"}


def by_workflow(rows: list[dict], now: float | None = None) -> dict:
    """#8324 builder status: per workflow file, this calendar month's billed `minutes` of the jobs the builder recorded and the outcomes of
    its tries: {workflow: {minutes, green, red, runner_fault, not_run}}. `runner_fault` = a run that failed before the code was judged."""
    key = time.strftime("%Y-%m", time.localtime(time.time() if now is None else now))
    out: dict = {}
    row = lambda w: out.setdefault(w or "(not named)", {"minutes": 0.0, "green": 0, "red": 0, "runner_fault": 0, "not_run": 0})  # noqa: E731
    for r in rows:
        if str(r.get("ts", ""))[:7] != key:
            continue
        if r.get("event") == "ci" and r.get("state") == "job" and r.get("kind") != "xcode":
            row(r.get("workflow", ""))["minutes"] += float(r.get("minutes", 0))
        elif r.get("event") == "try" and r.get("kind") in WORKFLOW_OF_TRY:
            o = row(WORKFLOW_OF_TRY[r["kind"]])
            o["green" if r.get("ok") is True else "red" if r.get("ok") is False else "runner_fault" if r.get("fault") else "not_run"] += 1
    return out


def daily(cfg: Cfg, alert: Callable[[str], None], now: float | None = None) -> dict:
    """One `ci` row `month` a day with the month's sums, and one alert per cap per month at 80% of it. Returns the sums."""
    now = time.time() if now is None else now
    rows = journal.read()
    used = month(rows, now)
    day, mon = time.strftime("%Y-%m-%d", time.localtime(now)), time.strftime("%Y-%m", time.localtime(now))
    if not any(r.get("event") == "ci" and r.get("state") == "month" and r.get("day") == day for r in rows):
        journal.append("ci", state="month", day=day, actions_minutes=used["actions"], xcode_hours=round(used["xcode"], 2))
    for cap, val, unit in (("actions_minutes_month", used["actions"], "Actions minutes"), ("xcode_cloud_hours_month", used["xcode"], "Xcode Cloud hours")):
        limit = getattr(cfg, cap)
        if limit > 0 and val >= 0.8 * limit and not any(r.get("event") == "ci" and r.get("state") == "eighty" and r.get("cap") == cap and r.get("month") == mon for r in rows):
            journal.append("ci", state="eighty", cap=cap, month=mon, used=val, limit=limit)
            alert(f"hosted CI has used {val:g} of its {limit:g} {unit} this month (80%): at the cap the train runs its whole suites locally")
    return used


def at_cap(cfg: Cfg, now: float | None = None) -> str:
    used = month(journal.read(), now)
    if cfg.actions_minutes_month > 0 and used["actions"] >= cfg.actions_minutes_month:
        return f"at the Actions cap ({used['actions']:g} of {cfg.actions_minutes_month:g} minutes this month)"
    if cfg.xcode_cloud_hours_month > 0 and used["xcode"] >= cfg.xcode_cloud_hours_month:
        return f"at the Xcode Cloud cap ({used['xcode']:.1f} of {cfg.xcode_cloud_hours_month:g} hours this month)"
    return ""


# --- GitHub (the manager's gh, never a worker's) -------------------------------------------------------------------------------

class Down(Exception):
    """The API could not be reached or refused."""


class Hosted:
    """The check runs of a sha and what the builder does to them, through `gh`. `run(argv) -> (rc, stdout)`; tests replace the class."""

    def __init__(self, cfg: Cfg, cwd: str, run: Callable[[list[str]], tuple] | None = None):
        self.cfg, self.cwd = cfg, cwd
        self.run = run or (lambda argv: (lambda r: (r.returncode, r.stdout + (r.stderr if r.returncode else "")))(
            subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=120)))

    def _api(self, path: str) -> dict:
        rc, out = self.run(["gh", "api", f"repos/{self.cfg.repo or '{owner}/{repo}'}/{path}"])
        if rc:
            raise Down(out.strip()[-300:])
        return json.loads(out or "{}")

    def checks(self, sha: str) -> list[dict]:
        """[{name, id, status, conclusion, seconds, kind, os, run_id, job_id}] of the sha's check runs."""
        out = []
        for c in self._api(f"commits/{sha}/check-runs?per_page=100").get("check_runs", []):
            app = (c.get("app") or {}).get("slug", "")
            m = re.search(r"/runs/(\d+)/job/(\d+)", c.get("details_url") or "")
            out.append({"name": c["name"], "id": c["id"], "status": c.get("status", ""), "conclusion": c.get("conclusion") or "",
                        "seconds": _secs(c.get("started_at"), c.get("completed_at")), "kind": "actions" if app == "github-actions" else "xcode",
                        "run_id": m.group(1) if m else "", "job_id": m.group(2) if m else ""})
        return out

    def jobs(self, run_id: str) -> list[dict]:
        """The run's jobs: {id, name, conclusion, os, seconds, steps: [{name, conclusion}]}."""
        return [{"id": j["id"], "name": j["name"], "conclusion": j.get("conclusion") or "", "status": j.get("status", ""),
                 "os": next((lb for lb in j.get("labels", []) if lb.startswith(("macos", "ubuntu"))), ""),
                 "seconds": _secs(j.get("started_at"), j.get("completed_at")), "kind": "actions",
                 "steps": [{"name": s["name"], "conclusion": s.get("conclusion") or ""} for s in j.get("steps", [])]}
                for j in self._api(f"actions/runs/{run_id}/jobs?per_page=100").get("jobs", [])]

    def annotations(self, job_id) -> list[str]:
        """The failure-level annotation messages of a job's check run (GitHub's own words when a runner never started or ran out of disk)."""
        return [n.get("message", "") for n in self._api(f"check-runs/{job_id}/annotations?per_page=100") if n.get("annotation_level") == "failure"]

    def failed_log(self, run_id: str, job_id) -> str:
        rc, out = self.run(["gh", "run", "view", str(run_id), "--job", str(job_id), "--log-failed"])
        return out if rc == 0 else ""

    def rerun_failed(self, run_id: str) -> None:
        rc, out = self.run(["gh", "run", "rerun", str(run_id), "--failed"])
        if rc:
            raise Down(out.strip()[-300:])

    def runs(self, workflow: str) -> list[dict]:
        """The newest dispatched runs of `workflow`: [{id, title, status, conclusion}] (title = the run's run-name)."""
        return [{"id": r["id"], "title": r.get("display_title") or "", "status": r.get("status") or "", "conclusion": r.get("conclusion") or ""}
                for r in self._api(f"actions/workflows/{workflow}/runs?event=workflow_dispatch&per_page=50").get("workflow_runs", [])]

    def dispatch(self, ref: str, inputs: dict | None = None, workflow: str | None = None) -> None:
        rc, out = self.run(["gh", "workflow", "run", workflow or self.cfg.workflow, "--ref", ref, *(a for k, v in (inputs or {}).items() for a in ("-f", f"{k}={v}"))])
        if rc:
            raise Down(out.strip()[-300:])

    def download(self, run_id: str, dest: str) -> str:
        """The run's `result-*` artifacts into `dest`, one folder each; "" or the error."""
        rc, out = self.run(["gh", "run", "download", str(run_id), "-p", "result-*", "-D", dest])
        return "" if rc == 0 else out.strip()[-300:]

    def push(self, sha: str, branch: str) -> str:
        rc, out = self.run(["git", "push", "-q", "--force", self.cfg.remote, f"{sha}:refs/heads/{branch}"])
        return "" if rc == 0 else out.strip()[-300:]

    def delete(self, branch: str) -> str:
        rc, out = self.run(["git", "push", "-q", self.cfg.remote, "--delete", branch])
        return "" if rc == 0 else out.strip()[-300:]


def macos_slot_free(h, cfg: Cfg) -> bool:
    """local.runner.github-is-a-build-slot: fewer than `[ci].train_macos_jobs` jobs of swift.yml's runs are not completed (GitHub is a build runner)."""
    running = sum(1 for r in h.runs("swift.yml") if r["status"] != "completed" for j in h.jobs(r["id"]) if j.get("status") != "completed")
    return running < cfg.train_macos_jobs


def _secs(a, b) -> float:
    try:
        f = "%Y-%m-%dT%H:%M:%SZ"
        return max(0.0, (datetime.strptime(b, f) - datetime.strptime(a, f)).total_seconds())
    except (TypeError, ValueError):
        return 0.0


# --- waiting, re-running and judging (local.ci.train-lands-on-green-checks, local.ci.red-is-retried-once-and-judged-against-base) --

@dataclass
class Verdict:
    ok: bool = False
    checks: list = field(default_factory=list)  # [{name, conclusion, minutes}] of each required check
    cases: list = field(default_factory=list)  # failing cases red on the candidate and green on its base: for the step search
    flaky: list = field(default_factory=list)
    fallback: str = ""  # why CI was not used: the train ran its whole suites locally
    timeout: bool = False
    minutes: float = 0.0


def wait(h: Hosted, sha: str, names: tuple, cfg: Cfg, clock=time.time, sleep=time.sleep, poll_s: float = 30.0, newer: dict | None = None) -> tuple[dict, str]:
    """({name: check} of the newest check per required name once all completed; "" or "not-started" / "timeout"). Down raises.
    `newer` {name: id}: only a check run after that one counts (a re-run makes a new check run; the old one stays completed)."""
    t0 = clock()
    while True:
        got, every = {}, h.checks(sha)
        for c in every:
            if (n := _req(c["name"], names)) and c["id"] > (newer or {}).get(n, -1) and (n not in got or c["id"] > got[n]["id"]):
                got[n] = c
        if got and all(n in got and got[n]["status"] == "completed" for n in names):
            return got, ""
        if not every and clock() - t0 >= cfg.start_min * 60:  # no run of any job started: CI is not there
            return got, "not-started"
        if clock() - t0 >= cfg.wait_min * 60:
            return got, "timeout"
        sleep(poll_s)


def _failed(h: Hosted, check: dict) -> tuple[bool, list[str], list[dict]]:
    """(infra, the failing cases, the run's failed jobs) of a failed check: infra = no runner, a cancel, a timeout, or a set-up step."""
    if check["conclusion"] in INFRA:
        return True, [], []
    jobs = [j for j in h.jobs(check["run_id"]) if j["conclusion"] not in ("success", "skipped", "")] if check.get("run_id") else []
    if any(j["conclusion"] in INFRA for j in jobs):
        return True, [], jobs
    cases, infra = [], bool(jobs)
    for j in jobs:
        if _setup_failed(j):
            continue  # this job failed setting up
        infra = False
        cases += failing(h.failed_log(check["run_id"], j["id"]))
    return infra, sorted(set(cases)), jobs


def judge(h: Hosted, sha: str, base: str, cfg: Cfg, alert: Callable[[str], None], *, where: str = "train", push_base: Callable[[], str] | None = None,
          clock=time.time, sleep=time.sleep) -> Verdict:
    """The required checks of `sha`, sorted before they count: an infrastructure failure is re-run once (twice: not run, one alert,
    a fallback); a test failure is re-run once (green then: a `flaky` row); red twice: judged against `base`'s newest completed run
    of the same check (started once by `push_base` when there is none), and the candidate is red only for cases green there."""
    v = Verdict()
    names = required_names(cfg, where)
    if why := at_cap(cfg, clock()):
        v.fallback = why
        return v
    try:
        got, end = wait(h, sha, names, cfg, clock, sleep)
        if end == "not-started":
            v.fallback = f"no CI run started within [ci].start_min = {cfg.start_min:g} min"
            return v
        if end == "timeout":
            v.timeout, v.checks = True, [_row(c) for c in got.values()]
            return v
        record([j for c in got.values() if c.get("run_id") for j in h.jobs(c["run_id"])] or list(got.values()), sha, cfg)
        reds: dict = {}
        for name, c in got.items():
            if c["conclusion"] == "success":
                continue
            infra, cases, _jobs = _failed(h, c)
            if c.get("run_id"):
                h.rerun_failed(c["run_id"])
            again, end2 = wait(h, sha, (name,), cfg, clock, sleep, newer={name: c["id"]})
            c2 = again.get(name, c) if not end2 else c
            got[name] = c2
            if c2["conclusion"] == "success":
                if cases:
                    v.flaky.append({"check": name, "cases": cases})
                    journal.append("ci", state="flaky", sha=sha, check=name, job=c.get("job_id", ""), cases=cases,
                                   detail=f"{name}: {len(cases)} case(s) red once and green on the re-run: filed, never hidden")
                continue
            infra2, cases2, _ = _failed(h, c2)
            if infra and infra2:
                alert(f"hosted CI check {name} at {sha[:9]} failed on its infrastructure twice: it is not run, never red")
                v.fallback = f"{name} failed on its infrastructure twice"
                return v
            reds[name] = cases2 or cases
        v.checks = [_row(c) for c in got.values()]
        v.minutes = round(sum(c.get("seconds", 0) for c in got.values()) / 60, 1)
        if not reds:
            v.ok = True
            return v
        base_got = _base_checks(h, base, tuple(reds), cfg, push_base, clock, sleep)
        for name, cases in reds.items():
            b = base_got.get(name)
            if b is None:  # the base could not run: the red stands, every case goes to the step search
                v.cases += cases or [f"{name} (no cases named)"]
                continue
            base_cases = set() if b["conclusion"] == "success" else set(_failed(h, b)[1])
            if b["conclusion"] != "success" and not cases:
                continue  # red on the base too, and nothing more is named: the base's
            v.cases += [x for x in cases if x not in base_cases] if cases else [f"{name} (no cases named)"]
        v.ok = not v.cases
        return v
    except Down as e:
        v.fallback = f"the GitHub API could not be reached: {e}"
        return v


def _base_checks(h: Hosted, base: str, names: tuple, cfg: Cfg, push_base, clock, sleep) -> dict:
    have = {}
    for c in h.checks(base):
        if (n := _req(c["name"], names)) and c["status"] == "completed" and (n not in have or c["id"] > have[n]["id"]):
            have[n] = c
    if len(have) == len(names) or push_base is None:
        return have
    if push_base():  # the push failed: what there is
        return have
    got, end = wait(h, base, names, cfg, clock, sleep)
    return {**got, **have} if not end else have


def _req(name: str, names: tuple) -> str:
    """The required name a check run counts for: its own, or an Xcode Cloud workflow's (its check runs are `<workflow> | <action>`)."""
    return name if name in names else next((n for n in names if name.startswith(n + " | ")), "")


def _row(c: dict) -> dict:
    return {"name": c["name"], "conclusion": c.get("conclusion") or c.get("status", ""), "minutes": round(c.get("seconds", 0) / 60, 1)}


# --- the train (local.ci.train-candidate-on-a-branch) --------------------------------------------------------------------------

def branch(tid: str) -> str:
    return f"train/{tid}"


def with_train(cfg: Cfg, h: Hosted | None, tid: str, run: Callable[[Callable[[str], None]], object]):
    """`run(on_candidate)` runs the train; with CI on, `on_candidate(sha)` pushes the candidate to `train/<tid>` before the local rungs
    start, and the branch (and its `-base` one) is deleted when the train ends, however it ends. Returns run's result."""
    if cfg.train == "off" or h is None:
        return run(lambda sha: None)
    pushed: list = []

    def on_candidate(sha: str) -> None:
        if at_cap(cfg):
            return  # at the cap no CI run starts; the train falls back when it reads the checks
        if err := h.push(sha, branch(tid)):
            journal.append("ci", state="push-failed", train=tid, detail=err)
            return
        pushed.append(branch(tid))
        journal.append("ci", state="pushed", train=tid, sha=sha, branch=branch(tid))
    try:
        return run(on_candidate)
    finally:
        for b in (branch(tid), branch(tid) + "-base"):
            if b in pushed or b.endswith("-base"):
                err = h.delete(b)
                if b in pushed:
                    journal.append("ci", state="deleted", train=tid, branch=b, detail=err)


def land_on_checks(res, cfg: Cfg, h: Hosted | None, base: str, alert: Callable[[str], None], run_local: Callable[[str], tuple] | None = None,
                   search: Callable[[object, list], object] | None = None, clock=time.time, sleep=time.sleep):
    """local.ci.train-lands-on-green-checks: the train's Result after its local rungs, with `res.ci` set. `report`: the result stands,
    with each check, its minutes and whether it agreed. `required`: a green local train lands only when every required check is green
    at its candidate; a timeout ends it `timeout`; a fallback runs the whole suites locally (`run_local(candidate)`) and that decides;
    a red goes to `search(res, cases)` (local.train.red-goes-to-its-step), or every step waits again."""
    if cfg.train == "off" or h is None or not res.candidate or res.result not in ("green", "conflict", "red", "unresolved"):
        return res
    local_green = res.result in ("green", "conflict")
    if cfg.train == "report" or not local_green:
        v = judge(h, res.candidate, base, cfg, alert, push_base=lambda: h.push(base, branch(res.id) + "-base"), clock=clock, sleep=sleep)
        res.ci = {"mode": cfg.train, "checks": v.checks, "minutes": v.minutes, "fallback": v.fallback,
                  "agreed": None if v.fallback or v.timeout else v.ok == local_green, "flaky": v.flaky, "swift": swift_compared(h, res)}
        return res
    v = judge(h, res.candidate, base, cfg, alert, push_base=lambda: h.push(base, branch(res.id) + "-base"), clock=clock, sleep=sleep)
    res.ci = {"mode": "required", "checks": v.checks, "minutes": v.minutes, "fallback": v.fallback, "flaky": v.flaky, "cases": v.cases,
              "swift": swift_compared(h, res)}
    if v.fallback:
        journal.append("ci", state="ci-fallback", train=res.id, detail=v.fallback + ": the whole suites run on the local runners")
        ok, out = run_local(res.candidate) if run_local else (True, "")
        if ok:
            return res
        res.ci["local"] = out[-500:]
        v.cases = failing(out) or ["the local whole suites (see the train row)"]
    elif v.timeout:
        res.again, res.landed, res.result = list(res.landed), [], "timeout"
        res.bisect.append(f"stopped: no required check completed within [ci].wait_min = {cfg.wait_min:g} min")
        return res
    elif v.ok:
        return res
    if search is not None:
        return search(res, v.cases)
    res.again, res.landed, res.result = list(res.landed), [], "red"
    res.bisect.append("hosted CI is red on cases green on the base: " + ", ".join(v.cases)[:300])
    alert(f"the merge train {res.id} is red on hosted CI: {', '.join(v.cases)[:200]}; its steps wait again")
    return res


SWIFT_JOB = "Swift build and unit tests"  # tests.yml's job on the hosted macOS image (xcode-27); its steps below are the train's two Swift rungs
SWIFT_STEPS = ("Build (scheme Dev Local, macOS)", "Swift unit tests")


def _verdict(concl: list[str]) -> str:
    return "red" if "failure" in concl or False in concl else "green" if concl and all(c in ("success", True) for c in concl) else "not-run"


def swift_compared(h: Hosted, res) -> dict:
    """local.ci.train-swift-compared-in-report: the candidate's Swift build and tests on the hosted macOS runner beside the train's own
    `build` and `swift-tests` rungs. Each side is green (both ran and passed), red (one failed) or not-run (a step skipped: the image
    has no Xcode 27; the job did not run: the candidate touches no Swift; the API was down). `agreed` only when both ran."""
    hosted, minutes, why = "not-run", 0, ""
    try:
        mine = [c for c in h.checks(res.candidate) if c["name"] == SWIFT_JOB and c["status"] == "completed"]
        if mine and (run := max(mine, key=lambda c: c["id"]).get("run_id")):
            job = next((j for j in h.jobs(run) if j["name"] == SWIFT_JOB), None)
            if job:
                steps = {s["name"]: s["conclusion"] for s in job.get("steps", [])}
                hosted, minutes = _verdict([steps.get(n, "") for n in SWIFT_STEPS]), round(job.get("seconds", 0) / 60, 1)
    except (Down, KeyError, TypeError, ValueError) as e:  # informational only: a bad reply never ends the train
        why = f"the GitHub API could not be reached or answered oddly: {e}"
    train_rows = {r["name"]: r.get("ok") for r in res.rungs if r.get("phase") == "train" and r.get("name") in ("build", "swift-tests")}
    local = "red" if False in train_rows.values() else _verdict([train_rows.get("build"), train_rows.get("swift-tests")])
    return {"hosted": hosted, "local": local, "agreed": None if "not-run" in (hosted, local) else hosted == local, "minutes": minutes,
            **({"why": why} if why else {})}


def failing(out: str) -> list[str]:
    """The failing cases a job log names: pytest's `FAILED|ERROR path::case` summary lines and XCTest's (check_tool.failing_cases)."""
    from fichero_builder import check_tool
    return sorted(set(check_tool.failing_cases(out)) | set(re.findall(r"\b(?:FAILED|ERROR) (\S+::\S+)", out)))


CHECK_NAME = re.compile(r"\bcheck_[a-z0-9_]+\b")  # a guard's name in a finding


def keep_finding(st: dict, back: dict) -> None:
    """local.train.sent-back-keeps-its-finding: what a train said about a step it sent back stays on the step, with the guards it names,
    until the step's head changes or the manager retries it."""
    st["train_finding"] = (back.get("findings") or back.get("why") or "")[-3000:]
    st["train_finding_guards"] = sorted(set(CHECK_NAME.findall(st["train_finding"])))


def same_red_again(st: dict, back: dict) -> list[str]:
    """#8091: the checks and test cases a train named red for this step, when an earlier train named any of them too (else []): a step that
    turns trains red twice on the same failing check or test is parked, not sent into a third. The names are kept on the step."""
    text = back.get("findings") or back.get("why") or ""
    names = sorted(set(CHECK_NAME.findall(text)) | set(failing(text)))
    again = sorted(set(names) & set(st.get("train_red_names") or ()))
    st["train_red_names"] = sorted({*(st.get("train_red_names") or ()), *names})
    return again


def park_if_same_red(lane: dict, st: dict, back: dict, train_id: str, park: Callable, alerts: list) -> bool:
    """#8091: when the train named this step red on a check or test an earlier train named too, the step leaves the train, is parked
    (`park(lane, st, why)`) and one alert is queued in `alerts`; True when it did."""
    if not (again := same_red_again(st, back)):
        return False
    st.pop("train_id", None)
    park(lane, st, f"{st['step']} turned {train_id} red a second time on {', '.join(again)}: parked, not sent into the next train")
    alerts.append((lane["id"], st["step"], st["why"]))
    return True


def local_rungs(cfg: Cfg, names: list[str]) -> list[str]:
    """In `required` mode the whole Python suites (`unit`) are CI's; the train runs them here only on a fallback."""
    return [n for n in names if n != "unit"] if cfg.train == "required" else names


# --- TestFlight from Xcode Cloud (local.ci.testflight-from-xcode-cloud) ----------------------------------------------------------

def testflight(cfg: Cfg, h: Hosted, sha: str, version: str, clock=time.time, sleep=time.sleep, poll_s: float = 60.0) -> tuple[int, str]:
    """The release's `ios` stage with no local archive: push `[ci].testflight_refs` (with {version}) at the frozen sha, which starts
    the Xcode Cloud workflow that archives and uploads, then wait for that workflow's check run at the sha until it completes or
    `testflight_wait_min` passes. (rc, what happened); a failed or late build is rc 1 with its error."""
    if not cfg.xcode_workflow:
        return 1, "[ci].testflight = \"xcode-cloud\" needs [ci].xcode_workflow: the Xcode Cloud workflow that archives and uploads"
    ref = cfg.testflight_refs.format(version=version)
    if err := h.push(sha, ref):
        return 1, f"the ref {ref} was not pushed: {err}"
    t0 = clock()
    while True:
        try:
            mine = [c for c in h.checks(sha) if c["name"].startswith(cfg.xcode_workflow)]
        except Down as e:
            mine, why = [], f"the GitHub API could not be reached: {e}"
        else:
            why = "no Xcode Cloud build has reported yet" if not mine else f"the Xcode Cloud build is {max(mine, key=lambda c: c['id'])['status']}"
        if mine and (c := max(mine, key=lambda c: c["id"]))["status"] == "completed":
            if c["conclusion"] == "success":
                return 0, f"Xcode Cloud archived and uploaded {sha[:9]} to TestFlight ({c['name']}, ref {ref}, {c['seconds'] / 60:.0f} min)"
            return 1, f"the Xcode Cloud TestFlight build failed ({c['name']}: {c['conclusion']}) at {sha[:9]}, ref {ref}"
        if clock() - t0 >= cfg.testflight_wait_min * 60:
            return 1, f"no finished Xcode Cloud TestFlight build within [ci].testflight_wait_min = {cfg.testflight_wait_min:g} min: {why}"
        sleep(poll_s)


# --- the nightly (local.ci.nightly-gate-on-the-frozen-sha) -----------------------------------------------------------------------

def nightly_part(cfg: Cfg, h: Hosted, sha: str, night: str, alert: Callable[[str], None], clock=time.time, sleep=time.sleep) -> tuple[int, str]:
    """At the freeze: the frozen sha pushed as `nightly/<night>` and the tests workflow started on it by dispatch (every tier: a
    dispatch is no train push), and the Xcode Cloud full plan where its workflow starts on nightly branches; then its checks judged as
    a train's are, against the last published night's sha. (rc, report: each check and its minutes). A fallback is rc 0: the local
    verify, which runs beside this, judges the night and the report says CI did not run. A red or missing check is rc 1."""
    b = f"nightly/{night}"
    if err := h.push(sha, b):
        return 0, f"CI did not run: {b} was not pushed ({err}); the local verify judged the night"
    try:
        h.dispatch(b)
    except Down as e:
        return 0, f"CI did not run: the workflow was not started ({e}); the local verify judged the night"
    base = next((r.get("sha", "") for r in reversed(journal.read()) if r.get("event") == "nightly" and r.get("state") == "published"), "")
    v = judge(h, sha, base, cfg, alert, where="nightly", push_base=None, clock=clock, sleep=sleep)
    lines = "; ".join(f"{c['name']} {c['conclusion']} {c['minutes']:g} min" for c in v.checks)
    if v.fallback:
        return 0, f"CI did not run: {v.fallback}; the local verify judged the night"
    if v.timeout:
        return 1, f"hosted CI did not finish within [ci].wait_min = {cfg.wait_min:g} min at {sha[:9]}: {lines or 'no check reported'}"
    if not v.ok:
        return 1, f"hosted CI is red at {sha[:9]} on {', '.join(v.cases)[:300]} ({lines})"
    return 0, f"hosted CI green at {sha[:9]}: {lines}"
