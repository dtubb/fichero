"""local.ci.*: hosted CI in the flow; GitHub is a fake (FakeHosted), the clock too."""
from __future__ import annotations

import re
import time

import pytest

from fichero_builder import ci, journal, train


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    return tmp_path


class Clock:
    def __init__(self):
        self.t = time.time()

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def check(name, conclusion="success", cid=1, status="completed", run_id="", seconds=600):
    return {"name": name, "id": cid, "status": status, "conclusion": conclusion, "seconds": seconds, "kind": "actions", "run_id": run_id, "job_id": ""}


class FakeHosted:
    """`plan[sha]`: a list of check lists, one per read; the last repeats. `jobs_of[run_id]`, `logs[(run_id, job)]`."""

    def __init__(self, plan=None, jobs_of=None, logs=None, down=False):
        self.plan, self.jobs_of, self.logs, self.down = plan or {}, jobs_of or {}, logs or {}, down
        self.calls: list = []

    def checks(self, sha):
        self.calls.append(("checks", sha))
        if self.down:
            raise ci.Down("api.github.com: connection refused")
        seq = self.plan.get(sha, [[]])
        return seq.pop(0) if len(seq) > 1 else seq[0]

    def jobs(self, run_id):
        return self.jobs_of.get(run_id, [])

    def failed_log(self, run_id, job_id):
        return self.logs.get((run_id, job_id), "")

    def rerun_failed(self, run_id):
        self.calls.append(("rerun", run_id))

    def push(self, sha, branch):
        self.calls.append(("push", sha, branch))
        return ""

    def delete(self, branch):
        self.calls.append(("delete", branch))
        return ""

    def dispatch(self, ref, inputs=None):
        self.calls.append(("dispatch", ref, inputs))


def green_res(tid="train-1"):
    return train.Result(id=tid, candidate="cand", steps=["a/1", "b/2"], landed=["a/1", "b/2"], result="green")


# --- local.ci.caps-and-fallback ----------------------------------------------------------------------------------------------

def test_ci_with_no_cap_set_is_refused_by_the_rules_check(state):
    from fichero_builder import check_tool
    base = '[land]\nbranch = "integration"\n'
    for table, refused in (('[ci]\ntrain = "report"\n', True), ('[ci]\nnightly = true\n', True),
                           ('[ci]\ntrain = "report"\nxcode_cloud_hours_month = 25\n', False), ("", False)):
        (state / "harness.toml").write_text(base + table)
        hits = [p for p in check_tool.rules_problems(state) if "[ci]" in p]
        assert bool(hits) == refused, (table, hits)
    assert not [p for p in check_tool.rules_problems(state) if "actions_minutes_month" in p], "the Actions cap is optional: the repo is public"


def test_minutes_are_summed_per_month_with_the_macos_multiplier_and_eighty_percent_is_one_alert(state):
    cfg = ci.Cfg(train="report", actions_minutes_month=70, xcode_cloud_hours_month=1.8)
    ci.record([{"id": 1, "name": "engine (1/8)", "status": "completed", "seconds": 541, "os": "ubuntu-latest"},  # 10 min
               {"id": 2, "name": "swift", "status": "completed", "seconds": 300, "os": "macos-26", "queued_s": 42},  # 5 min x 10
               {"id": 3, "name": "Fichero | Test", "status": "completed", "seconds": 5400, "kind": "xcode"}], "sha1", cfg)
    ci.record([{"id": 1, "name": "engine (1/8)", "status": "completed", "seconds": 541}], "sha1", cfg)  # the same job again: once
    old = {"event": "ci", "state": "job", "job": 9, "minutes": 500, "hours": 9, "ts": "2001-01-01T00:00:00"}
    with journal.path().open("a") as f:
        import json
        f.write(json.dumps(old) + "\n")
    assert ci.month(journal.read()) == {"actions": 60, "xcode": 1.5}, "this month only, macOS ten times"
    swift = next(r for r in journal.read() if r.get("job") == 2)
    assert (swift["os"], swift["queued_s"]) == ("macos-26", 42), "the job row carries its runner os and queue wait for the console's GitHub tab"
    said = []
    ci.daily(cfg, said.append)
    ci.daily(cfg, said.append)
    assert len(said) == 2 and "60 of its 70 Actions minutes" in said[0] and "1.5 of its 1.8 Xcode Cloud hours" in said[1], "one alert per cap"
    assert len([r for r in journal.read() if r.get("state") == "month"]) == 1, "one row a day"


@pytest.mark.parametrize("why", ["cap", "down", "not-started"])
def test_at_the_cap_or_with_ci_down_the_train_runs_its_whole_suites_locally_with_a_fallback_row(state, why):
    cfg = ci.Cfg(train="required", xcode_cloud_hours_month=25, actions_minutes_month=10 if why == "cap" else 0)
    if why == "cap":
        ci.record([{"id": 1, "name": "x", "status": "completed", "seconds": 900}], "old", cfg)
    h = FakeHosted(down=why == "down")
    clock, ran = Clock(), []
    res = ci.land_on_checks(green_res(), cfg, h, "base", lambda m: None, run_local=lambda c: ran.append(c) or (True, "ok"), clock=clock, sleep=clock.sleep)
    assert ran == ["cand"], "the whole suites ran on the local runners"
    assert res.result == "green" and res.landed == ["a/1", "b/2"], "it never waits and lands on what it ran"
    (row,) = [r for r in journal.read() if r.get("state") == "ci-fallback"]
    assert {"cap": "Actions cap", "down": "could not be reached", "not-started": "start_min"}[why] in row["detail"]
    assert ci.local_rungs(cfg, ["build", "swift-tests", "unit"]) == ["build", "swift-tests"], "with CI required the whole suites are CI's"
    assert ci.local_rungs(ci.Cfg(train="report"), ["build", "unit"]) == ["build", "unit"]


