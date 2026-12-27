"""#8091 `builder try`: a worker's tests or guards on GitHub through the loop; no credential, a push scan first, no secrets, a share."""
from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import threading
import time
from pathlib import Path

import pytest

from fichero_builder import actions, check_tool, ci, journal, try_run

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"


def _git(cwd, *a):
    return subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    """origin (integration), the engine repo (a clone), a worker's worktree with one commit, a pinned copy, the shared state dir."""
    origin = tmp_path / "origin"
    _git(tmp_path, "init", "-q", "-b", "integration", str(origin))
    (origin / "a.txt").write_text("a\n")
    _git(origin, "add", "."), _git(origin, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")
    engine, wt = tmp_path / "engine", tmp_path / "wt-lane-x"
    _git(tmp_path, "clone", "-q", str(origin), str(engine)), _git(tmp_path, "clone", "-q", str(origin), str(wt))
    (wt / "fichero-server").mkdir()
    (wt / "fichero-server" / "test_x.py").write_text("def test_x():\n    pass\n")
    _git(wt, "add", "."), _git(wt, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "work")
    pinned = tmp_path / "pinned"
    pinned.mkdir()
    (pinned / "harness.toml").write_text("[ci]\nmax_concurrent = 20\ntry_share = 8\ntry_wait_s = 30\n")
    state = tmp_path / "state"
    state.mkdir()
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda repo, head, pinned, cfg, overlay=False: str(engine))
    monkeypatch.setattr(check_tool, "drop_tree", lambda repo, tree: None)
    monkeypatch.setattr(check_tool, "_lines", lambda root, *a: ["f" * 40])
    monkeypatch.setattr(try_run, "POLL_S", 0)
    try_run.LEGS.clear(), try_run.RUNNING.clear()
    return {"engine": engine, "wt": wt, "pinned": pinned, "state": state, "head": _git(wt, "rev-parse", "HEAD")}


class Hosted:
    """GitHub as the loop sees it: `busy` jobs running elsewhere; pushes and dispatches recorded; every run ends `conclusion`."""
    def __init__(self, busy=0, conclusion="success"):
        self.busy, self.conclusion, self.calls, self.key = busy, conclusion, [], ""

    def _api(self, path):
        return {"workflow_runs": [{"id": n} for n in range(self.busy)] if "in_progress" in path else []}

    def jobs(self, run_id):
        return [{"status": "in_progress"}]

    def push(self, sha, branch):
        self.calls.append(("push", sha, branch))
        return ""

    def dispatch(self, ref, inputs=None, workflow=None):
        self.calls.append(("dispatch", workflow, ref))
        self.key = inputs["key"]

    def runs(self, workflow):
        word = {actions.PYTHON_WORKFLOW: "python", actions.SWIFT_WORKFLOW: "swift"}.get(workflow, "guards")
        return [{"id": 77, "title": f"{word} {self.key}", "status": "completed", "conclusion": self.conclusion}]


def _ask(world, kind="tests", args=("fichero-server/test_x.py",)):
    assert try_run.request(world["wt"], world["state"], "lane-x", kind, list(args)) == ""
    return json.loads(try_run.paths(world["state"], "lane-x")[0].read_text())


def _clean(tree, base, head):
    return {"ok": True, "gitleaks_clean": True, "results": []}


def test_a_try_pushes_the_workers_commit_to_a_try_ref_and_dispatches_from_the_pinned_ref(world):
    h = Hosted()
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world), h=h, scan=_clean)
    assert got["ok"] is True and got["state"] == "green" and got["run_url"].endswith("/actions/runs/77") and not got["fell_back"]
    assert ("push", world["head"], "builder/try-lane-x") in h.calls and ("dispatch", "python-check.yml", actions.GUARDS_REF) in h.calls
    assert json.loads(try_run.paths(world["state"], "lane-x")[1].read_text())["head"] == world["head"], "the result file is the worker's to read"
    assert [r for r in journal.read() if r["event"] == "try"][-1]["state"] == "green"


def test_without_a_clean_push_scan_nothing_is_pushed(world):
    h = Hosted()
    dirty = lambda tree, base, head: {"ok": False, "gitleaks_clean": False, "results": []}  # noqa: E731
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world), h=h, scan=dirty)
    assert got["state"] == "refused" and got["ok"] is None and "not pushed" in got["why"]
    assert h.calls == [], "fail closed: no push, no dispatch"
    not_run = lambda tree, base, head: {"ok": True, "not_run": True, "results": []}  # noqa: E731
    assert try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world), h=h, scan=not_run)["state"] == "refused"
    assert h.calls == []


def test_tries_are_off_until_a_share_is_set_and_only_tests_and_guards_run(world):
    (world["pinned"] / "harness.toml").write_text("[ci]\n")
    h = Hosted()
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world), h=h, scan=_clean)
    assert got["state"] == "refused" and "try_share" in got["why"] and h.calls == []
    assert "not 'xcodebuild'" in try_run.refusal("lane-x", "xcodebuild", []) and "no arguments" in try_run.refusal("lane-x", "compile", ["x"])
    assert try_run.refusal("lane-x", "swift-tests", ["-only-testing:x"]) and try_run.refusal("lane-x", "swift-tests", ["FicheroTests/A;rm"])
    assert not try_run.refusal("lane-x", "swift-tests", ["FicheroTests/Suite/test_a"]) and not try_run.refusal("lane-x", "compile", [])
    assert try_run.refusal("lane-x", "tests", ["--upload-pack=x"]) and try_run.refusal("lane-x", "tests", ["fichero-server/../x"])
    assert try_run.refusal("lane-x", "guards", ["rm -rf"]) and try_run.refusal("-x", "guards", ["check_a"])
    with pytest.raises(ValueError, match="try_share"):
        ci.load({"ci": {"max_concurrent": 20, "try_share": 21}})


