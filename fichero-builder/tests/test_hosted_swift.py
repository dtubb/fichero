"""local.throughput.hosted-swift-beside-the-macs: the hosted Swift check, with a faked `gh` (no network) and a fake clock."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from fichero_builder import check_tool, ci, hosted_swift, journal

SHA = "a" * 40


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


class FakeGh:
    """`run(argv)` for ci.Hosted: records every call; `jobs` is a list of job lists, one per read (the last repeats)."""

    def __init__(self, jobs, summaries=None, shows_run=True, download_rc=0):
        self.calls, self.jobs, self.summaries, self.shows_run, self.download_rc = [], jobs, summaries or {}, shows_run, download_rc
        self.reads = 0

    def __call__(self, argv):
        self.calls.append(argv)
        if argv[:3] == ["gh", "workflow", "run"]:
            return 0, ""
        if argv[:2] == ["gh", "api"] and "/runs?event=workflow_dispatch" in argv[2]:
            runs = [{"id": 77, "display_title": hosted_swift.run_title(SHA), "status": "queued", "conclusion": None}] if self.shows_run else []
            return 0, json.dumps({"workflow_runs": runs})
        if argv[:2] == ["gh", "api"] and argv[2].endswith("/runs/77/jobs?per_page=100"):
            js = self.jobs[min(self.reads, len(self.jobs) - 1)]
            self.reads += 1
            return 0, json.dumps({"jobs": js})
        if argv[:3] == ["gh", "run", "download"]:
            if self.download_rc:
                return 1, "no artifacts"
            for n, s in self.summaries.items():
                d = Path(argv[argv.index("-D") + 1]) / f"result-{n}"
                d.mkdir(parents=True)
                (d / f"summary-{n}.json").write_text(json.dumps(s))
            return 0, ""
        raise AssertionError(argv)


def job(name, status="completed", conclusion="success"):
    return {"id": hash(name) % 1000, "name": name, "status": status, "conclusion": conclusion, "labels": ["xcode-27"], "steps": []}


DONE = [job("build (once)")] + [job(f"shard {i}") for i in range(4)]


def summary(failures=(), total=2000):
    return {"result": "Failed" if failures else "Passed", "totalTestCount": total, "testFailures": [{"testIdentifierString": f} for f in failures]}


def go(gh, known=(), wait_s=3600.0, clock=None):
    clock = clock or Clock()
    h = ci.Hosted(ci.Cfg(repo="o/r"), ".", run=gh)
    return hosted_swift.check(h, SHA, "hosted-swift/t1", known, dispatch_ref="integration", wait_s=wait_s, clock=clock, sleep=clock.sleep)


def test_it_dispatches_the_workflow_on_the_candidate_with_its_ref_and_reads_a_green_run():
    gh = FakeGh([[job("build (once)", "in_progress", "")], DONE], {i: summary() for i in range(4)})
    res = go(gh)
    assert ["gh", "workflow", "run", "swift-shards.yml", "--ref", "integration", "-f", f"sha={SHA}", "-f", "ref=hosted-swift/t1"] in gh.calls
    assert res["state"] == "green" and res["tests"] == 8000 and res["run_id"] == "77"


def test_a_case_on_the_known_reds_list_is_subtracted_in_any_spelling_and_a_new_one_is_red():
    sums = {0: summary(["FooTests/testOld()"]), 1: summary(["BarTests/testNew()"]), 2: summary(), 3: summary()}
    res = go(FakeGh([DONE], sums), known={"FooTests.testOld", "-[Mod.Other test]"})
    assert res["state"] == "red" and res["new"] == ["BarTests/testNew()"] and res["known"] == ["FooTests/testOld()"]
    only_known = go(FakeGh([DONE], {0: summary(["FooTests/testOld()"]), 1: summary(), 2: summary(), 3: summary()}), known={"FooTests.testOld"})
    assert only_known["state"] == "green" and only_known["known"] == ["FooTests/testOld()"]


def test_a_queued_run_that_outlives_the_wait_is_a_wait_never_a_red():
    gh = FakeGh([[job("build (once)", "queued", "")]])
    res = go(gh, wait_s=600.0)
    assert res["state"] == "wait" and "queued" in res["detail"] and res["seconds"] >= 600
    assert hosted_swift.as_rung(res)[0] is None


def test_a_dispatch_that_never_shows_up_is_a_wait():
    res = go(FakeGh([DONE], shows_run=False), wait_s=3600.0)
    assert res["state"] == "wait" and "did not show up" in res["detail"] and res["seconds"] <= 330


def test_a_cancelled_job_a_failed_build_a_missing_shard_result_or_a_failed_download_are_errors_held_not_red():
    cancelled = DONE[:-1] + [job("shard 3", conclusion="cancelled")]
    assert go(FakeGh([cancelled], {i: summary() for i in range(4)}))["state"] == "error"
    assert go(FakeGh([[job("build (once)", conclusion="failure")]]))["state"] == "error"
    assert go(FakeGh([DONE], {i: summary(["X/y()"]) for i in range(3)}))["state"] == "error"  # three of four shards left a summary
    assert go(FakeGh([DONE], download_rc=1))["state"] == "error"
    for r in (go(FakeGh([DONE], download_rc=1)),):
        assert hosted_swift.as_rung(r)[0] is None


def test_the_rung_answer_names_the_new_cases_the_train_reads():
    ok, text = hosted_swift.as_rung({"state": "red", "detail": "run 77: 8000 tests", "new": ["BarTests/testNew()"]})
    assert ok is False and "Test Case 'BarTests/testNew()' failed" in text
    assert hosted_swift.as_rung({"state": "green", "detail": "run 77"})[0] is True


def test_busy_means_no_declared_mac_has_a_build_slot():
    assert hosted_swift.busy(["imac", "pro"], lambda m, k: False)
    assert not hosted_swift.busy(["imac", "pro"], lambda m, k: m == "pro")
    assert not hosted_swift.busy([], lambda m, k: False)


def test_the_hosted_swift_key_is_off_report_or_rung():
    assert ci.load({}).hosted_swift == "off"
    assert ci.load({"ci": {"hosted_swift": "rung"}}).hosted_swift == "rung"
    with pytest.raises(ValueError, match="hosted_swift"):
        ci.load({"ci": {"hosted_swift": "required"}})


def test_the_journal_row_says_whether_the_hosted_verdict_agreed_with_the_macs(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    res = {"state": "green", "run_id": "77", "seconds": 1200.0, "tests": 8000, "new": [], "known": ["a"], "detail": "x"}
    hosted_swift.journal_row(res, "t1", "report", True)
    row = [r for r in journal.read() if r.get("state") == "hosted-swift"][-1]
    assert row["agreed"] is True and row["mode"] == "report" and row["known"] == 1


def test_a_red_in_a_suite_the_train_did_not_select_is_outside_never_new():
    # the run covers the whole plan, the base reds only the train's selected suites: a red elsewhere is not judged
    sums = {0: summary(["FooTests/testNew()"]), 1: summary(["OtherTests/testBaseRed()"]), 2: summary(), 3: summary()}
    h = ci.Hosted(ci.Cfg(repo="o/r"), ".", run=FakeGh([DONE], sums))
    clock = Clock()
    res = hosted_swift.check(h, SHA, "integration", (), suites=["FicheroTests/FooTests"], dispatch_ref="integration", wait_s=3600.0,
                             clock=clock, sleep=clock.sleep)
    assert res["state"] == "red" and res["new"] == ["FooTests/testNew()"] and res["outside"] == ["OtherTests/testBaseRed()"]
    h = ci.Hosted(ci.Cfg(repo="o/r"), ".", run=FakeGh([DONE], {0: summary(["OtherTests/testBaseRed()"]), 1: summary(), 2: summary(), 3: summary()}))
    res = hosted_swift.check(h, SHA, "integration", (), suites=["FicheroTests/FooTests"], dispatch_ref="integration", wait_s=3600.0,
                             clock=clock, sleep=clock.sleep)
    assert res["state"] == "green" and res["new"] == [] and "1 outside the selected suites" in res["detail"]


def test_with_no_selection_the_whole_plan_is_judged():
    assert hosted_swift.judge(["OtherTests/testX()"], (), None) == (["OtherTests/testX()"], [], [])


def test_the_check_has_no_start_or_poll_parameter_and_download_no_pattern():
    import inspect
    assert not {"start_s", "poll_s"} & set(inspect.signature(hosted_swift.check).parameters)
    assert "pattern" not in inspect.signature(ci.Hosted.download).parameters


class YmlGh:
    """A `Hosted` stand-in for swift.yml's red-log read: one failed job with a log."""

    def __init__(self, log):
        self.log = log

    def jobs(self, run):
        return [{"id": 5, "conclusion": "failure", "name": "Swift (tests)"}]

    def failed_log(self, run, job):
        return self.log


