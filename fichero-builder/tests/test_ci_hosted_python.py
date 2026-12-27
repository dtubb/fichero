"""local.throughput.python-rungs-on-hosted-linux: the Python rungs of a check on python-check.yml; `gh` and git are a fake, the clock too."""
from __future__ import annotations

import json

import pytest

from fichero_builder import actions, check_tool, ci, journal

HEAD, BASE, PINNED = "a" * 40, "b" * 40, "c" * 40
REAL_MARKS = check_tool._marks_macos_only


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    return tmp_path


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


class FakeGh:
    """The `argv -> (rc, out)` of ci.Hosted: records every call; `runs` is what the run list answers."""

    def __init__(self, runs=None, push_rc=0):
        self.calls, self.runs, self.push_rc = [], runs or [], push_rc

    def __call__(self, argv):
        self.calls.append(argv)
        if argv[:2] == ["git", "push"]:
            return self.push_rc, "denied" if self.push_rc else ""
        if argv[:3] == ["gh", "workflow", "run"]:
            return 0, ""
        if argv[:2] == ["gh", "api"]:
            return 0, json.dumps({"workflow_runs": self.runs})
        raise AssertionError(argv)


def run_row(key_of, status="completed", conclusion="failure", rid=77):
    return {"id": rid, "display_title": f"python {key_of}", "status": status, "conclusion": conclusion}


def fetch(gh, clock=None, **kw):
    clock = clock or Clock()
    h = ci.Hosted(ci.Cfg(), ".", run=gh)
    args = dict(root=".", head=HEAD, branch="lane-x", pinned=PINNED, base=BASE, paths=["fichero-server/tests/unit/test_b.py", "fichero-builder/tests/test_a.py"],
                owed=["fichero-builder/tests/test_a.py"], start_min=10, wait_min=45, h=h, clock=clock, sleep=clock.sleep, poll_s=30)
    return actions.fetch_python(**{**args, **kw})


def key():
    return actions.guards_key(HEAD, PINNED, [BASE, "fichero-builder/tests/test_a.py", "fichero-server/tests/unit/test_b.py", "owed", "fichero-builder/tests/test_a.py"])


def test_dispatch_names_the_workflow_the_pinned_ref_and_every_input():
    gh = FakeGh(runs=[run_row(key(), conclusion="success")])
    res = fetch(gh)
    assert res["state"] == "green" and res["run"] == 77
    run = next(c for c in gh.calls if c[:3] == ["gh", "workflow", "run"])
    assert run[3:6] == ["python-check.yml", "--ref", actions.GUARDS_REF]
    inputs = dict(a.split("=", 1) for a in run[6:] if a != "-f")
    assert inputs == {"sha": HEAD, "base": BASE, "paths": "fichero-builder/tests/test_a.py fichero-server/tests/unit/test_b.py",
                      "owed": "fichero-builder/tests/test_a.py", "key": key()}
    assert ["git", "push", "-q", "--force", "origin", f"{HEAD}:refs/heads/builder/lane-x"] in gh.calls
    assert ["git", "push", "-q", "--force", "origin", f"{PINNED}:refs/heads/{actions.GUARDS_REF}"] in gh.calls


def test_a_run_that_never_starts_is_none_after_start_min_and_falls_back_to_the_mac():
    clock = Clock()
    res = fetch(FakeGh(runs=[]), clock)
    assert res["state"] == "none" and "within 10 min" in res["why"]
    assert 600 <= clock.t < 700


def test_a_queued_run_that_does_not_finish_is_a_wait_never_a_red():
    clock = Clock()
    res = fetch(FakeGh(runs=[run_row(key(), status="queued", conclusion="")]), clock)
    assert res["state"] == "wait" and 45 * 60 <= clock.t < 45 * 60 + 60


def test_the_runner_ending_the_run_is_none_not_red():
    assert fetch(FakeGh(runs=[run_row(key(), conclusion="cancelled")]))["state"] == "none"
    assert fetch(FakeGh(runs=[run_row(key(), conclusion="timed_out")]))["state"] == "none"