def test_the_share_comes_from_the_land_tips_pinned_copy_not_the_workers_older_base(world, tmp_path):
    """12-18 12:08: a try from a worktree based before try_share landed read the base's pinned copy (no share) and was refused."""
    origin = tmp_path / "origin"
    (origin / "b.txt").write_text("b\n")
    _git(origin, "add", "."), _git(origin, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "try_share lands")
    _git(world["engine"], "fetch", "-q", "origin")
    tip, old = _git(origin, "rev-parse", "HEAD"), tmp_path / "pinned-old"
    old.mkdir()
    (old / "harness.toml").write_text("[ci]\n")  # the base's copy: tries off
    pins = {tip: str(world["pinned"])}
    h = Hosted()
    got = try_run.run_one(str(world["engine"]), lambda c: pins.get(c, str(old)), world["state"], _ask(world), h=h, scan=_clean)
    assert got["state"] == "green" and not got["why"], got


def test_a_queued_try_answers_not_run_before_the_clis_wait_ends_even_when_the_loop_picks_it_up_late(world):
    """#8262: asked at t=0, picked up at +10 min, no runner: the answer (NOT RUN) lands before the CLI's 60 min wait, measured from the ask."""
    (world["pinned"] / "harness.toml").write_text("[ci]\nmax_concurrent = 20\ntry_share = 8\ntry_wait_s = 600\n")
    try_run.LEGS.update({"other": 8}), try_run.RUNNING.update({"other": threading.current_thread()})
    req = _ask(world)
    t = iter(range(0, 100_000, 10))
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], req, h=Hosted(), scan=_clean,
                          clock=lambda: next(t), sleep=lambda s: None, wall=lambda: req["asked_at"] + 600)
    assert got["state"] == "none" and not got["fell_back"], got
    assert 600 + got["seconds"] < 60 * 60 - 60, "NOT RUN before builder-try's --wait-min ends, with a margin"
    try_run.LEGS.clear(), try_run.RUNNING.clear()


def test_a_full_share_queues_and_never_spills_into_the_workers_tree_unless_the_managers_switch_is_on(world):
    """#8262: with no `[ci].try_local_fallback` the try waits six times try_wait_s, then answers `none` (no fell_back)."""
    try_run.LEGS.update({"other": 8}), try_run.RUNNING.update({"other": threading.current_thread()})
    ticks = []
    t = iter(range(0, 100_000, 10))
    h = Hosted()
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world), h=h, scan=_clean, clock=lambda: (ticks.append(1), next(t))[1], sleep=lambda s: None)
    assert got["state"] == "none" and not got["fell_back"] and "try_local_fallback" in got["why"], got
    assert len(ticks) > 6 * 30 / 10, "it queued past try_wait_s before answering"
    assert not [c for c in h.calls if c[0] == "dispatch"]
    try_run.LEGS.clear(), try_run.RUNNING.clear()


def test_the_share_holds_and_a_full_share_falls_back_to_the_workers_tree_saying_so(world):
    (world["pinned"] / "harness.toml").write_text("[ci]\nmax_concurrent = 20\ntry_share = 8\ntry_wait_s = 30\ntry_local_fallback = true\n")
    try_run.LEGS.update({"other": 8}), try_run.RUNNING.update({"other": threading.current_thread()})
    t = iter(range(0, 10_000, 10))
    h = Hosted()
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world), h=h, scan=_clean, clock=lambda: next(t), sleep=lambda s: None)
    assert got["fell_back"] == "local" and got["state"] == "fell-back" and "share is full" in got["why"] and "worker's tree" in got["why"]
    assert not [c for c in h.calls if c[0] == "dispatch"], "nothing dispatched past the share"
    try_run.LEGS.clear(), try_run.RUNNING.clear()
    ccfg = ci.load({"ci": {"max_concurrent": 20, "try_share": 8}})
    try_run.LEGS["lane-x"] = 2
    assert "cap is full" in try_run.share_free(Hosted(busy=19), ccfg, "lane-x")
    assert try_run.share_free(Hosted(busy=18), ccfg, "lane-x") == ""


def test_one_try_per_lane(world, monkeypatch):
    gate = threading.Event()
    monkeypatch.setattr(try_run, "run_one", lambda *a, **k: gate.wait(5))
    _ask(world)
    assert try_run.tick(str(world["engine"]), lambda b: "", world["state"]) == ["lane-x"]
    _ask(world)
    assert try_run.tick(str(world["engine"]), lambda b: "", world["state"]) == [], "the second waits for the first"
    gate.set()
    try_run.RUNNING["lane-x"].join(5)
    assert try_run.tick(str(world["engine"]), lambda b: "", world["state"]) == ["lane-x"]