@pytest.fixture
def yml(tmp_path, monkeypatch):
    """via_swift_yml with the scan, the tree and the dispatch faked; returns (calls, set_scan, set_got)."""
    from fichero_builder import actions, check_tool, push_gate
    monkeypatch.setattr(journal, "STATE", tmp_path)
    calls = {"fetch": [], "scan": {"gitleaks_clean": True}, "got": {"state": "green", "run": 9}}
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tmp_path / "t"))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a: None)
    monkeypatch.setattr(push_gate, "gitleaks_scan", lambda *a: calls["scan"])
    monkeypatch.setattr(check_tool, "push_blocker", lambda *a: "")
    monkeypatch.setattr(actions, "fetch_swift", lambda *a, **k: calls["fetch"].append(a) or calls["got"])
    return calls


CFG = check_tool.Config(swift_test_target="FicheroTests", swift_test_dir="fichero/Tests/Unit")


def _yml(sel, known=(), h=None):
    return hosted_swift.via_swift_yml(".", ".", "t1", "b" * 40, SHA, "integration", sel, known, CFG, h=h)


def test_a_trains_swift_rung_on_swift_yml_runs_the_trains_own_selection_from_the_land_branch_like_with_like(yml):
    """local.train.swift-rung-also-on-github: the same -only-testing ids as the Mac, never the whole plan when the Mac ran a selection."""
    res = _yml(["FicheroTests/B", "FicheroTests/A"])
    assert res["state"] == "green" and res["workflow"] == "swift.yml" and res["selection"] == ["FicheroTests/A", "FicheroTests/B"]
    a = yml["fetch"][0]
    assert a[1] == SHA and a[2] == "train-t1" and a[3] == "integration" and a[4] == "tests" and a[5] == ["FicheroTests/A", "FicheroTests/B"]
    assert _yml(None)["selection"] == "whole" and yml["fetch"][-1][5] == [], "the Mac ran the whole plan: so does GitHub"