def test_a_failed_run_is_a_red_with_its_run_id_and_no_log_is_fetched():
    gh = FakeGh(runs=[run_row(key())])
    res = fetch(gh)
    assert res["state"] == "red" and res["run"] == 77


def test_the_switch_is_off_by_default_and_a_bad_value_refuses():
    assert ci.load({}).hosted_python == "off"
    assert ci.load({"ci": {"hosted_python": "rung"}}).hosted_python == "rung"
    with pytest.raises(ValueError, match="hosted_python"):
        ci.load({"ci": {"hosted_python": "on"}})


# --- the ladder's hook ----------------------------------------------------------------------------------------------------------

@pytest.fixture
def ladder(state, monkeypatch):
    def make(mode, res):
        pinned = state / "pinned"
        pinned.mkdir(exist_ok=True)
        (pinned / "harness.toml").write_text(f'[ci]\nhosted_python = "{mode}"\n')
        calls = {"fetch": [], "local": 0}
        monkeypatch.setattr(actions, "fetch_python", lambda *a, **k: calls["fetch"].append((a, k)) or res)
        monkeypatch.setattr(actions, "lane_branch", lambda *a: "lane-x")
        monkeypatch.setattr(check_tool, "push_blocker", lambda *a: "")
        monkeypatch.setattr(check_tool, "load", lambda p: check_tool.Config(actions_timeout_s=1500))
        monkeypatch.setattr(check_tool, "_marks_macos_only", lambda *a: False)  # the fake head is no commit; the macos_only tests put the real scan back
        real_lines = check_tool._lines
        fake = (HEAD, BASE, PINNED)  # none is an object: asking git would lazy-fetch it from origin in a partial clone (#8126), so a fake sha is a missing object, as in a full clone

        def lines(root, *a):
            if a[:1] == ("rev-parse",) and a[1:] == ("HEAD",):
                return [PINNED]
            return None if any(x.startswith(fake) for x in a) else real_lines(root, *a)
        monkeypatch.setattr(check_tool, "_lines", lines)

        def local():
            calls["local"] += 1
            return {"ok": True, "exit_code": 0, "stdout_tail": "local"}
        return pinned, calls, lambda tests=("fichero-builder/tests/test_a.py",): check_tool.hosted_python_rung(
            ".", BASE, HEAD, pinned, list(tests), (), True, lambda: {}, "x", local)
    return make


def test_off_runs_the_mac_and_never_dispatches(ladder):
    _p, calls, go = ladder("off", {"state": "green", "run": 5})
    assert go()["stdout_tail"] == "local" and calls == {"fetch": [], "local": 1}


def test_rung_mode_takes_a_hosted_green_and_the_mac_runs_nothing(ladder):
    _p, calls, go = ladder("rung", {"state": "green", "run": 5})
    r = go()
    assert r["ok"] and r["actions_run"] == 5 and calls["local"] == 0
    (args, _k), = calls["fetch"]
    assert args[5] == ["fichero-builder/tests/test_a.py"] and args[6] == ["fichero-builder/tests/test_a.py"] and args[4] == BASE


def test_rung_mode_takes_only_a_hosted_green_a_red_even_of_known_reds_is_the_macs_to_judge(ladder):
    red = {"state": "red", "run": 5}
    _p, calls, go = ladder("rung", red)
    assert go()["stdout_tail"] == "local" and calls["local"] == 1


def test_a_source_change_with_no_changed_test_keeps_the_macs_refusal(ladder):
    _p, calls, go = ladder("rung", {"state": "green", "run": 5})
    r = check_tool.hosted_python_rung(".", BASE, HEAD, _p, [], ("fichero-server/tests",), True, lambda: {}, "x", lambda: {"stdout_tail": "local"})
    assert r["stdout_tail"] == "local" and calls["fetch"] == []