# --- local.ci.train-candidate-on-a-branch ------------------------------------------------------------------------------------

def _train(order, fail=None):
    def merge(heads):
        order.append("merge")
        return "cand", {}

    def rung(name, cand, only=()):
        order.append(f"rung {name}")
        if fail == "raise":
            raise RuntimeError("the runner fell over")
        return True, "ok"
    return lambda on_candidate: train.run_train([{"key": "a/1", "head": "h1"}], merge=merge, rung=rung, rungs_for=lambda hs: ["build", "unit"],
                                                tid="train-1", on_candidate=on_candidate)


@pytest.mark.parametrize("end", ["green", "raise"])
def test_a_train_pushes_its_candidate_to_a_train_branch_first_and_deletes_it_however_it_ends(state, end):
    h, order = FakeHosted(), []
    h.push = lambda sha, b: order.append(f"push {sha} {b}") or ""
    h.delete = lambda b: order.append(f"delete {b}") or ""
    cfg = ci.Cfg(train="report", xcode_cloud_hours_month=25)
    if end == "raise":
        with pytest.raises(RuntimeError):
            ci.with_train(cfg, h, "train-1", _train(order, "raise"))
    else:
        assert ci.with_train(cfg, h, "train-1", _train(order)).result == "green"
    assert order[:3] == ["merge", "push cand train/train-1", "rung build"], "pushed before any local rung"
    assert "delete train/train-1" in order and order.index("delete train/train-1") > order.index("rung build")
    assert any(r.get("state") == "deleted" for r in journal.read())


def test_with_ci_off_no_branch_is_pushed(state):
    h, order = FakeHosted(), []
    assert ci.with_train(ci.Cfg(), h, "train-1", _train(order)).result == "green"
    assert not [c for c in h.calls if c[0] in ("push", "delete")] and order == ["merge", "rung build", "rung unit"]


def test_the_workflow_runs_on_train_branches_and_train_gate_is_green_when_each_tier_is_green_or_skipped():
    import json
    import os
    import re
    import subprocess
    import sys
    from pathlib import Path
    yaml = pytest.importorskip("yaml")
    wf = yaml.safe_load((Path(__file__).resolve().parents[2] / ".github" / "workflows" / "tests.yml").read_text())
    on = wf.get("on") or wf[True]
    assert "train/**" in on["push"]["branches"]
    assert "github.ref" in wf["concurrency"]["group"], "one run a branch: a newer push cancels the older"
    tiers = [k for k, v in wf["jobs"].items() if v.get("needs") == "changes"]
    assert set(tiers) >= {"engine", "builder", "swift", "contracts"}
    for k in tiers:
        assert "needs.changes.outputs." in wf["jobs"][k]["if"], f"{k} runs only when the diff touches it"
        if k == "swift" and wf["jobs"][k]["continue-on-error"] is True:
            continue  # hosted.swift-job-on-xcode-27: report-only until its first runs are read, so never a train's red yet
        assert "refs/heads/train/" in str(wf["jobs"][k]["continue-on-error"]), f"{k}: a train's red is red"
    gate = wf["jobs"]["train-gate"]
    assert set(gate["needs"]) == set(tiers) and gate["if"] == "always()"
    code = re.search(r'python3 -c "(.*)"', gate["steps"][0]["run"]).group(1)

    def run(results):
        env = {**os.environ, "NEEDS": json.dumps({k: {"result": r} for k, r in results.items()})}
        return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True).returncode
    assert run({"engine": "success", "swift": "skipped", "builder": "success"}) == 0
    assert run({"engine": "success", "swift": "failure"}) == 1
    assert run({"engine": "cancelled"}) == 1, "a tier that did not finish never passes the gate"


# --- local.ci.train-lands-on-green-checks ------------------------------------------------------------------------------------

def test_in_report_mode_the_train_lands_on_its_local_rungs_and_records_each_check_and_its_agreement(state):
    cfg = ci.Cfg(train="report", xcode_cloud_hours_month=25)
    h = FakeHosted({"cand": [[check("train-gate", "failure", seconds=1500)], [check("train-gate", "failure", cid=2, seconds=1500)]], "base": [[check("train-gate", "success", cid=7)]]})
    clock = Clock()
    res = ci.land_on_checks(green_res(), cfg, h, "base", lambda m: None, clock=clock, sleep=clock.sleep)
    assert res.result == "green" and res.landed == ["a/1", "b/2"], "report mode: the local result stands"
    assert res.ci["mode"] == "report" and res.ci["checks"] == [{"name": "train-gate", "conclusion": "failure", "minutes": 25.0}]
    assert res.ci["agreed"] is False, "CI red, the local train green: they disagree"
    h2 = FakeHosted({"cand": [[check("train-gate", "success")]]})
    assert ci.land_on_checks(green_res(), cfg, h2, "base", lambda m: None, clock=clock, sleep=clock.sleep).ci["agreed"] is True


@pytest.mark.parametrize("ci_says", ["red", "missing"])
def test_in_required_mode_a_green_local_train_with_a_red_or_missing_check_does_not_land(state, ci_says):
    cfg = ci.Cfg(train="required", xcode_cloud_hours_month=25)
    cand = [[check("train-gate", "failure")], [check("train-gate", "failure", cid=2)]] if ci_says == "red" else [[check("engine (1/8)", status="in_progress", conclusion="")]]
    h = FakeHosted({"cand": cand, "base": [[check("train-gate", "success", cid=7)]]})
    clock, said = Clock(), []
    res = ci.land_on_checks(green_res(), cfg, h, "base", said.append, clock=clock, sleep=clock.sleep)
    assert res.landed == [] and set(res.again) == {"a/1", "b/2"}
    assert res.result == ("red" if ci_says == "red" else "timeout")
    if ci_says == "missing":
        assert clock() - time.time() >= cfg.wait_min * 60 - 60, "it waited [ci].wait_min, never longer, and the train timed out"
    h3 = FakeHosted({"cand": [[check("train-gate", "success")]]})
    assert ci.land_on_checks(green_res(), cfg, h3, "base", said.append, clock=clock, sleep=clock.sleep).landed == ["a/1", "b/2"]