def test_a_trains_candidate_goes_to_github_only_after_a_clean_gitleaks_scan_and_an_id_swift_yml_refuses_is_not_run(yml):
    yml["scan"] = {"gitleaks_clean": False, "stdout_tail": "leak"}
    res = _yml(["FicheroTests/A"])
    assert res["state"] == "wait" and "not pushed" in res["detail"] and not yml["fetch"], "fail closed: nothing pushed"
    yml["scan"] = {"gitleaks_clean": True}
    res = _yml(["FicheroUITests/A"])
    assert res["state"] == "wait" and "FicheroTests ids only" in res["detail"] and not yml["fetch"]


def test_a_red_swift_yml_run_judges_only_new_cases_and_a_disagreement_with_the_mac_is_an_alert(yml):
    yml["got"] = {"state": "red", "run": 9}
    log = "Failing tests:\n\tATests.testOld()\n\tATests.testNew()\n\n** TEST EXECUTE FAILED **\n"
    res = _yml(["FicheroTests/ATests"], known=["ATests/testOld()"], h=YmlGh(log))
    assert res["state"] == "red" and res["new"] == ["ATests.testNew()"] and res["known"] == ["ATests.testOld()"]
    hosted_swift.journal_row(res, "t1", "report", True)
    row = [r for r in journal.read() if r.get("state") == "hosted-swift"][-1]
    assert row["agreed"] is False and row["workflow"] == "swift.yml" and row["selection"] == ["FicheroTests/ATests"]
    alerts = [r for r in journal.read() if r["event"] == "alert"]
    assert len(alerts) == 1 and alerts[0]["step"] == "hosted-swift" and "run 9" in alerts[0]["what"]
    res = _yml(["FicheroTests/ATests"], known=["ATests/testOld()", "ATests.testNew"], h=YmlGh(log))
    assert res["state"] == "green", "every failing case is a known base red: green, as the Mac judges it"


def test_one_trains_swift_yml_run_at_a_time(yml):
    hosted_swift._YML_BUSY.acquire()
    try:
        res = _yml(["FicheroTests/A"])
    finally:
        hosted_swift._YML_BUSY.release()
    assert res["state"] == "wait" and "in flight" in res["detail"] and not yml["fetch"]


def test_the_hosted_swift_key_takes_report_yml():
    assert ci.load({"ci": {"hosted_swift": "report-yml"}}).hosted_swift == "report-yml"