def test_no_workflow_runs_on_a_try_ref_and_the_allowed_ones_read_no_secret_and_deploy_nothing():
    for p in WORKFLOWS.glob("*.y*ml"):
        on = p.read_text().split("\non:\n", 1)[-1]
        on = on[:next((m.start() for m in re.finditer(r"^\S", on, re.M)), len(on))]
        assert not re.search(r"^  create:", on, re.M), f"{p.name} runs when a branch is created"
        if "\n  push:" in "\n" + on:
            push = on.split("  push:\n", 1)[1]
            push = push[:next((m.start() for m in re.finditer(r"^  \S", push, re.M)), len(push))]
            m = re.search(r"^    branches:\s*\[([^\]]*)\]", push, re.M)
            assert m, f"{p.name}: a push trigger with no branch list runs on a try ref"
            assert not [x for x in (y.strip().strip("'\"") for y in m.group(1).split(",")) if fnmatch.fnmatch(actions.HEAD_PREFIX + "try-x", x)], p.name
    for name in try_run.ALLOWED:
        text = (WORKFLOWS / name).read_text()
        assert not re.search(r"secrets\.(?!GITHUB_TOKEN)", text), f"{name} reads a secret"
        assert not re.search(r"^\s+environment:", text, re.M), f"{name} uses a deployment environment"
        assert "contents: read" in text and not re.search(r"(contents|packages|deployments|id-token): write", text), f"{name} can write"


def test_the_verb_runs_as_a_module(tmp_path):
    """2026-12-18: `_try` stood after `if __name__ == "__main__"`, so `python -m fichero_builder try` died with a NameError."""
    import sys
    r = subprocess.run([sys.executable, "-m", "fichero_builder", "try", "--tests", "x", "--lane", "lane-x", "--root", str(tmp_path)],
                       cwd=str(Path(__file__).resolve().parents[1]), capture_output=True, text=True)
    assert r.returncode == 2 and "REFUSED: not a test path" in r.stdout, r.stderr[-500:]


class RedHosted(Hosted):
    """Every run red; the worker's run has check_a and check_b red, the land tip's run only check_a (red on integration too)."""
    def __init__(self, logs):
        super().__init__(conclusion="failure")
        self.logs, self.n = logs, 0

    def dispatch(self, ref, inputs=None, workflow=None):
        super().dispatch(ref, inputs, workflow)
        self.n += 1

    def annotations(self, job_id):
        return []

    def runs(self, workflow):
        return [{"id": 76 + self.n, "title": f"{'python' if workflow == actions.PYTHON_WORKFLOW else 'guards'} {self.key}", "status": "completed", "conclusion": "failure"}]

    def jobs(self, run_id):
        return [{"id": 5, "name": "guards", "conclusion": "failure"}]

    def failed_log(self, run_id, job_id):
        return self.logs[run_id]


def _log(*lines):
    return "\n".join(f"guards\tGuards\t2026-12-18T16:00:00.0000000Z {ln}" for ln in lines)


def test_a_red_try_lists_each_red_guard_with_its_output_and_marks_the_ones_red_on_integration_too(world):
    """#8118's worker (12-18, run 50347153967) got RED and a URL it could not open (no gh): the result names the reds themselves."""
    h = RedHosted({77: _log("== check_a", "a is wrong", "GUARD check_a red", "== check_b", *[f"b line {i}" for i in range(60)], "GUARD check_b red",
                            "== check_c", "GUARD check_c green"),
                   78: _log("== check_a", "a is wrong", "GUARD check_a red", "== check_b", "GUARD check_b green")})
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"],
                          _ask(world, "guards", ("check_a", "check_b", "check_c")), h=h, scan=_clean)
    assert got["state"] == "red" and [f["guard"] for f in got["failed"]] == ["check_a", "check_b"]
    a, b = got["failed"]
    assert a["red_on_integration"] is True and b["red_on_integration"] is False
    assert a["tail"] == "a is wrong" and b["tail"].splitlines() == [f"b line {i}" for i in range(20, 60)], "the last 40 lines, no timestamps"
    text = try_run.report(got)
    assert "GUARD check_a red (red on integration too" in text and "GUARD check_b red\nb line 20" in text and "check_c" not in text
    assert json.loads(try_run.paths(world["state"], "lane-x")[1].read_text())["failed"] == got["failed"], "the worker's result file has them"


def test_a_red_tests_try_lists_the_failing_ids_with_their_errors(world):
    h = RedHosted({77: _log("....F", "FAILED fichero-server/test_x.py::test_x - AssertionError: assert 1 == 2", "1 failed, 4 passed")})
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world), h=h, scan=_clean)
    assert got["failed"] == [{"test": "fichero-server/test_x.py::test_x", "error": "AssertionError: assert 1 == 2", "job": "guards"}]
    assert "FAILED fichero-server/test_x.py::test_x - AssertionError: assert 1 == 2" in try_run.report(got)