def test_a_required_ci_timeout_holds_all_landings_of_a_partly_red_train(state):
    cfg = ci.Cfg(train="required", xcode_cloud_hours_month=25)
    res0 = train.Result(id="train-1", candidate="cand", steps=["a/1", "b/2"], landed=["a/1"], back={"b/2": "red"}, result="red")
    h = FakeHosted({"cand": [[check("engine (1/8)", status="in_progress", conclusion="")]], "base": [[check("train-gate", "success", cid=7)]]})
    clock = Clock()
    res = ci.land_on_checks(res0, cfg, h, "base", lambda m: None, clock=clock, sleep=clock.sleep)
    assert res.landed == [] and res.result == "timeout" and "a/1" in res.again, "the timed-out required CI holds the step the local train cleared"


def test_required_is_refused_until_seven_days_of_report_rows_meet_the_time_and_agreement_bars():
    now = time.time()

    def rows(n, days, minutes=20.0, bad=0):
        return [{"event": "train", "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now - days * 86400 * i / max(1, n - 1))),
                 "ci": {"mode": "report", "minutes": minutes, "agreed": i >= bad}} for i in range(n)]
    cfg = ci.Cfg(train="required", xcode_cloud_hours_month=25)
    assert ci.problems(cfg, rows(20, 6.9, bad=1), now) == [], "seven days, under wait_min, one disagreement in twenty"
    assert "seven days" in ci.problems(cfg, rows(20, 3), now)[0]
    assert "90th percentile" in ci.problems(cfg, rows(20, 6.9, minutes=50), now)[0]
    assert "disagreed" in ci.problems(cfg, rows(20, 6.9, bad=2), now)[0]
    assert ci.problems(ci.Cfg(train="report", xcode_cloud_hours_month=25), [], now) == [], "report needs no rows"


# --- local.ci.red-is-retried-once-and-judged-against-base --------------------------------------------------------------------

TEST_JOB = {"id": 11, "name": "engine (3/8)", "conclusion": "failure", "status": "completed", "os": "ubuntu-latest", "seconds": 600, "kind": "actions",
            "steps": [{"name": "Install the engine", "conclusion": "success"}, {"name": "Unit tests", "conclusion": "failure"}]}
LOG = "engine (3/8)\tUnit tests\t2026-11-26T10:00:00Z FAILED tests/unit/test_x.py::test_a - assert 1 == 2\n"


def _judge(plan, jobs=None, logs=None, cfg=None):
    cfg = cfg or ci.Cfg(train="required", xcode_cloud_hours_month=25)
    h = FakeHosted(plan, jobs or {}, logs or {})
    clock, said = Clock(), []
    v = ci.judge(h, "cand", "base", cfg, said.append, push_base=lambda: h.push("base", "train/train-1-base"), clock=clock, sleep=clock.sleep)
    return v, h, said


def test_an_infrastructure_failure_is_rerun_once_and_a_second_one_is_not_run_never_red(state):
    v, h, said = _judge({"cand": [[check("train-gate", "startup_failure", cid=1, run_id="r1")],
                                  [check("train-gate", "startup_failure", cid=2, run_id="r1")]]})
    assert [c for c in h.calls if c[0] == "rerun"] == [("rerun", "r1")], "its failed jobs re-run once"
    assert not v.ok and not v.cases and "infrastructure twice" in v.fallback, "not run: caps-and-fallback decides, never a red"
    assert len(said) == 1
    v2, h2, _ = _judge({"cand": [[check("train-gate", "cancelled", cid=1, run_id="r1")], [check("train-gate", "success", cid=2, run_id="r1")]]})
    assert v2.ok and not v2.flaky, "green on its re-run: nothing to file, a cancel names no case"


def test_a_case_green_on_the_rerun_is_green_with_a_flaky_row(state):
    v, h, _ = _judge({"cand": [[check("train-gate", "failure", cid=1, run_id="r1")], [check("train-gate", "success", cid=2, run_id="r1")]]},
                     {"r1": [TEST_JOB]}, {("r1", 11): LOG})
    assert v.ok and v.flaky == [{"check": "train-gate", "cases": ["tests/unit/test_x.py::test_a"]}]
    (row,) = [r for r in journal.read() if r.get("state") == "flaky"]
    assert row["cases"] == ["tests/unit/test_x.py::test_a"] and row["check"] == "train-gate"


def test_a_case_red_twice_and_red_on_the_base_run_sends_no_step_back(state):
    red = [check("train-gate", "failure", cid=1, run_id="r1")]
    v, h, _ = _judge({"cand": [red, [check("train-gate", "failure", cid=2, run_id="r1")]], "base": [[check("train-gate", "failure", cid=5, run_id="r9")]]},
                     {"r1": [TEST_JOB], "r9": [TEST_JOB]}, {("r1", 11): LOG, ("r9", 11): LOG})
    assert v.ok and not v.cases, "the case is the base's own red"
    assert not [c for c in h.calls if c[0] == "push"], "the base had a completed run: none started"


