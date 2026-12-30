"""#8091: a train's whole-tests on hosted Linux, report-only; #9171: the rung mode (hosted_whole.py, [ci].hosted_whole)."""
from __future__ import annotations

import pytest

from fichero_builder import actions, check_tool, ci, hosted_whole, journal, push_gate

CAND, BASE, PIN = "c" * 40, "b" * 40, "p" * 40


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    pinned = tmp_path / "pinned"
    pinned.mkdir()
    (pinned / "harness.toml").write_text('[ci]\nhosted_whole = "report"\nstart_min = 1\nwait_min = 2\n')
    monkeypatch.setattr(hosted_whole, "REPORTED", set())
    trees, sent = [], []
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda repo, head, pinned, cfg, overlay=True: trees.append(("made", head)) or "/tree")
    monkeypatch.setattr(check_tool, "drop_tree", lambda repo, tree: trees.append(("dropped", tree)))
    monkeypatch.setattr(check_tool, "_lines", lambda root, *a: [PIN])
    monkeypatch.setattr(actions, "fetch_python", lambda *a, **k: sent.append(a) or {"state": "green", "run": 77})
    monkeypatch.setattr(push_gate, "gitleaks_scan", lambda root, since, head, cfg: {"ok": True, "gitleaks_clean": True})
    monkeypatch.setattr(check_tool, "push_blocker", lambda root, pinned, since, head, scan: "" if (scan or {}).get("gitleaks_clean") else "no clean scan")
    return {"pinned": pinned, "trees": trees, "sent": sent}


class Deferred:
    """A thread factory that holds the target until the test runs it: the train's rung must return without it."""

    def __init__(self):
        self.jobs = []

    def __call__(self, target, args, name, daemon):
        self.jobs.append((target, args))
        return self

    def start(self):
        pass

    def run(self):
        for target, args in self.jobs:
            target(*args)


def _beside(world, local, tid="t1", dirs=("fichero-builder/tests", "fichero-server/tests/unit/x/test_y.py"), start=None):
    return hosted_whole.beside(local, "/tree", CAND, ["f.py"], repo="/repo", pinned=world["pinned"], tid=tid, base=BASE,
                               cfg=check_tool.Config(), dirs=dirs, start=start or Deferred())


def _rows():
    return [r for r in journal.read() if r.get("state") == "train-python-report"]


def test_off_runs_only_the_macs_rung_and_sends_nothing(world):
    (world["pinned"] / "harness.toml").write_text("[ci]\n")
    start = Deferred()
    assert _beside(world, lambda *a: (True, "green"), start=start) == (True, "green")
    assert start.jobs == [] and world["sent"] == [] and _rows() == []


@pytest.mark.parametrize("local,hosted,agree", [((True, "g"), "green", True), ((False, "r"), "green", False), ((False, "r"), "red", True),
                                                ((True, "g"), "red", False), ((None, "NOT RUN"), "green", None)])
def test_report_returns_the_macs_result_at_once_and_journals_whether_the_hosted_run_agrees(world, monkeypatch, local, hosted, agree):
    monkeypatch.setattr(actions, "fetch_python", lambda *a, **k: world["sent"].append(a) or {"state": hosted, "run": 77})
    start = Deferred()
    assert _beside(world, lambda *a: local, start=start) == local, "the rung is the Macs' own, never waiting for GitHub"
    assert _rows() == [], "nothing journalled before the hosted half ran"
    start.run()
    (row,) = _rows()
    assert row["hosted"] == hosted and row["run"] == 77 and row["agree"] is agree
    assert row["local"] == {True: "green", False: "red", None: "not-run"}[local[0]]
    (args,) = world["sent"]
    assert args[1] == CAND and args[2] == "train-t1" and args[3] == PIN and args[4] == BASE
    assert args[5] == ["fichero-builder/tests", "fichero-server/tests/unit/x/test_y.py"] and args[6] == [], "no owed files: green on the candidate"
    assert world["trees"] == [("made", CAND), ("dropped", "/tree")], "the scan's own scratch tree, always removed"


@pytest.mark.parametrize("scan", [{"ok": True, "not_run": True, "stdout_tail": "no runner"}, {"ok": False, "gitleaks_clean": False},
                                  {"ok": True, "skipped": True}, {"ok": True}])
def test_no_clean_gitleaks_scan_pushes_nothing(world, monkeypatch, scan):
    monkeypatch.setattr(push_gate, "gitleaks_scan", lambda *a: scan)
    start = Deferred()
    _beside(world, lambda *a: (True, "g"), start=start)
    start.run()
    (row,) = _rows()
    assert world["sent"] == [] and row["hosted"] == "not-run" and row["why"].startswith("not pushed") and row["agree"] is None