def test_a_run_that_never_started_or_is_waiting_falls_back_to_the_mac_and_says_why(ladder):
    for st, jstate in (("none", "actions-local"), ("wait", "actions-wait")):
        _p, calls, go = ladder("rung", {"state": st, "why": "because"})
        assert go()["stdout_tail"] == "local" and calls["local"] == 1
        assert [r for r in journal.read() if r.get("state") == jstate and r.get("reason") == "because"]


def test_report_mode_runs_both_and_journals_agreement(ladder):
    _p, calls, go = ladder("report", {"state": "green", "run": 5})
    assert go()["stdout_tail"] == "local" and calls["local"] == 1 and len(calls["fetch"]) == 1
    row = [r for r in journal.read() if r.get("state") == "python-report"][-1]
    assert row["agree"] is True and row["hosted"] == "green" and row["local_ok"] is True
    _p, calls, go = ladder("report", {"state": "red", "run": 6})
    go()
    assert [r for r in journal.read() if r.get("state") == "python-report"][-1]["agree"] is False


def test_paths_outside_the_hosted_packages_keep_the_rung_on_the_mac(ladder):
    _p, calls, go = ladder("rung", {"state": "green", "run": 5})
    assert go(("scripts/test_x.py",))["stdout_tail"] == "local" and calls["fetch"] == []


def _repo(tmp_path):
    """A repo whose head commit holds the tests and whose working tree no longer does: the scan must read the head, not the tree."""
    import subprocess

    def run(*a):
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True)
    run("init", "-q")
    tdir = tmp_path / "fichero-server" / "tests"
    tdir.mkdir(parents=True)
    (tmp_path / "base.txt").write_text("x")
    run("add", ".")
    run("commit", "-qm", "base")
    base = run("rev-parse", "HEAD").stdout.strip()
    (tdir / "test_x.py").write_text("import pytest\n@pytest.mark.macos_only('pyobjc')\ndef test_x(): pass\n")
    (tdir / "test_y.py").write_text("def test_y(): pass\n")
    (tdir / "__init__.py").write_text("")
    run("add", ".")
    run("commit", "-qm", "tests")
    head = run("rev-parse", "HEAD").stdout.strip()
    run("checkout", "-q", base)  # the working tree is the base: neither file is there
    return base, head


def test_a_changed_or_owed_macos_only_test_at_the_head_keeps_the_whole_rung_on_the_mac(ladder, tmp_path, monkeypatch):
    base, head = _repo(tmp_path)
    _p, calls, go = ladder("rung", {"state": "green", "run": 5})
    monkeypatch.setattr(check_tool, "_marks_macos_only", REAL_MARKS)

    def rung(tests, whole=()):
        return check_tool.hosted_python_rung(str(tmp_path), base, head, _p, tests, whole, True, lambda: {}, "x", lambda: {"stdout_tail": "local"})
    assert rung(["fichero-server/tests/test_x.py"])["stdout_tail"] == "local" and calls["fetch"] == []
    assert rung(["fichero-server/tests/test_y.py"], ("fichero-server/tests",))["stdout_tail"] == "local" and calls["fetch"] == []  # an owed dir holding one
    assert rung(["fichero-server/tests/test_y.py"])["actions_run"] == 5 and len(calls["fetch"]) == 1
    assert [r for r in journal.read() if r.get("state") == "actions-local" and "macos_only" in r.get("reason", "")]


def test_a_whole_dir_owed_to_the_train_is_not_scanned_and_an_empty_file_is_not_marked(ladder, tmp_path, monkeypatch):
    base, head = _repo(tmp_path)
    _p, calls, go = ladder("rung", {"state": "green", "run": 5})
    monkeypatch.setattr(check_tool, "_marks_macos_only", REAL_MARKS)
    check_tool.OWE_WHOLE[0] = True
    try:
        r = check_tool.hosted_python_rung(str(tmp_path), base, head, _p, ["fichero-server/tests/test_y.py"], ("fichero-server/tests",), True, lambda: {}, "x",
                                          lambda: {"stdout_tail": "local"})
    finally:
        check_tool.OWE_WHOLE[0] = False
    assert r["actions_run"] == 5 and len(calls["fetch"]) == 1  # the owed dir holds test_x.py, which names macos_only
    assert check_tool._marks_macos_only(str(tmp_path), head, ["fichero-server/tests/test_y.py", "fichero-server/tests/__init__.py"]) is False