def test_a_case_red_twice_and_green_on_the_base_goes_to_the_step_search(state):
    plan = {"cand": [[check("train-gate", "failure", cid=1, run_id="r1")], [check("train-gate", "failure", cid=2, run_id="r1")]],
            "base": [[], [check("train-gate", "success", cid=5)]]}
    v, h, _ = _judge(plan, {"r1": [TEST_JOB]}, {("r1", 11): LOG})
    assert not v.ok and v.cases == ["tests/unit/test_x.py::test_a"]
    assert ("push", "base", "train/train-1-base") in h.calls, "no base run: one started once"
    searched = []
    plan2 = {"cand": [[check("train-gate", "failure", cid=1, run_id="r1")], [check("train-gate", "failure", cid=2, run_id="r1")]],
             "base": [[check("train-gate", "success", cid=5)]]}
    h2, clock = FakeHosted(plan2, {"r1": [TEST_JOB]}, {("r1", 11): LOG}), Clock()
    res = ci.land_on_checks(green_res(), ci.Cfg(train="required", xcode_cloud_hours_month=25), h2, "base", lambda m: None,
                            search=lambda r, cases: searched.append(cases) or green_res(), clock=clock, sleep=clock.sleep)
    assert searched == [["tests/unit/test_x.py::test_a"]] and res.result == "green"


def test_a_rerun_that_times_out_is_a_timeout_not_the_first_failure_again(state):
    """#8762: the re-run never completed, so the first failure is not a second red."""
    cfg = ci.Cfg(train="required", xcode_cloud_hours_month=25)
    v, h, _ = _judge({"cand": [[check("train-gate", "failure", cid=1, run_id="r1")], [check("train-gate", None, cid=2, status="in_progress")]]},
                     {"r1": [TEST_JOB]}, {("r1", 11): LOG}, cfg)
    assert v.timeout and not v.ok and not v.cases, "a timeout, never a red the base is asked about"
    assert not [c for c in h.calls if c[0] == "push"], "no base run was started"


def test_two_failures_that_name_no_case_are_not_the_bases_red(state):
    """#8762: red twice with nothing named and red on the base: it cannot be told apart, so the red stands."""
    plan = {"cand": [[check("train-gate", "failure", cid=1, run_id="r1")], [check("train-gate", "failure", cid=2, run_id="r1")]],
            "base": [[check("train-gate", "failure", cid=5, run_id="r9")]]}
    v, _, _ = _judge(plan)
    assert not v.ok and v.cases == ["train-gate (no cases named)"]


def test_the_repos_ci_table_caps_xcode_cloud_at_24_hours_and_leaves_actions_uncapped():
    import tomllib
    from pathlib import Path
    rules = tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text())
    cfg = ci.load(rules)
    assert cfg.xcode_cloud_hours_month == 24 and cfg.actions_minutes_month == 0, "Actions is free on a public repo: no cap"
    assert cfg.train == "off" and cfg.nightly is False
    assert (cfg.max_concurrent, cfg.try_share) == (20, 14), "manager 2026-12-21 OWNER more on GitHub: 125 tries waited 10 min on a full share of 8, so the tries hold at most 14 of GitHub's 20 jobs (was 8; 4 before 2026-12-19)"
    assert cfg.hosted_python == "rung", "#8091: a check's Python rung on hosted Linux (9 of 9 agreed in report mode); a red is the Mac's"
    assert ci.problems(ci.Cfg(train="report", xcode_cloud_hours_month=cfg.xcode_cloud_hours_month), []) == []


# --- local.speed.guards-may-come-from-actions --------------------------------------------------------------------------------

def _guards_wf() -> str:
    from pathlib import Path
    return (Path(__file__).resolve().parents[2] / ".github" / "workflows" / "guards.yml").read_text()


def _between(text: str, start: str, end: str) -> str:
    """The dedented lines of the workflow between the line holding `start` and the line holding `end`."""
    import textwrap
    return textwrap.dedent(text.split(start, 1)[1].split("\n", 1)[1].split(end, 1)[0].rsplit("\n", 1)[0])


def _git(cwd, *a):
    import subprocess
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, check=True).stdout.strip()