def test_a_candidate_over_the_public_boundary_is_not_pushed_even_with_a_clean_scan(world, monkeypatch):
    """#8091 (manager 2026-12-18): the candidate passes the same gate as a check's guards and Python rung, push_blocker, not gitleaks alone."""
    seen = []
    monkeypatch.setattr(check_tool, "push_blocker", lambda root, pinned, since, head, scan: seen.append((since, head)) or "the public boundary: x")
    start = Deferred()
    _beside(world, lambda *a: (True, "g"), start=start)
    start.run()
    (row,) = _rows()
    assert seen == [(BASE, CAND)] and world["sent"] == [] and row["hosted"] == "not-run" and "public boundary" in row["why"]


def test_a_path_python_check_does_not_run_is_reported_not_run_and_the_rung_still_runs(world):
    start = Deferred()
    assert _beside(world, lambda *a: (True, "g"), dirs=("fichero-cli/tests",), start=start) == (True, "g")
    assert start.jobs == [] and _rows()[0]["hosted"] == "not-run"


def test_a_train_reports_once_and_a_raising_rung_still_ends_the_report(world):
    start = Deferred()

    def boom(*a):
        raise RuntimeError("rung died")
    with pytest.raises(RuntimeError):
        _beside(world, boom, start=start)
    start.run()
    assert _rows()[0]["local"] == "none", "the rung raised: no verdict, and the report did not wait out LOCAL_WAIT_S"
    again = Deferred()
    _beside(world, lambda *a: (True, "g"), start=again)
    assert again.jobs == [], "the bisects and searches after the first whole-tests run are the Macs' alone"


def test_an_error_in_the_hosted_half_is_a_not_run_row(world, monkeypatch):
    def broken(*a, **k):
        raise OSError("gh missing")
    monkeypatch.setattr(actions, "fetch_python", broken)
    start = Deferred()
    _beside(world, lambda *a: (True, "g"), start=start)
    start.run()
    assert _rows()[0]["hosted"] == "not-run" and "gh missing" in _rows()[0]["why"]


def test_the_key_is_off_or_report_and_the_repo_leaves_it_off():
    import tomllib
    from pathlib import Path
    assert ci.load({"ci": {"hosted_whole": "report"}}).hosted_whole == "report" and ci.load({}).hosted_whole == "off"
    with pytest.raises(ValueError):  # #9171: "rung" is a value now (test_the_rung_key_loads...); any other word is still refused
        ci.load({"ci": {"hosted_whole": "on"}})
    rules = tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text())
    assert ci.load(rules).hosted_whole == "rung", "#9171: the committed harness.toml sets hosted_whole = \"rung\" (was \"report\", the 2026-12-21 agy night plan)"