def test_a_swift_try_dispatches_swift_yml_from_the_land_branch_says_where_and_never_falls_back_to_the_workers_tree(world):
    """hosted.swift-try (owner 12-18): a worker never runs xcodebuild; `builder try --compile` / `--swift-tests` go to xcode-27."""
    h = Hosted()
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "swift-tests", ("FicheroTests/Suite",)), h=h, scan=_clean)
    assert got["state"] == "green" and got["where"] == "github" and got["head"] == world["head"]
    assert ("push", world["head"], "builder/try-lane-x") in h.calls and ("dispatch", "swift.yml", "integration") in h.calls, "its cache is integration's"
    try_run.LEGS.update({"a": 1, "b": 1}), try_run.RUNNING.update({"a": threading.current_thread(), "b": threading.current_thread()})
    try_run.SWIFT_LANES.update({"a", "b"})
    try:
        got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "compile", ()), h=Hosted(), scan=_clean,
                              clock=iter(range(0, 10_000, 10)).__next__)
        assert got["state"] == "none" and "Swift tries' share is full" in got["why"] and not got["fell_back"], "no local xcodebuild"
    finally:
        try_run.SWIFT_LANES.clear()


def test_a_swift_try_whose_build_step_failed_stays_red_not_a_runner_fault(world, monkeypatch):
    """#8489: `Build` is the code's step; runner_fault must not turn a compiler error into 'not run'."""
    from fichero_builder import actions
    monkeypatch.setattr(actions, "fetch_swift", lambda *a, **k: {"state": "red", "run": 7})

    class BuildRed(Hosted):
        def jobs(self, run_id):
            return [{"id": 5, "name": "swift", "conclusion": "failure", "steps": [{"name": "Start the clock", "conclusion": "success"}, {"name": "Build", "conclusion": "failure"}]}]

        def failed_log(self, run_id, job_id):
            return ""
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "compile", ()), h=BuildRed(), scan=_clean, sleep=lambda s: None)
    assert got["state"] == "red" and got["ok"] is False and "fault" not in got, got


def test_a_red_swift_try_lists_the_compiler_errors_and_failed_cases():
    class H:
        def jobs(self, run_id):
            return [{"id": 1, "name": "Swift (tests)", "conclusion": "failure"}]

        def failed_log(self, run_id, job_id):
            return ("swift\tBuild\t2026-12-18T18:00:00.0Z /w/fichero/A.swift:3:1: error: cannot find 'x' in scope\n"
                    "swift\tBuild\t2026-12-18T18:00:01.0Z ** BUILD FAILED **\n")
    got = try_run.details(H(), 5, "compile")
    assert [f["test"] for f in got] == ["/w/fichero/A.swift:3:1: error: cannot find 'x' in scope", "** BUILD FAILED **"]


def test_a_gate_try_takes_the_first_free_gate_and_skips_a_busy_or_offline_one(world, monkeypatch):
    """Route (a): the gates in order; the Pro offline (ssh fails: None) is not free; a held lock is not."""
    cfg = check_tool.Config(worker_test_remote="pro-tester:~/g", build_remotes=("imac:~/fichero-gate", "m4:~/g"), swift_tests=("xcodebuild", "-scheme", "S"))
    seen = []

    def remote(tree, c, cmd, name, **k):
        seen.append((c.build_remote, cmd[-1], name, k["lock_wait_s"]))
        if c.build_remote.startswith("pro"):
            return None  # offline
        if c.build_remote.startswith("imac"):
            raise TimeoutError  # a train builds there
        return {"ok": False, "results": [{"stdout_tail": "/w/A.swift:1:1: error: nope\n** BUILD FAILED **", "stderr_tail": ""}]}
    monkeypatch.setattr(check_tool, "_remote_build", remote)
    got, where = try_run.gate_route(str(world["engine"]), world["head"], str(world["pinned"]), "compile", [], cfg)
    assert [s[0] for s in seen] == ["pro-tester:~/g", "imac:~/fichero-gate", "m4:~/g"] and seen[0][1] == "build-for-testing"
    assert seen[0][2] == check_tool.WORKER_TEST and seen[0][3] == try_run.GATE_WAIT_S, "the worker's own tree and derived dir, never a train's"
    assert where == "m4" and got["state"] == "red" and "/w/A.swift:1:1: error: nope" in [f["test"] for f in got["failed"]]


def test_a_swift_try_goes_to_github_first_and_takes_a_gate_only_while_githubs_share_is_full_or_github_cannot_run_it(world, monkeypatch):
    """Manager ruling 2026-12-18 on velocity: the iMac's slots are the bottleneck, so a try never takes one while a free GitHub Mac exists."""
    from fichero_builder import actions
    gated, sent = [], []
    monkeypatch.setattr(try_run, "gate_route", lambda *a: gated.append(1) or ({"state": "green"}, "imac"))
    monkeypatch.setattr(actions, "fetch_swift", lambda *a, **k: sent.append(1) or {"state": "green", "run": 7})

    def run():
        return try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "compile", ()), h=Hosted(),
                               scan=_clean, sleep=lambda s: None)
    out = run()
    assert out["where"] == "github" and sent and not gated, "GitHub free: no gate slot taken"
    gated.clear(), sent.clear()
    monkeypatch.setattr(actions, "fetch_swift", lambda *a, **k: sent.append(1) or {"state": "none", "why": "Actions not usable"})
    out = run()
    assert out["where"] == "imac" and out["state"] == "green" and sent and gated, "GitHub could not run it: a gate"
    gated.clear(), sent.clear()
    monkeypatch.setattr(try_run, "share_free", lambda *a: "the Swift share (2) is full")
    out = run()
    assert out["where"] == "imac" and gated and not sent, "the share is full: a gate builds it, no GitHub run"