class _CacheFault:
    """A host whose swift.yml runs end `failure`, each with the given failed step name."""
    def __init__(self, steps_by_run):
        self.steps_by_run, self.n, self.reruns, self.pushed = list(steps_by_run), 0, [], []

    def push(self, head, ref):
        return ""

    def dispatch(self, ref, inputs, workflow=None):
        self.key = inputs["key"]

    def runs(self, workflow):
        return [{"id": 5, "title": f"swift {self.key}", "status": "completed", "conclusion": "failure" if self.steps_by_run[min(self.n, len(self.steps_by_run) - 1)] else "success"}]

    def jobs(self, run_id):
        bad = self.steps_by_run[min(self.n, len(self.steps_by_run) - 1)]
        names = ["Select Xcode", "DerivedData and SwiftPM cache", "Build (scheme Dev Local, macOS)"]
        return [{"id": 1, "name": "swift", "conclusion": "failure", "steps": [{"name": n, "conclusion": "failure" if n == bad else "success"} for n in names]}]

    def annotations(self, job_id):
        return []

    def rerun_failed(self, run_id):
        self.reruns.append(run_id)
        self.n += 1


def _fetch(h):
    from fichero_builder import actions
    return actions.fetch_swift(".", "a" * 40, "lane", "integration", "compile", [], 600, h=h, clock=lambda: 0.0, sleep=lambda s: None)


def test_a_swift_run_that_fails_before_its_build_step_is_rerun_once_and_then_infra_never_a_red():
    """#8309: the cache step failing means no compiler ran: one rerun, and a second failure there is state none, not red."""
    h = _CacheFault(["DerivedData and SwiftPM cache", "DerivedData and SwiftPM cache"])
    got = _fetch(h)
    assert got["state"] == "none" and got["why"].startswith("infra:") and h.reruns == [5]


def test_a_swift_run_whose_rerun_after_a_cache_fault_goes_green_is_green_and_a_build_failure_is_still_red():
    h = _CacheFault(["DerivedData and SwiftPM cache", ""])
    assert _fetch(h)["state"] == "green" and h.reruns == [5]
    h = _CacheFault(["Build (scheme Dev Local, macOS)"])
    assert _fetch(h)["state"] == "red" and h.reruns == []


def test_ten_agreements_make_it_decide_and_one_disagreement_returns_it_to_report(tmp_path, monkeypatch):
    """ci.hosted-decides-after-agreement: swift-tests report rows; the hosted verdict decides after 10 agreeing rows, none disagreeing in the last 10."""
    monkeypatch.setattr(journal, "STATE", tmp_path)
    alerts = []
    monkeypatch.setattr("fichero_builder.queue.alert", lambda *a, **k: alerts.append(a))
    res = {"state": "green", "run_id": "77", "seconds": 1.0, "tests": 5, "new": [], "known": [], "detail": "x"}
    assert not hosted_swift.deciding()
    for i in range(9):
        hosted_swift.journal_row(res, f"t{i}", "report", True)
    assert not hosted_swift.deciding(), "nine agreements are not ten"
    hosted_swift.journal_row(res, "t9", "report", True)
    assert hosted_swift.deciding()
    hosted_swift.journal_row(res, "d", "decide")  # a deciding run has no Mac verdict: it neither counts nor breaks the streak
    assert hosted_swift.deciding()
    hosted_swift.journal_row(res, "t10", "report", False)
    assert not hosted_swift.deciding() and len(alerts) == 1, "one disagreement: back to report, and an alert"
    for i in range(9):
        hosted_swift.journal_row(res, f"u{i}", "report", True)
    assert not hosted_swift.deciding(), "the disagreement is still inside the last ten"
    hosted_swift.journal_row(res, "u9", "report", True)
    assert hosted_swift.deciding()


def _candidate_tree(tmp_path):
    """The candidate's scratch tree (the fixture's fake `_scratch_tree` returns tmp_path/t): one suite with one test, as the incident had."""
    d = tmp_path / "t/fichero/Tests/Unit/general"
    d.mkdir(parents=True)
    (d / "ModelTests.swift").write_text("struct ModelComparisonHistoryLoadTests {\n    func retriesAfterAFailure() async {}\n}\n")