# ci.python-sharded-on-linux
def _plan_module():
    import importlib.util
    import pathlib
    p = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "ci_shard_tests.py"
    spec = importlib.util.spec_from_file_location("ci_shard_tests", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_eight_shards_cover_every_test_file_once_and_a_missing_shard_is_not_run(tmp_path):
    assert ci.Cfg().python_shards == 8 and ci.load({"ci": {"python_shards": 5}}).python_shards == 5
    for bad in (0, 13):
        with pytest.raises(ValueError, match="python_shards"):
            ci.load({"ci": {"python_shards": bad}})
    tests = tmp_path / "fichero-builder" / "tests"
    tests.mkdir(parents=True)
    names = [f"test_f{i}.py" for i in range(20)]
    for i, n in enumerate(names):
        (tests / n).write_text("".join(f"def test_{j}(): pass\n" for j in range(1 + i * 3)))
    legs = _plan_module().plan(tmp_path, ["fichero-builder/tests"], [], legs=8)["include"]
    assert [(x["shard"], x["of"]) for x in legs] == [(i, 8) for i in range(1, 9)]
    files = [f for x in legs for f in x["files"].split()]
    assert sorted(files) == sorted(f"fichero-builder/tests/{n}" for n in names), "every file in exactly one shard"
    jobs = [{"name": f"python (head {i}/8)", "conclusion": "success"} for i in range(1, 9)]
    assert hosted_whole.shard_verdict(8, jobs) == "green"
    assert hosted_whole.shard_verdict(8, jobs[:7]) == "not-run", "a shard that did not report is not a green"
    assert hosted_whole.shard_verdict(8, [*jobs[:7], {"name": "python (head 8/8)", "conclusion": "failure"}]) == "red"
    assert hosted_whole.shard_verdict(8, [*jobs[:7], {"name": "python (head 8/8)", "conclusion": "cancelled"}]) == "not-run"


def test_the_leg_count_is_capped_at_the_most_shards_a_plan_deals(tmp_path):
    tests = tmp_path / "fichero-builder" / "tests"
    tests.mkdir(parents=True)
    for i in range(30):
        (tests / f"test_f{i}.py").write_text("def test_a(): pass\n")
    legs = _plan_module().plan(tmp_path, ["fichero-builder/tests"], [], legs=40)["include"]
    assert len(legs) == 12


def test_a_run_with_no_head_shard_is_not_green(monkeypatch):
    assert hosted_whole.shard_verdict(0, []) == "not-run"
    assert hosted_whole.shard_verdict(0, [{"name": "python (base)", "conclusion": "success"}]) == "not-run"


def test_ten_agreements_make_whole_tests_decide_and_one_disagreement_returns_it_to_report(world, monkeypatch):
    """ci.hosted-decides-after-agreement, whole-tests: a hosted green stands for the Macs' run after 10 agreeing rows; a red there is checked on the Macs."""
    alerts = []
    monkeypatch.setattr("fichero_builder.queue.alert", lambda *a, **k: alerts.append(a))
    ran = []

    def local(*a):
        ran.append(1)
        return (True, "mac green")

    assert not hosted_whole.deciding()
    for i in range(9):
        journal.append("ci", state="train-python-report", train=f"r{i}", hosted="green", local="green", agree=True)
    assert not hosted_whole.deciding(), "nine agreements are not ten"
    journal.append("ci", state="train-python-report", train="r9", hosted="green", local="green", agree=True)
    assert hosted_whole.deciding()
    start = Deferred()
    assert _beside(world, local, tid="d1", start=start) == (True, "hosted whole-tests green") and ran == [] and start.jobs == []
    assert hosted_whole.deciding(), "a deciding run has no Mac verdict: it neither counts nor breaks the streak"
    monkeypatch.setattr(actions, "fetch_python", lambda *a, **k: {"state": "red", "run": 78})
    assert _beside(world, local, tid="d2", start=start) == (True, "mac green") and ran == [1]
    assert not hosted_whole.deciding() and len(alerts) == 1, "one disagreement: back to report mode, and an alert"


# #9171: `[ci].hosted_whole = "rung"`: the train's whole-tests rung takes the first green from any runner (GitHub or the Macs).
RUNG_DIRS = ("fichero-builder/tests", "fichero-server/tests/unit/x/test_y.py")


def _rung_world(world):
    (world["pinned"] / "harness.toml").write_text('[ci]\nhosted_whole = "rung"\nstart_min = 1\nwait_min = 2\n')


def _hosted_says(monkeypatch, verdict):
    monkeypatch.setattr(hosted_whole, "_hosted", lambda *a, **k: {"hosted": verdict, "run": 9})


def _rung(world, local, facts=None):
    return hosted_whole.beside(local, "/tree", CAND, ["f.py"], repo="/repo", pinned=world["pinned"], tid="t1", base=BASE,
                               cfg=check_tool.Config(), dirs=RUNG_DIRS, facts=facts)


def test_the_rung_key_loads_and_any_other_value_is_refused():
    assert ci.load({"ci": {"hosted_whole": "rung"}}).hosted_whole == "rung"
    with pytest.raises(ValueError):
        ci.load({"ci": {"hosted_whole": "on"}})


def _stoppable_mac(stopped_by=None):
    """A Macs' rung that ends the way run_command does when its key is cancelled: it notes the hit and answers red."""
    import time
    from fichero_builder import check_tool

    def local(*a):
        while not check_tool.cancel_requested():  # True marks the key hit, as run_command's poll does
            time.sleep(0.01)
        if stopped_by is not None:
            stopped_by.set()
        return False, "cancelled"
    return local


def test_a_github_green_first_takes_the_rung_and_stops_the_macs(world, monkeypatch):
    import threading
    from fichero_builder import check_tool
    _rung_world(world)
    _hosted_says(monkeypatch, "green")
    check_tool._KEY[0] = "train t1 whole-tests"
    facts, stopped = type("F", (), {})(), threading.Event()
    try:
        res = _rung(world, _stoppable_mac(stopped), facts=facts)
    finally:
        check_tool._KEY[0] = None
    assert res[0] is True and "hosted" in res[1] and stopped.is_set(), "the Macs' run was stopped, not waited for"
    assert facts.last == {"dirs": list(RUNG_DIRS)}, "the hosted green covers the owed dirs, so no owed-not-run lockout (#9171)"
    assert not check_tool.CANCELLED, "the cancel is cleared when the rung ends"


def test_a_mac_red_that_lands_after_a_github_green_still_holds_the_train(world, monkeypatch):
    import time
    _rung_world(world)
    _hosted_says(monkeypatch, "green")
    assert _rung(world, lambda *a: (time.sleep(0.2), (False, "mac red"))[1]) == (False, "mac red"), "a red that was not a stop holds"


def test_a_github_red_is_a_red_whatever_the_macs_say(world, monkeypatch):
    from fichero_builder import check_tool
    _rung_world(world)
    _hosted_says(monkeypatch, "red")
    check_tool._KEY[0] = "train t1 whole-tests"
    try:
        res = _rung(world, _stoppable_mac())
    finally:
        check_tool._KEY[0] = None
    assert res[0] is False and "hosted" in res[1]


def test_a_mac_green_first_wins_and_a_github_run_that_never_answers_does_not_hold_it(world, monkeypatch):
    import threading
    _rung_world(world)
    never = threading.Event()
    monkeypatch.setattr(hosted_whole, "_hosted", lambda *a, **k: (never.wait(), {"hosted": "not-run"})[1])
    try:
        assert _rung(world, lambda *a: (True, "mac green")) == (True, "mac green")
    finally:
        never.set()


def test_no_hosted_answer_and_a_mac_red_is_the_macs_red(world, monkeypatch):
    _rung_world(world)
    _hosted_says(monkeypatch, "not-run")
    assert _rung(world, lambda *a: (False, "mac red")) == (False, "mac red")


def test_the_macs_rung_runs_on_the_calling_thread_with_its_per_thread_train_state(world, monkeypatch):
    """#9171: facts, TRAIN_LIMIT and JUDGE are threading.locals the train sets on its own thread; the Macs' rung must see and write them there."""
    import threading
    from fichero_builder import check_tool, train
    _rung_world(world)
    never = threading.Event()
    monkeypatch.setattr(hosted_whole, "_hosted", lambda *a, **k: (never.wait(), {"hosted": "not-run"})[1])
    facts, seen = threading.local(), {}
    check_tool.TRAIN_LIMIT.at, check_tool.TRAIN_LIMIT.no_local = 1234.0, True
    train.JUDGE.known_reds = 0

    def local(*a):
        seen.update(at=check_tool.TRAIN_LIMIT.at, no_local=check_tool.TRAIN_LIMIT.no_local, thread=threading.current_thread())
        facts.last = {"dirs": list(RUNG_DIRS), "reach": "r"}
        train.JUDGE.known_reds = 3
        return True, "mac green"
    try:
        assert _rung(world, local, facts=facts) == (True, "mac green")
    finally:
        never.set()
        check_tool.TRAIN_LIMIT.at, check_tool.TRAIN_LIMIT.no_local = None, False
    assert seen["at"] == 1234.0 and seen["no_local"] is True and seen["thread"] is threading.current_thread()
    assert facts.last == {"dirs": list(RUNG_DIRS), "reach": "r"} and train.JUDGE.known_reds == 3


def test_run_command_ends_a_command_whose_key_is_cancelled_and_notes_the_hit(tmp_path):
    """#9171: the hosted verdict stops the Macs' commands through check_tool.CANCELLED, with no cancel file."""
    import threading
    import time
    from fichero_builder import check_tool
    check_tool._KEY[0] = "train t9 whole-tests"
    threading.Timer(0.3, lambda: check_tool.CANCELLED.setdefault("train t9 whole-tests", False)).start()
    t0 = time.time()
    try:
        r = check_tool.run_command("sleep", ["sleep", "30"], tmp_path, 60, as_jail=False)
        hit = check_tool.CANCELLED.get("train t9 whole-tests")
    finally:
        check_tool._KEY[0] = None
        check_tool.CANCELLED.pop("train t9 whole-tests", None)
    assert not r["ok"] and hit and time.time() - t0 < 10


def test_a_hosted_verdict_after_the_race_closed_cancels_nothing_for_the_trains_later_runs(world, monkeypatch):
    """The Macs answer first; GitHub answers afterwards: the key is not left in CANCELLED for the next whole-tests run of the same train."""
    import threading
    from fichero_builder import check_tool
    _rung_world(world)
    late = threading.Event()
    monkeypatch.setattr(hosted_whole, "_hosted", lambda *a, **k: (late.wait(), {"hosted": "green", "run": 9})[1])
    check_tool._KEY[0] = "train t1 whole-tests"
    try:
        assert _rung(world, lambda *a: (True, "mac green")) == (True, "mac green")
        late.set()
        for t in threading.enumerate():
            if t.name == "whole-tests-github":
                t.join(5)
        assert not check_tool.CANCELLED and not check_tool.cancel_requested()
    finally:
        late.set()
        check_tool._KEY[0] = None


def _agree_rows(area, agreed, of=20):
    for i in range(of):
        journal.append("ci", state="train-python-report", train=f"r{i}", area=area, hosted="green", local="green" if i < agreed else "red", agree=i < agreed)


def _alone_world(world, monkeypatch, testers='["hosted-linux", "mac"]'):
    (world["pinned"] / "harness.toml").write_text(f'[ci]\nhosted_whole = "rung"\n[train.builder]\ntesters = {testers}\n')
    _hosted_says(monkeypatch, "green")


def test_a_builder_train_lands_on_a_github_green_alone_once_agreement_holds(world, monkeypatch):
    """#9183: 18 of the last 20 builder trains agreed, and the area names hosted-linux and mac: the Macs do not run."""
    _alone_world(world, monkeypatch)
    _agree_rows("builder", 18)
    ran = []
    res = hosted_whole.beside(lambda *a: ran.append(1) or (False, "mac"), "/tree", CAND, ["f.py"], repo="/repo", pinned=world["pinned"], tid="t1", base=BASE,
                              cfg=check_tool.Config(), dirs=RUNG_DIRS, area="builder")
    assert res[0] is True and not ran
    assert [r for r in journal.read() if r.get("state") == "train-python-decide"][0]["area"] == "builder"


def test_an_alone_green_covers_the_owed_dirs_so_no_step_is_held_as_not_run(world, monkeypatch):
    """#9183 review: the hosted green that answers alone sets facts.last["dirs"] as the race path does (queue holds a step whose dirs were not run)."""
    _alone_world(world, monkeypatch)
    _agree_rows("builder", 18)
    facts = type("F", (), {})()
    res = hosted_whole.beside(lambda *a: (False, "mac"), "/tree", CAND, ["f.py"], repo="/repo", pinned=world["pinned"], tid="t1", base=BASE,
                              cfg=check_tool.Config(), dirs=RUNG_DIRS, facts=facts, area="builder")
    assert res[0] is True and facts.last == {"dirs": list(RUNG_DIRS)}


def test_without_agreement_or_the_testers_or_the_area_the_macs_still_run(world, monkeypatch):
    _alone_world(world, monkeypatch)
    _agree_rows("builder", 17)  # one short
    assert hosted_whole.alone(world["pinned"], "builder") is False
    _agree_rows("builder", 18)
    assert hosted_whole.alone(world["pinned"], "builder") is True
    assert hosted_whole.alone(world["pinned"], "engine") is False, "the engine's own rows count, not the builder's"
    assert hosted_whole.alone(world["pinned"], "") is False
    _alone_world(world, monkeypatch, testers='["mac"]')
    assert hosted_whole.alone(world["pinned"], "builder") is False, "hosted-linux is not named: GitHub only reports"


def test_testers_is_a_list_of_known_names_and_the_committed_toml_names_them():
    import tomllib
    from pathlib import Path
    from fichero_builder import train
    with pytest.raises(ValueError, match="testers"):
        train.load({"train": {"builder": {"testers": ["github"]}}})
    with pytest.raises(ValueError, match="testers"):
        train.load({"train": {"builder": {"testers": "mac"}}})
    cfg = train.load(tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text()))
    assert cfg.areas["builder"]["testers"] == cfg.areas["engine"]["testers"] == ("hosted-linux", "mac")
    assert cfg.areas["app+engine"]["testers"] == ("mac-swift", "hosted-macos")


def test_a_testers_value_that_is_not_a_list_is_a_value_error_not_a_type_error():
    """#8752 review: `testers = 5` must refuse as ValueError, the one error the boarding tick and the whole-tests rung catch."""
    from fichero_builder import train
    with pytest.raises(ValueError, match="testers"):
        train.load({"train": {"builder": {"testers": 5}}})


def test_agreement_and_deciding_share_one_cache_without_mixing_areas(world):
    """#9183 review: `agreement` and `deciding` read the same marker, so the rows each sees must not depend on which ran first."""
    _agree_rows("builder", 20)
    assert journal.agreement("train-python-report", "agree", "builder") is True
    assert journal.agreement("train-python-report", "agree", "engine") is False, "the builder's cached rows are not the engine's"
    _agree_rows("engine", 0, of=3)
    assert journal.deciding("train-python-report", "agree") is False, "deciding keeps every area's rows, the last ten (three red) are not all agreeing"