def test_a_green_swift_try_the_ladder_fails_on_a_swift_rung_for_the_same_sha_is_one_alert(world):
    """Owner 12-18: a try is advice; when the real Swift rung disagrees with a green try on the same sha, a route may be lying."""
    journal.append("try", lane="lane-x", kind="compile", state="green", head="a" * 40, where="github")
    journal.append("try", lane="lane-x", kind="compile", state="green", head="b" * 40, where="imac")
    journal.append("check", head="a" * 40, ok=False, failed="build")
    journal.append("check", head="b" * 40, ok=False, failed="guards")  # not a Swift rung: no word
    journal.append("check", head="c" * 40, ok=False, failed="build")  # no try of it
    assert try_run.lies_when_due() == ["a" * 40 + ":compile"]
    alerts = [r for r in journal.read() if r["event"] == "alert"]
    assert len(alerts) == 1 and "github" in alerts[0]["what"] and "aaaaaaaaa" in alerts[0]["what"] and alerts[0]["step"] == "try-lies"
    assert try_run.lies_when_due() == [], "never twice"


def test_a_red_swift_tests_try_lists_only_the_failed_cases_never_the_steps_echoed_grep_or_an_app_log_line():
    """2026-12-19 ~02:00: a Swift try's `failed` held the issues step's own command (echoed in cyan, with ANSI codes) and an app log
    line that only mentioned an error. Only the `Failing tests:` ids and the issues group's issue lines are reds."""
    p = "swift\tSwift unit tests\t2026-12-19T05:58:00.0Z "
    log = "\n".join(p + ln for ln in [
        "\x1b[36;1mecho \"::group::issues\"; grep -E \"recorded an issue|: error: |XCTAssert|✘ Test \" \"$RUNNER_TEMP/tests.log\" | head -n 300 || true\x1b[0m",
        "2026-12-19 05:57:56.548347+0000 Fichero[12058:36832] [CitationStore] Citations fetch failed: underlying error: DecodingError",
        "Failing tests:",
        "\tUsersStoreSpliceTests.inviteSplice()",
        "",
        "** TEST EXECUTE FAILED **",
        "##[group]issues",
        "✘ Test \"createInvite appends the minted invite\" recorded an issue at UsersStoreSpliceTests.swift:78:6: Caught error",
        "/w/fichero/Tests/A.swift:60: error: -[FicheroTests.ATests testX] : failed - nope",
        "##[endgroup]",
        "##[error]Process completed with exit code 65.",
    ]) + "\n"

    class H:
        def jobs(self, run_id):
            return [{"id": 1, "name": "Swift (tests)", "conclusion": "failure"}]

        def failed_log(self, run_id, job_id):
            return log
    got = [f["test"] for f in try_run.details(H(), 5, "swift-tests")]
    assert got == ["UsersStoreSpliceTests.inviteSplice()",
                   "✘ Test \"createInvite appends the minted invite\" recorded an issue at UsersStoreSpliceTests.swift:78:6: Caught error",
                   "/w/fichero/Tests/A.swift:60: error: -[FicheroTests.ATests testX] : failed - nope"]
    assert not [g for g in got if "\x1b" in g or "grep" in g or "CitationStore" in g]


def test_a_try_with_100_failures_and_one_huge_line_is_bounded_keeps_50_ids_a_count_and_the_log_path():
    """output-budget (#8216): one character budget for what a worker is shown."""
    failed = [{"test": f"fichero-server/test_x.py::test_{i}", "error": "E" * 250, "job": "tests"} for i in range(100)]
    failed[3]["error"] = "X" * 100_000
    text = try_run.report({"state": "red", "failed": failed}, "/state/try-lane.json")
    assert len(text) <= try_run.OUTPUT_CHARS
    assert all(f"FAILED fichero-server/test_x.py::test_{i}" in text for i in range(try_run.MAX_NAMES)), "the first 50 failing ids survive"
    assert "... and 50 more failing" in text and "test_50" not in text, "then a count"
    assert text.endswith("full text: /state/try-lane.json]"), "the log path is on the last line"
    small = try_run.report({"state": "red", "failed": failed[:2]}, "/state/try-lane.json")
    assert len(small) <= try_run.OUTPUT_CHARS and "FAILED fichero-server/test_x.py::test_0 - EEE" in small


def test_bound_cuts_long_lines_and_names_the_log_for_the_lines_it_left_out():
    text = try_run.bound("\n".join(["first error", "y" * 50_000, *[f"line {i}" for i in range(2000)]]), "/tmp/full.txt")
    assert len(text) <= try_run.OUTPUT_CHARS and text.startswith("first error\n" + "y" * try_run.LINE_CHARS + " ... [50000 characters]")
    assert text.endswith("full text: /tmp/full.txt]") and try_run.bound("a\nb", "/x") == "a\nb"


def test_review_findings_fed_to_a_worker_share_the_budget_and_keep_the_full_text_in_a_file(tmp_path, monkeypatch):
    from fichero_builder import queue
    monkeypatch.setattr(journal, "STATE", tmp_path)
    findings = "\n".join(["fichero-server/a.py:1 first problem", "z" * 90_000, *[f"finding {i}" for i in range(500)]])
    text = queue.fix_text("1.1", "stage review", findings)
    assert len(text) < try_run.OUTPUT_CHARS + 1500 and "first problem" in text
    [full] = tmp_path.glob("findings-1.1.txt")
    assert full.read_text() == findings and str(full) in text