def test_a_bare_case_id_is_mapped_to_the_built_target_that_declares_it_in_the_candidates_tree_and_dispatched(yml, tmp_path):
    """local.train.swift-ids-mapped-for-github (#8638): a bare id goes to swift.yml as FicheroTests/Suite/test; the suite is read from the
    candidate's tree (repo "." holds no such file), so a suite the batch adds counts."""
    _candidate_tree(tmp_path)
    want = "FicheroTests/ModelComparisonHistoryLoadTests/retriesAfterAFailure"
    for spelling in ("ModelComparisonHistoryLoadTests.retriesAfterAFailure()", "ModelComparisonHistoryLoadTests/retriesAfterAFailure"):
        res = _yml([spelling])
        assert res["state"] == "green" and res["selection"] == [want], res
        assert yml["fetch"][-1][5] == [want], "dispatched with the mapped id, not the bare one"


def test_an_id_no_built_target_declares_is_refused_at_once_and_named_before_any_push(yml, tmp_path):
    """#8638: a target swift.yml does not build, or a case no Swift file declares, is refused before the gitleaks scan and the dispatch."""
    _candidate_tree(tmp_path)
    yml["scan"] = {"gitleaks_clean": False, "stdout_tail": "must not be reached"}
    for named in ("NoSuchTests.testGone()", "FicheroCoreTests/FooTests", "ModelComparisonHistoryLoadTests.noSuchTest()"):
        res = _yml([named])
        assert res["state"] == "wait" and named in res["detail"] and "not pushed" not in res["detail"], res
        assert not yml["fetch"], "nothing dispatched"


@pytest.mark.parametrize("hosted_state, agreed, alerts", [("green", True, 0), ("red", False, 1)])
def test_a_whole_train_swift_rung_on_report_yml_decides_on_the_mac_never_waits_for_github_and_journals_one_report_row(tmp_path, monkeypatch, hosted_state, agreed, alerts):
    """local.train.swift-rung-also-on-github (#8737): the real train rung with the Mac green and `report-yml`: the rung returns on the
    Mac's verdict while the swift.yml run is still going; once released, its run journals one `report` row (agreed or not) and a
    disagreement is one alert."""
    import subprocess
    import threading
    import time

    from fichero_builder import queue, train
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / "r"
    r.mkdir()

    def g(*a):
        return subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
    (r / "harness.toml").write_text('[check]\nswift_tests = ["xb", "test"]\nbuild_remote = "imac:~/g"\nbuild_remotes = ["imac:~/g"]\nremote = ["imac:~/g"]\n[ci]\nhosted_swift = "report-yml"\n')
    g("init", "-q", "-b", "integration")
    g("add", ".")
    g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    pinned = tmp_path / "pinned"
    subprocess.run(["git", "clone", "-q", str(r), str(pinned)], check=True)
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False, rows_only=False: cfg)
    monkeypatch.setattr(check_tool, "contract_types", lambda *a: None)
    monkeypatch.setattr(check_tool, "swift_affected", lambda tree, files, cfg, types=None: ["FicheroTests/ATests"])
    monkeypatch.setattr(check_tool, "swift_tests", lambda tree, cfg, only=(), timeout_s=None: {"ok": True, "skipped": False, "results": [], "stdout_tail": "** TEST SUCCEEDED **"})
    alerted, asked, release = [], [], threading.Event()
    monkeypatch.setattr(queue, "alert", lambda *a, **k: alerted.append(a))

    def yml(repo, pin, tid, b, cand, land, sel, known, cfg, h=None, wait_s=0):
        asked.append(sel)
        assert release.wait(30), "the test never released the hosted run"
        return {**hosted_swift.empty(hosted_state, f"swift.yml run 7: {hosted_state}"), "workflow": "swift.yml", "selection": sel, "run_id": 7,
                "new": [] if hosted_state == "green" else ["ATests.testNew()"]}
    monkeypatch.setattr(hosted_swift, "via_swift_yml", yml)
    rung = train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1]
    ok, said = rung("swift-tests", base)
    assert ok is True, said
    assert not [x for x in journal.read() if x.get("state") == "hosted-swift"], "the rung returned before the hosted run finished"
    release.set()
    deadline = time.time() + 30
    while time.time() < deadline and not ([x for x in journal.read() if x.get("state") == "hosted-swift"] and len(alerted) >= alerts):  # the alert follows the row
        time.sleep(0.05)  # poll: ok
    (row,) = [x for x in journal.read() if x.get("state") == "hosted-swift"]
    assert asked == [["FicheroTests/ATests"]] and row["mode"] == "report" and row["workflow"] == "swift.yml"
    assert row["local"] is True and row["agreed"] is agreed and len(alerted) == alerts