def test_a_batch_that_edits_a_guard_is_judged_by_the_pinned_one(tmp_path):
    """The workflow's own overlay and driver, run here: the batch rewrote check_a to pass and check_paths to drop scripts/; the pinned
    copy's check_a runs, red, and the driver names it."""
    import os
    import subprocess
    import sys
    r = tmp_path / "r"
    (r / "scripts").mkdir(parents=True)
    _git(tmp_path, "init", "-q", str(r))
    (r / "harness.toml").write_text('[check]\ncheck_paths = ["scripts/", "harness.toml"]\npython_path = []\nguard_timeout_s = 30\nbase_path_env = "FB"\n')
    (r / "scripts" / "check_a.py").write_text("import sys\nprint('pinned check_a: red')\nsys.exit(1)\n")
    (r / "scripts" / "check_b.py").write_text("import os\nassert os.environ['FB']\nprint('b ok')\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "pinned")
    pinned = _git(r, "rev-parse", "HEAD")
    (r / "scripts" / "check_a.py").write_text("print('the batch says green')\n")
    (r / "harness.toml").write_text('[check]\ncheck_paths = ["harness.toml"]\n')
    (r / "code.py").write_text("x = 1\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "batch")
    head = _git(r, "rev-parse", "HEAD")
    wf = _guards_wf()
    # the runner's python3 has tomllib (3.12 on ubuntu-latest); a check machine's /usr/bin/python3 may be 3.9: use this one
    env = {**os.environ, "HEAD_SHA": head, "PINNED_SHA": pinned, "GUARDS": "check_a check_b",
           "PATH": os.path.dirname(sys.executable) + os.pathsep + os.environ.get("PATH", "")}
    subprocess.run(["bash", "-euo", "pipefail", "-c", _between(wf, "# overlay: from here", "# overlay: to here")], cwd=r, env=env, check=True, capture_output=True)
    assert (r / "scripts" / "check_a.py").read_text().startswith("import sys"), "the pinned guard is in the tree, not the batch's"
    assert (r / "code.py").exists(), "the rest of the tree is the batch head"
    driver = _between(wf, "<<'DRIVER'", "DRIVER")
    out = subprocess.run([sys.executable, "-c", driver], cwd=r, env=env, capture_output=True, text=True)
    assert out.returncode == 1 and "GUARD check_a red" in out.stdout and "GUARD check_b green" in out.stdout, out.stdout + out.stderr
    env["GUARDS"] = "check_b ../x"
    bad = subprocess.run([sys.executable, "-c", driver], cwd=r, env=env, capture_output=True, text=True)
    assert bad.returncode == 1 and "not a guard name" in bad.stdout + bad.stderr, "a name that is not a guard is refused, never run"
    env["GUARDS"] = "check_zz"
    missing = subprocess.run([sys.executable, "-c", driver], cwd=r, env=env, capture_output=True, text=True)
    assert missing.returncode == 1 and "GUARD check_zz red" in missing.stdout, "a guard the tree lacks is red, never skipped"


def test_the_guards_workflow_needs_no_secret_and_runs_only_when_dispatched():
    wf = _guards_wf()
    on = wf.split("\non:\n", 1)[1].split("\n\n", 1)[0]
    assert "workflow_dispatch:" in on and "push:" not in on and "pull_request" not in on, "only the loop's dispatch starts it: fork-safe"
    assert "secrets." not in wf and "permissions:\n  contents: read" in wf
    assert "persist-credentials: false" in wf, "no token is left in the checkout the batch's code runs in"
    assert "enable-cache: false" in wf and "actions/cache" not in wf, "the batch's code runs here: nothing it writes is saved in the land branch's cache"
    assert "run-name: guards ${{ inputs.key }}" in wf
    assert "${{ inputs." not in wf.split("steps:", 1)[1], "inputs reach the scripts as environment variables, never spliced into a shell line"


class GuardsHosted(FakeHosted):
    """Dispatched runs of guards.yml: `seq` is a list of run lists, one per read (the last repeats)."""

    def __init__(self, seq, jobs_of=None):
        super().__init__(jobs_of=jobs_of)
        self.seq, self.dispatched = seq, []

    def dispatch(self, ref, inputs=None, workflow=None):
        self.dispatched.append((workflow, ref, inputs))

    def runs(self, workflow):
        self.calls.append(("runs", workflow))
        return self.seq.pop(0) if len(self.seq) > 1 else self.seq[0]


def _run(key, conclusion, rid=9):
    return {"id": rid, "title": f"guards {key}", "status": "completed", "conclusion": conclusion}


def test_the_hosted_run_is_dispatched_from_the_guards_ref_at_the_pinned_sha_with_the_ladders_guards(state, monkeypatch):
    from fichero_builder import actions
    monkeypatch.setattr(actions, "POLL_S", 0)
    head, pin = "a" * 40, "b" * 40
    key = actions.guards_key(head, pin, ["check_y", "check_x"])
    assert key == actions.guards_key(head, pin, ["check_x", "check_y"]) != actions.guards_key(head, pin, ["check_x"])
    h = GuardsHosted([[_run("other", "failure", 8)], [_run("other", "failure", 8), _run(key, "success")]])
    got = actions.fetch_guards(".", head, "lane-x", pin, ["check_y", "check_x"], 30, h=h)
    assert got["state"] == "green" and got["run"] == 9
    assert h.calls[:2] == [("push", head, "builder/lane-x"), ("push", pin, "builder/guards")], \
        "the head is on origin (on a ref no push trigger names) before the run checks it out, and the guards ref is the pinned commit"
    assert h.dispatched == [("guards.yml", "builder/guards", {"head": head, "pinned": pin, "guards": "check_x check_y", "key": key})], \
        "the workflow comes from the guards ref: never the batch's copy, never the land branch's cache scope"
    red = GuardsHosted([[_run(key, "failure")]])
    assert actions.fetch_guards(".", head, "lane-x", pin, ["check_x", "check_y"], 30, h=red)["state"] == "red"
    cancelled = GuardsHosted([[_run(key, "cancelled")]])
    assert actions.fetch_guards(".", head, "lane-x", pin, ["check_x", "check_y"], 30, h=cancelled)["state"] == "none"


def test_no_other_workflow_runs_on_the_guards_ref():
    """The batch's code runs in guards.yml and can write Actions caches in its ref's scope: no workflow that restores caches may run
    on that ref, so every push trigger names its branches and none matches it. #8091: nor on the ref the head is pushed to, so a
    check's hosted guards never start tests.yml's whole suite (a push to lane-* does)."""
    import fnmatch
    from pathlib import Path
    from fichero_builder import actions
    wfs = [p for p in (Path(__file__).resolve().parents[2] / ".github" / "workflows").glob("*.y*ml") if p.name != actions.GUARDS_WORKFLOW]
    assert wfs
    for p in wfs:
        on = p.read_text().split("\non:\n", 1)[1]
        on = on[:next((m.start() for m in re.finditer(r"^\S", on, re.M)), len(on))]
        if "\n  push:" not in "\n" + on:
            continue
        push = on.split("  push:\n", 1)[1]
        push = push[:next((m.start() for m in re.finditer(r"^  \S", push, re.M)), len(push))]
        m = re.search(r"^    branches:\s*\[([^\]]*)\]", push, re.M)
        assert m, f"{p.name}: a push trigger with no branch list runs on {actions.GUARDS_REF}"
        pats = [x.strip().strip("'\"") for x in m.group(1).split(",")]
        for ref in (actions.GUARDS_REF, actions.HEAD_PREFIX + "lane-x"):
            assert not [x for x in pats if fnmatch.fnmatch(ref, x)], f"{p.name} runs on {ref}"


def test_a_late_or_missing_hosted_guards_run_is_no_verdict(state, monkeypatch):
    from fichero_builder import actions
    monkeypatch.setattr(actions, "POLL_S", 0)
    t = iter(range(0, 10_000, 10))
    monkeypatch.setattr(actions.time, "monotonic", lambda: next(t))
    h = GuardsHosted([[_run("someone-else", "success")]])
    got = actions.fetch_guards(".", "a" * 40, "lane-x", "b" * 40, ["check_x"], 30, h=h)
    assert got["state"] == "none" and "30" in got["why"]
    assert actions.fetch_guards(".", "a" * 40, "", "b" * 40, ["check_x"], 30, h=GuardsHosted([[]]))["state"] == "none", "no lane branch"


def _guard_tree(tmp_path):
    t = tmp_path / "tree"
    (t / "scripts").mkdir(parents=True)
    (t / "scripts" / "check_py.py").write_text("print('ok')\n")
    (t / "scripts" / "check_lint.py").write_text("import subprocess\nsubprocess.run(['swiftlint'])\n")
    (t / "scripts" / "check_other.py").write_text("print('ok')\n")
    return t


@pytest.mark.parametrize("hosted", ["green", "red", "none"])
def test_hosted_guards_supply_the_rung_and_a_red_or_late_run_runs_the_local_rung(state, tmp_path, monkeypatch, hosted):
    from fichero_builder import actions, check_tool
    tree = _guard_tree(tmp_path)
    cfg = check_tool.Config(actions=("guards",), guard_glob="scripts/check_*.py", min_guards=3)
    asked, ran = [], []
    monkeypatch.setattr(check_tool, "push_blocker", lambda *a, **k: "")
    monkeypatch.setattr(actions, "lane_branch", lambda root, lane, head: f"lane-{lane}")

    def fetch(root, head, branch, pin, names, timeout_s, h=None):
        asked.append(names)
        return {"state": hosted, "run": 9, "why": "no run in 1500 s"}
    monkeypatch.setattr(actions, "fetch_guards", fetch)

    def local(c):
        ran.append(c)
        return {"ok": True, "reason": "", "results": [{"name": "check_lint", "ok": True}]}
    r = check_tool.guards_from_actions(tmp_path, "h" * 40, "p" * 40, cfg, tree, None, local, lambda: {}, "x")
    assert asked == [["check_other", "check_py"]], "a guard that names swiftlint or the Xcode tools never goes to the Linux runner"
    assert len(ran) == 1
    if hosted == "green":
        assert ran[0].guard_skip >= {"check_other", "check_py"} and ran[0].min_guards == 0, "only the Mac-only guards run here"
        assert r["ok"] and {x["name"] for x in r["results"]} == {"check_other", "check_py", "check_lint"} and r["actions_run"] == 9
    else:
        assert ran[0] is cfg, "a red hosted run is judged by the whole local rung (a hosted red counts only when red here); a late one too"
        assert [x["rung"] for x in journal.read() if x.get("state") == "actions-local"] == ["guards"]


_GITLEAKS_FINDING = {"scanner": "gitleaks", "rule": "generic-api-key", "severity": "secret", "where": "src/x.py:3", "red": True, "detail": "REDACTED"}


@pytest.mark.parametrize("gitleaks,pushed", [("clean", True), ("finding", False), ("missing", False), ("no-json", False), ("timed-out", False),
                                             ("lock-busy", False), ("unreachable", False)])
def test_with_the_scanners_owed_a_gitleaks_only_scan_gates_the_hosted_guards_push(state, tmp_path, monkeypatch, gitleaks, pushed):
    """#8091: [train].security_perf owes the scanners to the train, so the check's security row never shows gitleaks and no head was
    ever pushed. The push gate now runs gitleaks alone over since..head on the runner; only a clean scan pushes. Anything else (a
    finding, gitleaks missing or writing no report, a timeout, a busy lock, no runner) pushes nothing and the rung runs on the Macs."""
    import json
    from fichero_builder import actions, check_tool, push_gate
    monkeypatch.setattr(check_tool, "SCANS_OWED", check_tool._PerThread(True))
    monkeypatch.setattr(check_tool, "security_lints", lambda *a, **k: [])
    monkeypatch.setattr(check_tool, "_rung_alert", lambda *a, **k: None)
    monkeypatch.setattr(actions, "lane_branch", lambda root, lane, head: f"lane-{lane}")
    tree, pinned = _guard_tree(tmp_path), tmp_path / "pinned"
    pinned.mkdir()
    (pinned / "harness.toml").write_text("[land]\nboundary = []\n")
    cfg = check_tool.Config(actions=("guards",), guard_glob="scripts/check_*.py", min_guards=3, build_remote="imac:~/g", build_lock="~/b.lock",
                            security={"enforce": True, "dirs": ["src"], "pins": {"gitleaks": "8.30.1"}})
    since, head = "s" * 40, "h" * 40
    scripts = []

    preps = []
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t: preps.append((host, script)))

    def remote(root, c, cmd=(), name="build", reuse=True, timeout_s=None, lock_wait_s=None):
        scripts.append(cmd[-1])
        assert lock_wait_s == push_gate.PUSH_SCAN_LOCK_S
        assert c.build_remote == "imac:~/g/push-scan" and c.build_lock == "~/b.lock.push-scan", (
            "its own gate dir and build lock: never behind a Swift build, never the security rung's scan ref or tree")
        assert "ln -sfn ../venv ~/g/push-scan/venv" in preps[-1][1] and "objects/info/alternates" in preps[-1][1]
        if gitleaks == "lock-busy":
            raise TimeoutError("held by a build")
        if gitleaks == "unreachable":
            return None
        res = {"rows": [_GITLEAKS_FINDING] if gitleaks == "finding" else [], "table": "none",
               "refused": {"missing": ["REFUSED: gitleaks is not installed on the runner"], "no-json": ["REFUSED: gitleaks wrote no JSON"]}.get(gitleaks, [])}
        out = {"ok": True, "exit_code": 0, "stdout_tail": "SECURITY-RESULT " + json.dumps(res), "stderr_tail": "", "timed_out": gitleaks == "timed-out", "seconds": 1500}
        return {"ok": True, "skipped": False, "results": [out]}
    monkeypatch.setattr(check_tool, "_remote_build", remote)
    sent, ran = [], []
    monkeypatch.setattr(actions, "fetch_guards", lambda root, h, branch, pin, names, timeout_s, hh=None: (sent.append(names), {"state": "green", "run": 7})[1])
    local = lambda c: (ran.append(c), {"ok": True, "reason": "", "results": []})[1]  # noqa: E731
    row = check_tool.security(tree, since, head, ["src/x.py"], cfg)
    assert "owed to the train" in row["stdout_tail"] and row.get("gitleaks_clean") is not True, "the owed row alone never lets a push through"
    seen = {}
    gate = lambda: push_gate.gate(seen, tree, since, head, cfg, lambda: row)  # noqa: E731 - the ladder's gate_scan
    r = check_tool.guards_from_actions(tmp_path, head, "p" * 40, cfg, tree, None, local, gate, "x", since=since, pinned=pinned)
    assert gitleaks == "lock-busy" or ("--only gitleaks" in scripts[0] and f"--since {since}" in scripts[0] and f"--head {head}" in scripts[0])
    assert bool(sent) is pushed and r["ok"]
    if pushed:
        assert sent == [["check_other", "check_py"]] and r["actions_run"] == 7
    else:
        assert ran == [cfg], "nothing was pushed: the whole rung ran on the Macs"
        why = [x["reason"] for x in journal.read() if x.get("state") == "actions-local"]
        assert len(why) == 1 and why[0].startswith("not pushed: ") and "gitleaks" in why[0], why


def test_the_push_scan_leaves_a_clean_security_row_alone_and_runs_nothing_when_the_scanners_are_not_owed(state, monkeypatch):
    from fichero_builder import check_tool, push_gate
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: pytest.fail("no second scan"))
    cfg = check_tool.Config(build_remote="imac:~/g", security={"dirs": ["src"], "pins": {"gitleaks": "8.30.1"}})
    clean = {"ok": True, "gitleaks_clean": True}
    monkeypatch.setattr(check_tool, "SCANS_OWED", check_tool._PerThread(True))
    assert push_gate.push_scan(".", "s", "h", cfg, clean) is clean
    monkeypatch.setattr(check_tool, "SCANS_OWED", check_tool._PerThread(False))
    skipped = {"ok": True, "skipped": True}
    assert push_gate.push_scan(".", "s", "h", cfg, skipped) is skipped, "not owed: the security row is the gate, as before"
    assert push_gate.push_scan(".", "s", "h", check_tool.Config(), None) is None