def _answers(monkeypatch, **res):
    monkeypatch.setattr(try_run, "wait_result", lambda st, lane, head, t, **kw: {"head": head, **res})


def test_worker_swift_test_dispatches_to_github_by_default_and_maps_the_result(world, monkeypatch):
    """local.worker.swift-on-github (#8426): the step's Swift run goes to swift.yml; green 0, red 1, no answer 2."""
    sent, ran_local = [], []
    monkeypatch.setattr(try_run, "request", lambda w, s, lane, kind, args, land="": sent.append((lane, kind, args)) or "")
    for res, rc in (({"ok": True, "run_url": "https://x/runs/1"}, 0), ({"ok": False, "run_url": "https://x/runs/2"}, 1), ({"ok": None}, 2)):
        _answers(monkeypatch, **res)
        got, msg = try_run.worker_swift_test(world["wt"], world["state"], "x", ["FicheroTests/AppSourceTests"], "integration", 5, lambda: ran_local.append(1) or (0, "local"))
        assert got == rc, msg
    assert sent[0] == ("x", "swift-tests", ["FicheroTests/AppSourceTests"]) and not ran_local, "GitHub by default: the runner path is not touched"


def test_worker_swift_test_falls_back_to_the_runner_path_when_github_is_unavailable(world, monkeypatch):
    monkeypatch.setattr(try_run, "request", lambda *a, **k: "")
    for res in ({"fell_back": "local", "why": "share is full"}, {"state": "none", "why": "Swift tries' share is full", "ok": None}):
        _answers(monkeypatch, **res)
        assert try_run.worker_swift_test(world["wt"], world["state"], "x", ["FicheroTests/A"], "integration", 5, lambda: (1, "local red")) == (1, "local red")
    monkeypatch.setattr(try_run, "request", lambda *a, **k: "could not bundle")
    assert try_run.worker_swift_test(world["wt"], world["state"], "x", ["FicheroTests/A"], "integration", 5, lambda: (0, "local green")) == (0, "local green")


def test_worker_swift_test_local_flag_keeps_the_old_path_and_refuses_a_bad_suite(world, monkeypatch):
    def never(*a, **k):
        raise AssertionError("--local never asks GitHub")
    monkeypatch.setattr(try_run, "request", never)
    assert try_run.worker_swift_test(world["wt"], world["state"], "x", ["FicheroTests/A"], "integration", 5, lambda: (0, "local"), local_only=True) == (0, "local")
    assert try_run.worker_swift_test(world["wt"], world["state"], "x", ["not a suite"], "integration", 5, lambda: (0, "local"))[0] == 2


def _swift_run(world):
    return try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "swift-tests", ("FicheroTests/A",)), h=Hosted(),
                           scan=_clean, sleep=lambda s: None)


@pytest.fixture
def infra(monkeypatch):
    """local.worker.swift-infra-fallback (#8422): GitHub answers infra; a gate answers green on the iMac; the infra window starts empty."""
    monkeypatch.setattr(try_run, "INFRA_AT", [])
    state = {"github": {"state": "none", "run": 5, "infra": True, "why": "infra: swift.yml run 5: the job was not acquired by Runner"}, "sent": [], "gated": []}
    monkeypatch.setattr(actions, "fetch_swift", lambda *a, **k: state["sent"].append(1) or state["github"])
    monkeypatch.setattr(try_run, "gate_route", lambda *a: state["gated"].append(1) or ({"state": "green"}, "imac"))
    return state


def test_an_infra_result_from_github_reruns_at_once_on_a_builders_runner_and_says_so(world, infra):
    out = _swift_run(world)
    assert out["state"] == "green" and out["ok"] is True and out["where"] == "imac" and infra["gated"]
    assert out["why"] == "GitHub infra, rerun on imac"


def test_after_n_infra_results_in_an_hour_the_default_dispatch_skips_github_and_a_github_success_switches_back(world, infra):
    for _ in range(try_run.INFRA_SWITCH_N):
        _swift_run(world)
    assert len(infra["sent"]) == try_run.INFRA_SWITCH_N
    infra["sent"].clear(), infra["gated"].clear()
    out = _swift_run(world)
    assert not infra["sent"] and infra["gated"] and out["where"] == "imac", "switched: GitHub is not asked"
    assert [r for r in journal.read() if r["event"] == "try-switch"], "a report-only journal row says so"
    try_run.INFRA_AT.clear()  # the hour has passed; GitHub is tried again and succeeds
    infra["github"] = {"state": "green", "run": 8}
    infra["gated"].clear()
    assert _swift_run(world)["where"] == "github" and try_run.INFRA_AT == [] and not infra["gated"]
    infra["sent"].clear()
    _swift_run(world)
    assert infra["sent"], "back on GitHub"


def test_a_worker_swift_test_whose_github_answer_is_infra_runs_on_the_runner_path_and_the_message_says_so(world, monkeypatch):
    monkeypatch.setattr(try_run, "request", lambda *a, **k: "")
    _answers(monkeypatch, state="none", ok=None, infra=True, why="not run: infra: swift.yml run 5: the job was not acquired by Runner")  # what run_one writes
    rc, msg = try_run.worker_swift_test(world["wt"], world["state"], "x", ["FicheroTests/A"], "integration", 5, lambda: (0, "local green"))
    assert rc == 0 and msg.startswith("GitHub infra, rerun on the builder's runner") and "local green" in msg