@pytest.mark.parametrize("kind", ["data_only", "trim_only", "timeout_only", "pure_moves"])
def test_a_test_red_on_base_skips_keeps_the_rung_on_the_mac(ladder, monkeypatch, kind):
    _p, calls, go = ladder("rung", {"state": "green", "run": 5})
    monkeypatch.setattr(check_tool, "load", lambda p: check_tool.Config(actions_timeout_s=1500, auto=("red-on-base-pure-move", "red-on-base-trim-only", "red-on-base-timeout-only")))
    for name in ("data_only", "trim_only", "timeout_only"):
        monkeypatch.setattr(check_tool, name, lambda *a, n=name: n == kind)
    monkeypatch.setattr(check_tool, "pure_moves", lambda *a: {"fichero-builder/tests/test_a.py": "old.py"} if kind == "pure_moves" else {})
    assert go()["stdout_tail"] == "local" and calls["fetch"] == []
    assert [r for r in journal.read() if r.get("state") == "actions-local" and "the Mac judges the rung" in r.get("reason", "")]


def test_an_already_built_test_keeps_the_rung_on_the_mac(ladder, monkeypatch):
    _p, calls, go = ladder("rung", {"state": "green", "run": 5})
    monkeypatch.setattr(check_tool, "already_built_files", lambda *a: {"fichero-builder/tests/test_a.py"})
    assert go()["stdout_tail"] == "local" and calls["fetch"] == []
    assert [r for r in journal.read() if r.get("state") == "actions-local" and "Already built" in r.get("reason", "")]


def test_a_missing_or_bad_harness_toml_keeps_the_rung_on_the_mac(ladder):
    for text in (None, "[ci\n", '[ci]\nhosted_python = "on"\n'):
        pinned, calls, go = ladder("rung", {"state": "green", "run": 5})
        if text is None:
            (pinned / "harness.toml").unlink()
        else:
            (pinned / "harness.toml").write_text(text)
        assert go()["stdout_tail"] == "local" and calls == {"fetch": [], "local": 1}


class JobsGh(FakeGh):
    """FakeGh that answers the run's jobs endpoint with `jobs` ({name: conclusion})."""

    def __init__(self, jobs, **kw):
        super().__init__(**kw)
        self.jobs = jobs

    def __call__(self, argv):
        if argv[:2] == ["gh", "api"] and argv[2].endswith("/jobs?per_page=100"):
            self.calls.append(argv)
            return 0, json.dumps({"jobs": [{"id": i, "name": n, "conclusion": c, "status": "completed"} for i, (n, c) in enumerate(self.jobs.items())]})
        return super().__call__(argv)


def test_a_sharded_run_is_green_only_when_every_head_shard_reports_success_and_dispatches_the_leg_count():
    """ci.python-sharded-on-linux: the dispatch carries `shards`; a success run missing a head shard is none, never green."""
    full = {"python (base)": "success", **{f"python (head {i}/3)": "success" for i in (1, 2, 3)}}
    gh = JobsGh(full, runs=[run_row(key(), conclusion="success")])
    assert fetch(gh, shards=3)["state"] == "green"
    run = next(c for c in gh.calls if c[:3] == ["gh", "workflow", "run"])
    assert "shards=3" in run
    gone = {k: v for k, v in full.items() if k != "python (head 2/3)"}
    assert fetch(JobsGh(gone, runs=[run_row(key(), conclusion="success")]), shards=3)["state"] == "none"


def test_a_success_run_with_no_head_job_at_all_is_none_not_green():
    gh = JobsGh({"python (base)": "success"}, runs=[run_row(key(), conclusion="success")])
    assert fetch(gh, shards=3)["state"] == "none"