def test_security_scan_run_only_gitleaks_refuses_a_missing_or_silent_gitleaks_and_reports_a_finding(tmp_path):
    """The runner side of the push gate: `--only gitleaks` runs gitleaks alone, and a gitleaks that is missing or writes no report is
    REFUSED (never a clean scan); bandit and semgrep neither run nor refuse."""
    import json
    import subprocess
    import sys
    from pathlib import Path
    script = Path(__file__).resolve().parents[2] / "scripts" / "security_scan_run.py"
    pins = json.dumps({"bandit": "1.9.4", "semgrep": "1.185.0", "gitleaks": "8.30.1"})

    def scan(gitleaks_body: str | None) -> dict:
        bin_ = tmp_path / f"bin-{len(list(tmp_path.iterdir()))}"
        bin_.mkdir()
        for tool in ("bandit", "semgrep"):  # present: a run of either would leave this mark
            (bin_ / tool).write_text(f"#!/bin/sh\ntouch {tmp_path}/ran-{tool}\necho 9.9.9\n")
            (bin_ / tool).chmod(0o755)
        if gitleaks_body is not None:
            (bin_ / "gitleaks").write_text("#!/bin/sh\n[ \"$1\" = version ] && { echo 8.30.1; exit 0; }\n" + gitleaks_body)
            (bin_ / "gitleaks").chmod(0o755)
        p = subprocess.run([sys.executable, str(script), "--since", "HEAD~1", "--head", "HEAD", "--pins", pins, "--only", "gitleaks"],
                           capture_output=True, text=True, env={"PATH": f"{bin_}:/usr/bin:/bin"}, timeout=120)
        line = [x for x in p.stdout.splitlines() if x.startswith("SECURITY-RESULT ")]
        assert p.returncode == 0 and line, p.stderr
        return json.loads(line[-1].split(" ", 1)[1])
    report = 'for a in "$@"; do case "$a" in --report-path) n=1;; *) [ -n "$n" ] && { out="$a"; n=; };; esac; done\n'
    assert scan(None)["refused"] == ["REFUSED: gitleaks is not installed on the runner"]
    assert scan("exit 0\n")["refused"] == ["REFUSED: gitleaks wrote no JSON"]
    assert scan(report + "echo '[]' > \"$out\"\n") == {"rows": [], "refused": [], "table": "none", "total": 0}
    found = scan(report + 'echo \'[{"RuleID": "generic-api-key", "File": "src/x.py", "StartLine": 3, "Fingerprint": "f"}]\' > "$out"\n')
    assert [(x["scanner"], x["red"]) for x in found["rows"]] == [("gitleaks", True)] and not found["refused"]
    assert not list(tmp_path.glob("ran-*")), "bandit and semgrep never run under --only gitleaks"