def test_an_infra_result_with_no_gate_free_is_written_not_run_with_the_infra_flag_and_a_window_count(world, infra, monkeypatch):
    """#8422: run_one writes `not run: infra: ...`; the flag, not the why prefix, tells the worker it was GitHub's fault."""
    monkeypatch.setattr(try_run, "gate_route", lambda *a: (None, ""))
    monkeypatch.setattr(try_run, "INFRA_AT", [-1e9, -1e9])  # two old entries outside the hour are not counted
    out = _swift_run(world)
    assert out["state"] == "none" and out["infra"] is True and out["why"].startswith("not run: infra:")


def _try_args(world, **kw):
    import argparse
    base = dict(tests=["fichero-server/test_x.py"], guards=[], compile=False, swift_tests=None, lane="lane-x", root=str(world["wt"]),
                state=str(world["state"]), wait_min=60.0, collect=False)
    return argparse.Namespace(**{**base, **kw})


def test_builder_try_returns_early_with_the_try_id_under_the_shell_cap_and_collect_returns_the_stored_result(world, monkeypatch, capsys):
    """#8256: a worker's shell ends a command at 10 min: the wait is capped at 9 min, `STILL RUNNING` names the try, and `--collect`
    sends nothing and returns the result the loop wrote meanwhile."""
    from fichero_builder import __main__ as m
    waits, sent = [], []
    monkeypatch.setattr(try_run, "request", lambda *a: sent.append(a) or "")
    monkeypatch.setattr(try_run, "wait_result", lambda state, lane, head, timeout_s, **k: waits.append(timeout_s) or None)
    assert m._try(_try_args(world)) == 2
    assert waits == [try_run.WAIT_MAX_MIN * 60] and try_run.WAIT_MAX_MIN * 60 <= 540
    out = capsys.readouterr().out
    assert f"STILL RUNNING: try {world['head'][:9]}" in out and "builder try --collect" in out
    stored = {"head": world["head"], "ok": True, "kind": "tests", "results": []}
    monkeypatch.setattr(try_run, "wait_result", lambda state, lane, head, timeout_s, **k: stored)
    monkeypatch.setattr(try_run, "report", lambda res, log="": "REPORT")
    assert m._try(_try_args(world, tests=[], collect=True)) == 0
    assert len(sent) == 1, "--collect sent no second request"
    assert "REPORT" in capsys.readouterr().out


def test_a_collected_try_that_fell_back_runs_the_original_args_and_collect_with_a_kind_is_refused(world, monkeypatch, capsys):
    """A fell-back result keeps the request's args: `--collect` runs those, never an empty list (a guards try would be green having run nothing)."""
    from fichero_builder import __main__ as m
    ran = []
    stored = {"head": world["head"], "kind": "guards", "args": ["check_a"], "ok": None, "fell_back": "local", "why": "share full"}
    monkeypatch.setattr(try_run, "wait_result", lambda state, lane, head, timeout_s, **k: stored)
    monkeypatch.setattr(try_run, "run_local", lambda root, kind, args, python: ran.append((kind, args)) or 0)
    assert m._try(_try_args(world, tests=[], collect=True)) == 0
    assert ran == [("guards", ["check_a"])]
    assert m._try(_try_args(world, collect=True)) == 2 and "REFUSED" in capsys.readouterr().out and len(ran) == 1


@pytest.mark.parametrize("kind,args", [("tests", ("fichero-server/test_x.py",)), ("guards", ("check_x",))])
@pytest.mark.parametrize("conclusion", ["cancelled", "timed_out"])
def test_cancelled_run_writes_result_not_silence(world, kind, args, conclusion):
    """local.try.always-a-verdict (#8489): a run GitHub cancelled or timed out is a result the worker reads, never a wait for nothing."""
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, kind, args), h=Hosted(conclusion=conclusion), scan=_clean)
    stored = json.loads(try_run.paths(world["state"], "lane-x")[1].read_text())
    assert stored["head"] == world["head"] and stored["state"] == got["state"] == "cancelled" and stored["infra"] is True
    assert stored["run_url"].endswith("/actions/runs/77") and conclusion in stored["why"]
    assert try_run.report(stored).startswith("CANCELLED: https://github.com/")


def test_a_try_the_loop_lost_in_a_restart_gets_a_cancelled_result_that_collect_reads(world):
    req = _ask(world)
    req_path = try_run.paths(world["state"], "lane-x")[0]
    req_path.replace(req_path.with_suffix(".taken"))  # taken by a loop that has since restarted: no thread runs it
    assert try_run.tick(str(world["engine"]), lambda b: "", world["state"]) == []
    got = try_run.wait_result(world["state"], "lane-x", req["head"], 1)
    assert got and got["state"] == "cancelled" and got["infra"] is True and "restarted" in got["why"]
    assert not req_path.with_suffix(".taken").exists(), "written once"


def test_a_taken_try_whose_thread_still_runs_or_that_has_its_result_is_left(world, monkeypatch):
    gate = threading.Event()
    monkeypatch.setattr(try_run, "run_one", lambda *a, **k: gate.wait(5))
    _ask(world)
    assert try_run.tick(str(world["engine"]), lambda b: "", world["state"]) == ["lane-x"]
    assert try_run.tick(str(world["engine"]), lambda b: "", world["state"]) == []
    assert not try_run.paths(world["state"], "lane-x")[1].exists(), "a live try is never answered for it"
    gate.set()


def test_a_swift_try_waits_at_most_twenty_five_minutes(world, monkeypatch):
    seen = []
    monkeypatch.setattr(actions, "fetch_swift", lambda repo, head, branch, land, mode, only, timeout_s, h=None: seen.append(timeout_s) or {"state": "green", "run": 77})
    try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "swift-tests", ("FicheroTests/Suite",)), h=Hosted(), scan=_clean)
    assert seen == [try_run.SWIFT_CAP_MIN * 60] and try_run.SWIFT_CAP_MIN <= 25


def test_gate_route_skips_host_marked_down(world, monkeypatch):
    """local.runners.host-down-skip (#8489): after one ssh timeout a host is skipped for check_tool.HOST_DOWN_S, then tried once again."""
    from fichero_builder import runner_prep
    cfg = check_tool.Config(worker_test_remote="m4:~/g", build_remotes=("imac:~/fichero-gate",), swift_tests=("build-tool", "-scheme", "S"))
    seen = []
    monkeypatch.setattr(check_tool, "_remote_build", lambda tree, c, cmd, name, **k: seen.append(c.build_remote) or {"ok": True, "results": [{}]})
    runner_prep.note_host("m4", {"runner": "m4:~/g", "reachable": False, "detail": "ssh m4: timed out after 30 s"})
    assert try_run.gate_route(str(world["engine"]), world["head"], str(world["pinned"]), "compile", [], cfg) == ({"state": "green"}, "imac")
    assert seen == ["imac:~/fichero-gate"], "the host marked down is not tried"
    check_tool._hosts_down().write_text(json.dumps({"m4": time.time() - check_tool.HOST_DOWN_S}))  # its window is over: one try again
    try_run.gate_route(str(world["engine"]), world["head"], str(world["pinned"]), "compile", [], cfg)
    assert seen[1:] == ["m4:~/g"]
    runner_prep.note_host("m4", {"runner": "m4:~/g", "reachable": False, "detail": "no route to host"})
    assert not check_tool._host_marked("m4"), "only a timeout marks a host down"


class InputsHosted(Hosted):
    def dispatch(self, ref, inputs=None, workflow=None):
        super().dispatch(ref, inputs, workflow)
        self.inputs = dict(inputs)


def test_a_guards_try_runs_the_branchs_own_guard_scripts_and_the_land_gate_keeps_the_pinned_ones(world):
    """local.try.guards-from-branch (#8487): a try judges the branch by its own check paths, so a guard the step adds or changes runs
    as the branch has it. The workflow file still comes from the pinned ref; the land gate's guards keep the pinned overlay."""
    h = InputsHosted()
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "guards", ("check_x",)), h=h, scan=_clean)
    assert got["state"] == "green"
    assert h.inputs["head"] == h.inputs["pinned"] == world["head"], "the overlay is the head's own: the branch's guard scripts"
    assert ("dispatch", actions.GUARDS_WORKFLOW, actions.GUARDS_REF) in h.calls
    pushed = [c for c in h.calls if c[0] == "push" and c[2] == actions.GUARDS_REF]
    assert pushed and pushed[0][1] != world["head"], "guards.yml itself is the pinned copy's, never the branch's"
    gate = InputsHosted()
    actions.fetch_guards(".", "a" * 40, "lane-x", "b" * 40, ["check_x"], 30, h=gate)
    assert gate.inputs["pinned"] == "b" * 40, "the land gate's guards are judged by the pinned check paths"


def test_a_guards_run_that_failed_in_set_up_or_whose_every_red_guard_timed_out_is_a_runner_fault_not_a_red(world):
    """#8324: 28 of 52 hosted Guards runs failed on 2026-12-21; a set-up step or a timeout is the runner's, so the worker is not told it is red."""
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "guards", ("check_a",)), h=RedHosted({77: _log("== check_a", "check_a timed out after 60 s", "GUARD check_a red")}), scan=_clean)
    assert got["state"] == "none" and got["ok"] is None and "timed out" in got["fault"] and "run `builder-try` again" in got["why"], "the fallback switch is off: not red, not run locally"
    (world["pinned"] / "harness.toml").write_text("[ci]\nmax_concurrent = 20\ntry_share = 8\ntry_wait_s = 30\ntry_local_fallback = true\n")

    class SetupRed(RedHosted):
        def jobs(self, run_id):
            return [{"id": 5, "name": "guards", "conclusion": "failure", "steps": [{"name": "Install the engine", "conclusion": "failure"}, {"name": "Guards", "conclusion": ""}]}]
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "guards", ("check_a",)), h=SetupRed({}), scan=_clean)
    assert got["state"] == "fell-back" and got["fell_back"] == "local" and got["ok"] is None and "Install the engine" in got["fault"] and "failed" not in got
    h = RedHosted({77: _log("== check_a", "check_a timed out after 60 s", "GUARD check_a red")})
    got = try_run.run_one(str(world["engine"]), lambda base: str(world["pinned"]), world["state"], _ask(world, "guards", ("check_a",)), h=h, scan=_clean)
    assert got["state"] == "fell-back" and got["ok"] is None and "timed out" in got["fault"] and "failed" not in got