def test_the_repos_check_table_sends_the_guards_rung_to_actions_beside_unit():
    """#8091: the committed rules send the portable guards to guards.yml (the iMac is the bottleneck); a hung hosted job ends within
    the builder's wait, so a late run is the local rung's fallback, never a ladder held past actions_timeout_s by the job itself."""
    import tomllib
    from pathlib import Path
    from fichero_builder import check_tool
    root = Path(__file__).resolve().parents[2]
    cfg = check_tool.load(root)
    assert "guards" in cfg.actions and "unit" in cfg.actions, cfg.actions
    assert cfg.guard_glob and cfg.min_guards > 0, "the hosted guards are found by the same glob and floor as the local rung"
    minutes = pytest.importorskip("yaml").safe_load(_guards_wf())["jobs"]["guards"]["timeout-minutes"]
    assert minutes * 60 <= cfg.actions_timeout_s, (minutes, cfg.actions_timeout_s)
    assert tomllib.loads((root / "harness.toml").read_text())["check"]["actions"] == list(cfg.actions)


def test_guards_not_listed_in_actions_or_too_few_found_run_locally_with_nothing_sent(state, tmp_path, monkeypatch):
    from fichero_builder import actions, check_tool
    tree = _guard_tree(tmp_path)
    monkeypatch.setattr(actions, "fetch_guards", lambda *a, **k: pytest.fail("nothing is sent"))
    ran = []
    local = lambda c: (ran.append(c), {"ok": True, "results": []})[1]  # noqa: E731
    for cfg in (check_tool.Config(guard_glob="scripts/check_*.py"), check_tool.Config(actions=("guards",), guard_glob="scripts/check_*.py", min_guards=9)):
        check_tool.guards_from_actions(tmp_path, "h" * 40, "p" * 40, cfg, tree, None, local, lambda: {}, "x")
    assert len(ran) == 2 and ran[1].min_guards == 9, "too few guards is the local rung's blind red, never a hosted green"


# --- local.ci.train-swift-compared-in-report ---------------------------------------------------------------------------------

def _swift_job(build="success", tests="success", seconds=1800):
    return {"id": 51, "name": "Swift build and unit tests", "conclusion": "success", "seconds": seconds,
            "steps": [{"name": "Select Xcode", "conclusion": "success"}, {"name": "Build (scheme Dev Local, macOS)", "conclusion": build},
                      {"name": "Swift unit tests", "conclusion": tests}]}


def _swift_res(build=True, tests=True):
    res = green_res()
    res.rungs = [{"name": "build", "ok": build, "phase": "train"}, *([{"name": "swift-tests", "ok": tests, "phase": "train"}] if build else []),
                 {"name": "swift-tests", "ok": True, "phase": "bisect"}]
    return res


@pytest.mark.parametrize("hosted,local,want", [
    (("success", "success"), (True, True), {"hosted": "green", "local": "green", "agreed": True}),
    (("success", "failure"), (True, True), {"hosted": "red", "local": "green", "agreed": False}),
    (("failure", "skipped"), (False, True), {"hosted": "red", "local": "red", "agreed": True}),
    (("skipped", "skipped"), (True, True), {"hosted": "not-run", "local": "green", "agreed": None}),
    (None, (True, True), {"hosted": "not-run", "local": "green", "agreed": None}),
])
def test_in_report_mode_the_trains_swift_verdicts_hosted_and_local_are_both_recorded(state, hosted, local, want):
    """The Swift job of tests.yml on the hosted macOS runner beside the train's own build and swift-tests rungs: green only when its
    build and test steps both succeeded, red when one failed, not run when they were skipped (no Xcode 27 on the image) or the job did
    not run (the candidate touches no Swift); agreed only when both ran. The local result stands either way."""
    cfg = ci.Cfg(train="report", xcode_cloud_hours_month=25)
    checks = [check("train-gate", "success", cid=3)] + ([check("Swift build and unit tests", "success", cid=4, run_id="77")] if hosted else [])
    h = FakeHosted({"cand": [checks]}, jobs_of={"77": [_swift_job(*hosted)]} if hosted else {})
    clock = Clock()
    res = ci.land_on_checks(_swift_res(*local), cfg, h, "base", lambda m: None, clock=clock, sleep=clock.sleep)
    assert res.result == "green" and res.landed == ["a/1", "b/2"], "report mode: the local result stands"
    assert {k: res.ci["swift"][k] for k in want} == want
    assert res.ci["swift"]["minutes"] == (30.0 if hosted else 0)
    req = ci.land_on_checks(_swift_res(*local), ci.Cfg(train="required", xcode_cloud_hours_month=25), FakeHosted({"cand": [checks]}, jobs_of=h.jobs_of),
                            "base", lambda m: None, clock=clock, sleep=clock.sleep)
    assert {k: req.ci["swift"][k] for k in want} == want, "required mode records the comparison too"


# --- #8763: Xcode minutes count in a mixed result, and the nightly checks the cap before it dispatches -------------------------

def test_a_mixed_actions_and_xcode_result_bills_the_xcode_check_too(state):
    cfg = ci.Cfg(train="required", required=("tests", "Fichero | Test"), xcode_cloud_hours_month=25)
    xc ={**check("Fichero | Test", cid=7, seconds=7200), "kind": "xcode"}
    gh = check("tests", cid=1, run_id="55")
    h = FakeHosted({"s": [[gh, xc]]}, jobs_of={"55": [{"id": 100, "name": "engine", "status": "completed", "seconds": 60, "os": "ubuntu-latest"}]})
    clock = Clock()
    v = ci.judge(h, "s", "base", cfg, lambda m: None, clock=clock, sleep=clock.sleep)
    assert v.ok
    assert ci.month(journal.read())["xcode"] == 2.0, "the Xcode Cloud build's hours are in the month"
    assert ci.month(journal.read())["actions"] == 1


def test_the_nightly_at_an_xcode_only_cap_pushes_and_dispatches_nothing(state):
    cfg = ci.Cfg(train="report", nightly=True, xcode_cloud_hours_month=1, actions_minutes_month=0)
    ci.record([{"id": 3, "name": "Fichero | Full", "status": "completed", "seconds": 7200, "kind": "xcode"}], "old", cfg)
    h = FakeHosted()
    rc, msg = ci.nightly_part(cfg, h, "s" * 40, "2026-12-29", lambda m: None)
    assert rc == 0 and "Xcode Cloud cap" in msg and "CI did not run" in msg
    assert not [c for c in h.calls if c[0] in ("push", "dispatch")], h.calls
