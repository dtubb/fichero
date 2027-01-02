"""local.train.*: the merge train over fakes: one pass for many steps, a bisect that lands the green ones, a conflict that drops one."""
from __future__ import annotations

import subprocess
import time
import types

import pytest

from fichero_builder import train, train_files


class World:
    """merge/rung fakes: a candidate is the heads in it joined by `+`; a `bad` head makes the `swift-tests` rung red while it is in the candidate."""

    def __init__(self, bad=(), conflict=()):
        self.bad, self.conflict = set(bad), set(conflict)
        self.runs = []

    def merge(self, heads):
        kept = [h for h in heads if h not in self.conflict]
        return "+".join(kept), {h: f"conflict in {h}.txt" for h in heads if h in self.conflict}

    def rung(self, name, cand):
        self.runs.append((name, cand))
        hit = [h for h in cand.split("+") if h in self.bad and name == "swift-tests"]
        return (not hit), (f"{name} failed: {hit[0]}" if hit else "ok")

    def go(self, heads, names=("build", "swift-tests", "unit")):
        steps = [{"key": f"l/{h}", "head": h} for h in heads]
        return train.run_train(steps, merge=self.merge, rung=self.rung, rungs_for=lambda hs: list(names), tid="t1")


def test_four_green_steps_land_together_after_one_run_of_each_rung():
    w = World()
    r = w.go(["a", "b", "c", "d"])
    assert r.result == "green" and r.landed == ["l/a", "l/b", "l/c", "l/d"] and not r.back and r.extra_runs == 0
    assert [n for n, _ in w.runs] == ["build", "swift-tests", "unit"], "each rung once for the four steps"
    assert [x["name"] for x in r.rungs] == ["build", "swift-tests", "unit"]


def test_a_red_train_of_four_lands_three_and_sends_back_the_culprit_within_three_extra_runs():
    for culprit in "abcd":
        r = World(bad={culprit}).go(["a", "b", "c", "d"])
        assert set(r.back) == {f"l/{culprit}"} and r.back[f"l/{culprit}"]["kind"] == "red"
        assert f"swift-tests failed: {culprit}" in r.back[f"l/{culprit}"]["findings"]
        assert r.landed == [f"l/{h}" for h in "abcd" if h != culprit] and r.result == "red"
        assert r.extra_runs <= 3 == train.budget(4), (culprit, r.bisect)
    w = World(bad={"c"})  # each chain runs to its own first red; the red names no case, so it runs once on the base (local.reliable.
    # compile-red-is-tried-on-base); the bisect re-runs only the red rung over prefixes, then it and the rungs after it over the rest
    w.go(["a", "b", "c", "d"])
    assert w.runs[3] == ("swift-tests", ""), "the base first"
    assert [n for n, _ in w.runs] == ["build", "swift-tests", "unit", "swift-tests", "swift-tests", "swift-tests", "swift-tests", "unit"]


@pytest.mark.parametrize("n", [1, 2, 3, 5, 8])
def test_the_extra_runs_never_pass_ceil_log2_n_plus_one(n):
    heads = [chr(97 + i) for i in range(n)]
    for culprit in heads:
        r = World(bad={culprit}).go(heads)
        assert r.extra_runs <= train.budget(n) and set(r.back) == {f"l/{culprit}"} and len(r.landed) == n - 1


def test_two_culprits_land_nothing_unjudged():  # name kept: a second search now sends both back, and the rest lands
    r = World(bad={"b", "d"}).go(["a", "b", "c", "d"])
    assert set(r.back) == {"l/b", "l/d"} and r.landed == ["l/a", "l/c"] and r.result == "red" and not r.again
    assert r.extra_runs <= 2 * train.budget(4), "each culprit costs at most one bisect's runs"


def test_a_rest_still_red_after_three_culprit_searches_lands_nothing_unjudged():
    r = World(bad={"a", "b", "c", "d"}).go(["a", "b", "c", "d", "e"])
    assert len(r.back) == train.MAX_SEARCHES and r.result == "unresolved" and not r.landed
    assert len(r.again) == 2 and any("culprit searches made" in b for b in r.bisect)


def test_a_flaky_swift_red_never_lands_over_a_guards_red_and_the_guard_culprit_is_named(tmp_path, monkeypatch):
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    flaked = []

    def rung(name, cand, only=()):
        if name == "swift-tests" and not only and not flaked:
            flaked.append(1)
            return False, "failing: NavTests.testBack()\n"
        if name == "guards":
            bad = "b" in cand.split("+")
            return (not bad), ("failing: check_pair\n" if bad else "ok")
        return True, "ok"
    r = train.run_train([{"key": "l/a", "head": "a"}, {"key": "l/b", "head": "b"}], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["build", "swift-tests", "guards"], tid="t", touches_swift=lambda h: True,
                        touches=lambda name, h, names: h == "b")
    assert set(r.back) == {"l/b"} and "red at guards" in r.back["l/b"]["why"], "the guard culprit is named"
    assert r.landed == ["l/a"] and "l/b" not in r.landed


def test_a_guards_red_standing_blocks_a_flaky_swift_clearing_when_no_step_is_found(tmp_path, monkeypatch):
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    seen = []

    def rung(name, cand, only=()):
        seen.append(name)
        if name == "swift-tests" and len([n for n in seen if n == "swift-tests"]) == 1:
            return False, "failing: NavTests.testBack()\n"
        if name == "guards":
            return False, "failing: check_pair\n"
        return True, "ok"
    r = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["build", "swift-tests", "guards"], tid="t", touches_swift=lambda h: True,
                        touches=lambda name, h, names: False)
    assert r.landed == [] and r.result == "red" and set(r.back) == {"l/a"}, "a flaky swift red clears only itself; the guards red stands, and the one step owns it"


def test_the_flaky_recheck_runs_on_the_rest_merge_not_on_the_original_candidate(tmp_path, monkeypatch):
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    flaked = []
    monkeypatch.setattr(train, "flaky_add", lambda cases, tid: flaked.append(cases))

    def rung(name, cand, only=()):
        if name == "guards":
            bad = "b" in cand.split("+")
            return (not bad), ("failing: check_pair\n" if bad else "ok")
        if name == "swift-tests":  # red only on the rest a+c; green on a+b+c and on any step alone
            return (cand != "a+c"), ("failing: NavTests.testBack()\n" if cand == "a+c" else "ok")
        return True, "ok"
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abc"], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["build", "guards", "swift-tests"], tid="t", touches_swift=lambda h: h == "c",
                        touches=lambda name, h, names: h == "b")
    assert set(r.back) == {"l/b"} and r.landed == [] and r.result == "unresolved" and not flaked, r.bisect


def test_a_row_that_did_not_run_during_the_search_blames_nobody():
    def rung(name, cand, only=()):
        if only:
            return None, "no build runner reachable"
        return (len(cand.split("+")) < 2), "failing: X.y()\n"
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "ab"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["swift-tests"], tid="t", touches_swift=lambda h: True)
    assert r.back == {} and r.landed == [] and r.again == ["l/a", "l/b"] and r.result in ("timeout", "cancelled")


def test_a_merge_conflict_drops_one_step_and_the_train_goes_on():
    w = World(conflict={"b"})
    r = w.go(["a", "b", "c"])
    assert r.back["l/b"]["kind"] == "conflict" and "conflict in b.txt" in r.back["l/b"]["findings"]
    assert r.landed == ["l/a", "l/c"] and r.candidate == "a+c" and r.result == "conflict"
    assert all("b" not in c.split("+") for _, c in w.runs)


def test_every_step_conflicting_ends_the_train_with_no_run():
    w = World(conflict={"a"})
    r = w.go(["a"])
    assert set(r.back) == {"l/a"} and not w.runs and not r.landed


def test_the_cfg_and_when_a_train_is_due():
    cfg = train.load({})
    assert (cfg.enabled, cfg.min_steps, cfg.max_wait_min) == (True, 4, 45)
    assert not train.due([], 1e6, cfg)
    assert train.due([0, 1, 2, 3], 10, cfg), "four wait"
    assert not train.due([0, 1000], 2000, cfg), "two, the oldest 33 min"
    assert train.due([0, 1000], 2700, cfg), "max_wait: a train of 2"
    assert train.load({"train": {"enabled": False}}).enabled is False
    with pytest.raises(ValueError, match="unknown keys"):
        train.load({"train": {"min_step": 2}})
    with pytest.raises(ValueError):
        train.load({"train": {"min_steps": 0}})


def test_when_a_train_is_due_follows_the_green_share_of_the_recent_trains():
    """Speed idea 12 (#6589): min_steps and max_wait_min are scaled by 2**(1 - 2 * green share of the last results): all green
    starts a train at half of each, all red waits for twice (min_steps never past max_steps, and never adapted under min(min_steps, 3))."""
    cfg = train.load({})  # min_steps 4, max_steps 6, max_wait_min 45
    assert train.due([0, 1, 2], 10, cfg, recent=["green", "conflict"]), "all green: half of four is two, held at the clamp of three (#6589)"
    assert not train.due([0, 1], 10, cfg, recent=["green", "conflict"])
    assert not train.due([0], 10, cfg, recent=["green"])
    assert train.due([0], 23 * 60, cfg, recent=["green"]), "all green: half of 45 min"
    assert not train.due(list(range(5)), 10, cfg, recent=["red", "timeout"]), "all red: eight, capped at six"
    assert train.due(list(range(6)), 10, cfg, recent=["red", "error"])
    assert not train.due([0], 89 * 60, cfg, recent=["red"]), "all red: up to twice 45 min"
    assert train.due([0, 1, 2, 3], 10, cfg, recent=["green", "red"]), "half green: as set"
    assert not train.due([0, 1, 2], 10, cfg, recent=["green", "red"])
    assert train.due([0], 10, train.load({"train": {"min_steps": 1}}), recent=["green"]), "a configured one is never raised"


def test_the_rungs_follow_what_the_steps_changed():
    def ui(files):
        return any("Segment" in f for f in files)
    assert train.names_for(["a.py"], ("fichero/",), ui) == ["guards", "unit"]
    assert train.names_for(["fichero/A.swift"], ("fichero/",), ui) == ["build", "swift-tests", "guards", "unit"]
    assert train.names_for(["fichero/SegmentX.swift"], ("fichero/",), ui) == ["build", "swift-tests", "ui", "guards", "unit"]


def git(cwd, *a):
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@x", *a], capture_output=True, text=True, check=True).stdout.strip()


def test_git_merge_merges_in_order_and_names_a_conflicting_head(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "integration")
    (repo / "f.txt").write_text("base\n")
    git(repo, "add", "."), git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    heads = []
    for name, fname, body in (("a", "a.txt", "a\n"), ("b", "f.txt", "b\n"), ("c", "f.txt", "c\n")):
        git(repo, "checkout", "-q", "-b", name, base)
        (repo / fname).write_text(body)
        git(repo, "add", "."), git(repo, "commit", "-qm", name)
        heads.append(git(repo, "rev-parse", "HEAD"))
    git(repo, "checkout", "-q", "integration")
    cand, conflicts = train.git_merge(repo, base, heads, "refs/train/t-1")
    assert list(conflicts) == [heads[2]] and "f.txt" in conflicts[heads[2]], "c conflicts with b on f.txt"
    assert git(repo, "rev-parse", "refs/train/t-1") == cand
    assert git(repo, "show", f"{cand}:a.txt") == "a" and git(repo, "show", f"{cand}:f.txt") == "b"
    assert git(repo, "worktree", "list").count("\n") == 0, "the throwaway worktree is gone"


def test_two_trains_merging_at_once_on_one_repo_hit_no_index_lock(tmp_path, monkeypatch):
    """local.train.second-train-on-the-first (#8425): worktree add/remove and the merge of two trains take one lock."""
    import threading
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    repo = tmp_path / "r"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "integration")
    (repo / "f.txt").write_text("base\n")
    git(repo, "add", "."), git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    heads = []
    for name in ("a", "b"):
        git(repo, "checkout", "-q", "-b", name, base)
        (repo / f"{name}.txt").write_text(name)
        git(repo, "add", "."), git(repo, "commit", "-qm", name)
        heads.append(git(repo, "rev-parse", "HEAD"))
    git(repo, "checkout", "-q", "integration")
    out, errs, live, peak, real = {}, [], [0], [0], subprocess.run
    mu = threading.Lock()

    def watched(cmd, *a, **k):  # worktree add/remove and merge: how many are in flight at once
        mut = "merge" in cmd[-6:] or "worktree" in cmd[-6:]
        if mut:
            with mu:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            time.sleep(0.05)
        try:
            return real(cmd, *a, **k)
        finally:
            if mut:
                with mu:
                    live[0] -= 1
    monkeypatch.setattr(train.subprocess, "run", watched)

    def go(i):
        try:
            out[i] = train.git_merge(repo, base, [heads[i]], f"refs/train/t-{i}")
        except Exception as e:  # noqa: BLE001
            errs.append(repr(e))
    ts = [threading.Thread(target=go, args=(i,)) for i in range(2)]
    [t.start() for t in ts], [t.join(60) for t in ts]
    assert not errs and len(out) == 2 and all(not c for _, c in out.values())
    assert peak[0] == 1, "two trains never mutate the engine repo's worktrees at the same time"


def test_the_ladder_skips_the_rungs_the_train_runs_once(monkeypatch):
    from fichero_builder import check_tool
    ran = []
    rungs = [(n, (lambda n=n: ran.append(n) or {"ok": True})) for n in ("ready", "build", "ui", "unit")]
    monkeypatch.setattr(check_tool, "ACTIVITY", lambda **k: None)
    check_tool.SKIP_RUNGS[0] = ("build", "ui")
    try:
        out = check_tool.ladder(rungs)
    finally:
        check_tool.SKIP_RUNGS[0] = ()
    assert out["ok"] and ran == ["ready", "unit"]
    skipped = {r["name"]: r for r in out["rungs"]}
    assert skipped["build"]["skipped"] and "merge train" in skipped["build"]["stdout_tail"] and skipped["ui"]["skipped"]
    ran.clear()
    assert check_tool.ladder(rungs)["ok"] and ran == ["ready", "build", "ui", "unit"], "off by default: a hand `builder check` runs everything"


def test_the_unit_rung_can_run_the_whole_tier(tmp_path, monkeypatch):
    from fichero_builder import check_tool
    (tmp_path / "pkg" / "tests").mkdir(parents=True)
    got = {}
    monkeypatch.setattr(check_tool, "green_runs", lambda root, files, whole, cfg, t: got.update(files=files) or {"ok": True, "runs": [], "stdout_tail": ""})
    monkeypatch.setattr(check_tool, "_lines", lambda *a, **k: [])
    cfg = check_tool.Config(always_tests=("pkg/tests/test_a.py",))
    r = check_tool.unit(tmp_path, [], cfg, everything=True)
    assert r["ok"] and got["files"] == ["pkg/tests"] and "the whole suite: the merge train" in r["stdout_tail"]


def test_the_train_table_is_a_known_rules_table():
    from fichero_builder import check_tool
    assert "train" in check_tool.KNOWN_TABLES


def test_drop_refs_deletes_the_train_candidate_refs_and_only_those(tmp_path):
    def g(*a):
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True, check=True).stdout
    g("init", "-q"), g("commit", "-q", "--allow-empty", "-m", "x")
    for r in ("refs/train/t1-1", "refs/train/t1-2", "refs/train/t2-1"):
        g("update-ref", r, "HEAD")
    train.drop_refs(tmp_path, "t1")
    assert g("for-each-ref", "--format=%(refname)", "refs/train/").split() == ["refs/train/t2-1"]


def test_the_trains_swift_tests_are_red_only_for_cases_that_pass_on_the_base_which_runs_once_per_sha(tmp_path, monkeypatch):
    """2026-11-26 12:06-13:20, train-20261126-120639: integration's own Swift reds (#7095) made every candidate red; nothing landed
    from 05:41. Judged like red-on-base: the base's failing cases are run once per base sha, kept, and never block."""
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    known = ["ModelsWindowLayoutTests.inspectorLines()", "SetupFourStepsTests.continueSavesAndStartSavesFirst()"]
    runs = []
    base_run = lambda: runs.append(1) or {"ok": False, "failing": known}  # noqa: E731
    ok, out = train.against_base(known, "RED", "b" * 40, base_run)
    assert ok and "known reds" in out
    ok, out = train.against_base([*known, "SegmentToolTests.drawsABox()"], "RED", "b" * 40, base_run)
    assert not ok and "failing: SegmentToolTests.drawsABox()" in out and "2 known base reds left out" in out
    assert runs == [1], "the base ran once for its sha"
    ok, out = train.against_base(known, "RED as it was", "c" * 40, lambda: {"ok": False, "not_run": True})
    assert ok is None, "entries recorded on the base b are stale on the base c: the base runs (here it could not)"
    ok, out = train.against_base(known, "RED as it was", "b" * 40, lambda: {"ok": False, "not_run": True}, ["FicheroTests/Other"])
    assert ok and "known reds" in out, "cases already on base-reds.json are base reds: no base run"
    ok, out = train.against_base(["NewTests.fresh()"], "RED as it was", "c" * 40, lambda: {"ok": False, "not_run": True})
    assert ok is None and "did not run" in out, "a base that could not run judges nothing: the rung is held"


def test_when_the_rest_is_red_on_the_same_cases_as_the_prefix_no_step_is_sent_back():
    """2026-11-26: every prefix and "rest without seg-tools/seg-batch-6" were red at swift-tests on the same cases, and seg-batch-6
    was sent back for reds that were not its own."""
    same = "RED: swift-tests: 5074 tests, 2 failed\nfailing: ModelsWindowLayoutTests.inspectorLines(), ToolbarSymbolsTests.toolbarTogglesAreNative()\n"
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abc"], merge=lambda heads: ("+".join(heads), {}),
                        rung=lambda name, cand: (name != "swift-tests", same if name == "swift-tests" else "ok"),
                        rungs_for=lambda heads: ["build", "swift-tests", "unit"], tid="t")
    assert r.back == {} and r.landed == [] and r.again == ["l/a", "l/b", "l/c"] and r.result == "unresolved"
    assert "no step is sent back" in r.bisect[-1]
    assert r.extra_runs <= train.budget(3)


def test_a_stuck_swift_run_in_the_isolation_search_holds_both_steps_and_names_the_runner_never_a_culprit():
    """local.train.runner-trouble-is-not-red (#8422; 2026-12-22 ~10:00: a step green alone, then the importer's isolation ended infra-final
    NOT RUN and the step went back with nothing wrong in it): the search over the steps alone takes a stuck or infra-final run as the
    runner's, not a red: the train ends `infra` with the runner and its reason, and no step goes back."""
    seen = []
    new = "RED: 1 case(s) fail on the candidate and pass on the base\nfailing: SegmentToolTests.drawsABox()\n"

    def rung(name, cand, only=()):
        seen.append((cand, tuple(only)))
        if not only:
            return (cand == "a"), (new if cand != "a" else "green")
        if cand == "b":  # the second isolation: stuck on both runners
            rung.last = {"infra": "the Swift run was stuck twice", "infra_final": True, "runner": "m4:~/g"}
            return False, "the Swift run was stuck twice"
        return True, "green"
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "ab"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["swift-tests"], tid="t", touches_swift=lambda h: True, infra=True)
    assert r.result == "infra" and r.back == {} and r.landed == [] and r.runner == "m4:~/g", (r.result, r.back, r.bisect)


def test_a_real_red_in_the_isolation_search_still_names_its_culprit():
    """local.train.runner-trouble-is-not-red: the same search with a real red names the step."""
    new = "RED: 1 case(s) fail on the candidate and pass on the base\nfailing: SegmentToolTests.drawsABox()\n"

    def rung(name, cand, only=()):
        bad = "b" in cand.split("+")
        return (not bad), (new if bad else "green")
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "ab"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["swift-tests"], tid="t", touches_swift=lambda h: True, infra=True)
    assert set(r.back) == {"l/b"} and r.result == "red"


def test_a_swift_red_on_new_cases_searches_the_swift_steps_newest_first_with_only_those_cases_never_by_prefix():
    """2026-11-26, owner: an 88-minute merge (train-20261126-120639: 797 s, then 808, 1107 and 1471 s of whole-suite prefix runs).
    Only the Swift steps are tried, newest first, each alone on the base with only the new cases; the first red one goes back."""
    seen = []
    new = "RED: 1 case(s) fail on the candidate and pass on the base\nfailing: SegmentToolTests.drawsABox()\n"

    def rung(name, cand, only=()):
        seen.append((name, cand, tuple(only)))
        if name != "swift-tests":
            return True, "ok"
        bad = "b" in cand.split("+")
        return (not bad), (new if bad else "green")
    swift = {"b", "d"}
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abcd"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["build", "swift-tests", "unit"], tid="t", touches_swift=lambda h: h in swift)
    assert set(r.back) == {"l/b"} and "this step alone on the land branch fails SegmentToolTests.drawsABox()" in r.back["l/b"]["findings"]
    assert r.landed == ["l/a", "l/c", "l/d"] and r.result == "red"
    searched = [(c, o) for n, c, o in seen if o]
    assert searched == [("d", ("SegmentToolTests.drawsABox()",)), ("b", ("SegmentToolTests.drawsABox()",))], "newest Swift step first, only the new case"
    assert not any(c in ("a", "a+b", "a+b+c") for _n, c, _o in seen), "no prefix run"
    assert r.extra_runs == 3


def test_a_swift_red_no_single_step_reproduces_sends_none_back():
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "ab"], merge=lambda heads: ("+".join(heads), {}),
                        rung=lambda name, cand, only=(): (len(cand.split("+")) < 2, "failing: X.y()\n"),
                        rungs_for=lambda heads: ["swift-tests"], tid="t", touches_swift=lambda h: True)
    assert r.back == {} and r.again == ["l/a", "l/b"] and r.result == "unresolved" and "none is sent back" in r.bisect[-1]


def test_a_train_past_its_time_limit_stops_and_every_step_waits_again():
    """Owner 2026-11-26: train-134056 ran 90 min with no result. No run starts past [train].max_run_min."""
    now = [0.0]

    def rung(name, cand, only=()):
        now[0] += 1000
        return name != "swift-tests", "swift-tests failed: no names"
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abc"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["build", "swift-tests", "unit"], tid="t", clock=lambda: now[0], deadline=1800.0)
    assert r.result == "timeout" and r.again == ["l/a", "l/b", "l/c"] and r.back == {} and r.landed == []
    assert [x["name"] for x in r.rungs] == ["build", "swift-tests"] and "time limit" in r.bisect[-1]
    assert train.load({"train": {}}).max_run_min == 30 and train.load({"train": {"max_run_min": 20}}).max_run_min == 20


def test_two_steps_each_green_alone_that_break_a_guard_together_make_the_train_red_at_guards(tmp_path, monkeypatch):
    """local.train.guards-on-candidate: with the same-file rule gone, two steps that share a file check at once; the guards their
    combined diff touches run once on the candidate, and a guard red there and green on the base makes the train red at guards."""
    from fichero_builder import check_tool, journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()

    def tree(name, files):
        t = tmp_path / name
        (t / "scripts").mkdir(parents=True)
        (t / "scripts" / "check_pair.py").write_text("import os, sys\nsys.exit(1 if os.path.exists('a.txt') and os.path.exists('b.txt') else 0)\n")
        (t / "scripts" / "check_other.py").write_text("print('ok')\n")
        for f in files:
            (t / f).write_text("x")
        return t
    cfg = check_tool.Config(guard_glob="scripts/check_*.py", guard_inputs={"check_pair": ["a.txt", "b.txt"], "check_other": ["z"]}, guards_by_diff=True)
    cand = check_tool.guards(tree("cand", ["a.txt", "b.txt"]), cfg, ["a.txt", "b.txt"])
    ran_base = []

    def on_base(names):
        ran_base.append(names)
        return check_tool.guards(tree(f"base{len(ran_base)}", []), cfg)
    ok, out = train.guards_against_base(cand, on_base)
    assert not ok and "failing: check_pair" in out and ran_base == [["check_pair"]], "red on the candidate, green on the base"
    ok, out = train.guards_against_base(cand, lambda names: check_tool.guards(tree("baseRed", ["a.txt", "b.txt"]), cfg))
    assert ok and "on the base too" in out, "the land branch's own red never blocks"
    alone = [check_tool.guards(tree(f"alone{f}", [f]), cfg, [f])["ok"] for f in ("a.txt", "b.txt")]
    assert alone == [True, True], "each step alone is green"

    def rung(name, cand_, only=()):
        both = {"a", "b"} <= set(cand_.split("+"))
        return (not both, "failing: check_pair\n") if name == "guards" else (True, "ok")
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "ab"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: train.names_for(["a.py"], ("fichero/",), lambda f: False), tid="t")
    assert r.result in ("red", "unresolved") and any(x["name"] == "guards" and not x["ok"] for x in r.rungs)


def test_the_train_row_says_the_swift_selection_the_base_runs_seconds_and_a_reds_tail():
    """2026-11-26: a 1651 s swift-tests row had no selection, no base time and no failure lines. The rung's own notes (`rung.last`)
    go in its row, and a red keeps its last lines."""
    def rung(name, cand, only=()):
        rung.last = {"selection": "whole: no [check].swift_test_target", "base_seconds": 12.0} if name == "swift-tests" else {}
        return (name != "swift-tests", "failing: FicheroTests/A/t()\n" if name == "swift-tests" else "ok")
    r = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["build", "swift-tests"], tid="t")
    sw = next(x for x in r.rungs if x["name"] == "swift-tests")
    assert sw["selection"].startswith("whole: no [check].swift_test_target") and sw["base_seconds"] == 12.0 and "FicheroTests/A/t()" in sw["tail"]
    assert "selection" not in r.rungs[0] and "tail" not in r.rungs[0]


def test_the_base_runs_only_the_suites_of_the_failing_cases():
    assert train.suites_of(["-[FicheroTests.SegmentToolTests testDraw]", "FicheroTests/CanvasTests/lasso()", "Other/x()"], "FicheroTests") == [
        "FicheroTests/CanvasTests", "FicheroTests/Other", "FicheroTests/SegmentToolTests"]
    assert train.suites_of(["a failure with no name"], "FicheroTests") is None
    assert train.suites_of(["a failure with no name", "CanvasTests.lasso()"], "FicheroTests") == ["FicheroTests/CanvasTests"], \
        "train-20261207-111304: one display name among readable names no longer leaves the base not run"


def test_the_train_runs_the_owed_whole_dirs_once_and_is_red_only_for_cases_green_on_its_base(tmp_path, monkeypatch):
    """local.train.whole-tests-against-base: the rung is in the train when its steps owe dirs; a red is judged on the base, kept per sha."""
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    assert train.names_for(["pkg/a.py"], (), lambda f: False, ("pkg/tests",)) == ["guards", "whole-tests", "unit"]
    assert "whole-tests" not in train.names_for(["pkg/a.py"], (), lambda f: False)
    runs = []

    def base():
        runs.append(1)
        return {"ok": False, "failing": ["pkg/tests/test_x.py::test_old"]}
    out = "FAILED pkg/tests/test_x.py::test_old\nFAILED pkg/tests/test_x.py::test_new"
    ok, said = train.against_base(["pkg/tests/test_x.py::test_old", "pkg/tests/test_x.py::test_new"], out, "b1", base, ("pkg/tests",), label="whole-tests")
    assert not ok and "failing: pkg/tests/test_x.py::test_new" in said and "test_old" not in said.split("\n")[1]
    ok, said = train.against_base(["pkg/tests/test_x.py::test_old"], out, "b1", base, ("pkg/tests",), label="whole-tests")
    assert ok and said.startswith("whole-tests: green against the base") and runs == [1], "the base ran once for that sha and selection"
    assert (tmp_path / "whole-tests-base-b1-" f"{__import__('hashlib').sha256(b'pkg/tests').hexdigest()[:12]}.json").is_file()
    calls = []
    res = train.run_train([{"key": "a/1", "head": "h1"}, {"key": "b/2", "head": "h2"}], merge=lambda hs: ("c", {}),
                          rung=lambda n, c, only=(): calls.append(n) or (True, "ok"), rungs_for=lambda hs: ["whole-tests", "unit"], tid="t")
    assert calls == ["whole-tests", "unit"] and res.result == "green", "once for the train, never per step"


def test_the_trains_whole_selection_holds_what_its_steps_owe_beside_what_the_diff_maps_to():
    """local.train.whole-tests-against-base: a step's owed test is run even when the candidate's diff maps to none of it."""
    cfg = types.SimpleNamespace(whole_tests={"fichero-server/": "fichero-server/tests"})
    owed = ["fichero-server/tests/unit/api/test_no_model_work_in_gets.py"]
    assert train.whole_dirs(["README.md"], cfg, owed) == tuple(owed), "the diff maps to nothing: the owed file still runs"
    assert train.whole_dirs(["fichero-server/a.py"], cfg, owed) == ("fichero-server/tests", owed[0])
    assert train.whole_dirs(["fichero-server/a.py"], cfg, []) == ("fichero-server/tests",)


def test_a_whole_tests_red_searches_the_steps_that_touch_it_with_only_the_failing_cases_and_sends_one_back():
    """local.train.red-goes-to-its-step: never a prefix bisect; the steps touching the failing test, newest first, alone with those cases."""
    seen = []
    red = "RED: 1 case(s) fail on the candidate and pass on the base b\nfailing: pkg/tests/test_x.py::test_a\n"

    def rung(name, cand, only=()):
        seen.append((name, cand, tuple(only)))
        bad = name == "whole-tests" and "b" in cand.split("+")
        return (not bad), (red if bad else "ok")
    touching = {"b", "d"}
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abcd"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["guards", "whole-tests", "unit"], tid="t", touches=lambda n, h, names: h in touching)
    assert set(r.back) == {"l/b"} and "alone on the land branch fails pkg/tests/test_x.py::test_a" in r.back["l/b"]["findings"]
    assert [(c, o) for n, c, o in seen if o] == [("d", ("pkg/tests/test_x.py::test_a",)), ("b", ("pkg/tests/test_x.py::test_a",))]
    assert not any(c in ("a", "a+b", "a+b+c") for _n, c, _o in seen) and r.landed == ["l/a", "l/c", "l/d"]


def test_a_one_step_train_that_is_red_sends_that_step_back_with_no_search():
    """local.train.whole-tests-against-base: no bisect and no rest run; the one step goes back with the red's output."""
    seen = []

    def rung(name, cand, only=()):
        seen.append((name, cand, tuple(only)))
        return (name != "whole-tests", "RED: 1 case(s) fail on the candidate and pass on the base b\nfailing: pkg/tests/test_x.py::test_a\n")
    r = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["whole-tests", "unit"], tid="t", touches=lambda n, h, names: False)
    assert set(r.back) == {"l/a"} and r.result == "red" and r.landed == [] and "pkg/tests/test_x.py::test_a" in r.back["l/a"]["findings"]
    assert not any("prefix" in b for b in r.bisect) and all(c == "a" for _n, c, _o in seen), "no prefix bisect, no rest run: one candidate throughout"


def test_a_rerun_that_ran_no_test_is_unresolved_by_tooling_with_its_own_row_and_sends_nothing_back():
    """local.train.whole-tests-against-base: 2026-12-11 17:12, pytest said no tests ran on a rerun (ids not rooted where it runs)."""
    red = "RED: 1 case(s) fail on the candidate and pass on the base b\nfailing: pkg/tests/test_x.py::test_a\n"

    def rung(name, cand, only=()):
        if only:
            return None, "whole-tests: NOT RUN: the rerun executed no test case\nno tests ran in 0.01s"
        return (not (name == "whole-tests" and "b" in cand.split("+")), red)
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abc"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["whole-tests", "unit"], tid="t", touches=lambda n, h, names: True)
    assert r.result == "unresolved" and r.back == {} and r.landed == [] and r.again == ["l/a", "l/b", "l/c"]
    assert r.why and "no test" in r.why and any(x.get("unresolved_by_tooling") for x in r.rungs), "its own row, not a cancel"
    assert any("tooling" in b for b in r.bisect)


def test_a_flaky_rerun_that_ran_no_test_is_unresolved_by_tooling_too():
    """The one-step train whose step touches no failing test has no search: the flaky rerun on the candidate is its only rerun."""
    red = "RED: 1 case(s) fail on the candidate and pass on the base b\nfailing: pkg/tests/test_x.py::test_a\n"

    def rung(name, cand, only=()):
        if only:
            return None, "whole-tests: NOT RUN: the rerun executed no test case\nno tests ran in 0.01s"
        return (name != "whole-tests", red)
    r = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["whole-tests", "unit"], tid="t", touches=lambda n, h, names: False)
    assert r.result == "unresolved" and r.back == {} and r.landed == []
    assert any(x.get("unresolved_by_tooling") for x in r.rungs)


def test_a_red_only_two_steps_make_together_sends_the_newest_back_naming_the_other():
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abc"], merge=lambda heads: ("+".join(heads), {}),
                        rung=lambda name, cand, only=(): (not (name == "guards" and {"a", "c"} <= set(cand.split("+"))),
                                                          "RED: 1 guard(s) red on the candidate and green on the base\nfailing: check_routes\n"),
                        rungs_for=lambda heads: ["guards", "unit"], tid="t", touches=lambda n, h, names: h in ("a", "c"))
    assert set(r.back) == {"l/c"} and "this step and l/a together fail check_routes" in r.back["l/c"]["findings"]
    assert r.landed == ["l/a", "l/b"], "the rest without it is green and lands"


def test_hosted_ci_red_cases_are_searched_on_the_local_runners_among_the_cleared_steps():
    res = train.Result(id="t", candidate="a+b", steps=["l/a", "l/b"], landed=["l/a", "l/b"], result="green")
    out = train.search(res, [{"key": "l/a", "head": "a"}, {"key": "l/b", "head": "b"}], ["pkg/tests/test_x.py::test_a"], merge=lambda hs: ("+".join(hs), {}),
                       rung=lambda n, c, only=(): ("a" not in c.split("+") or not only, "failing: pkg/tests/test_x.py::test_a"), touches=lambda n, h, names: True)
    assert set(out.back) == {"l/a"} and out.landed == ["l/b"]


def test_the_python_rungs_run_while_the_swift_rungs_run_and_the_wall_time_is_the_longest(monkeypatch):
    """local.train.rungs-side-by-side: whole-tests, guards, security and perf start with the candidate, beside the build and Swift tests."""
    import threading
    import time as _t
    from fichero_builder import queue
    monkeypatch.setattr(queue, "process_table", lambda: "")  # #9096: the stall watchdog's ps listing before every rung is not the overlap measured here
    spans, lock = {}, threading.Lock()
    took = {"build": 0.3, "swift-tests": 0.3, "guards": 0.2, "whole-tests": 0.2, "unit": 0.1, "security": 0.1, "perf": 0.1}

    def rung(name, cand, only=()):
        t0 = _t.time()
        _t.sleep(took[name])
        with lock:
            spans[name] = (t0, _t.time())
        return True, "ok"
    names = ["build", "swift-tests", "guards", "whole-tests", "unit", "security", "perf"]
    t0 = _t.time()
    res = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), rung=rung, rungs_for=lambda hs: names, tid="t", side_by_side=True)
    wall = _t.time() - t0
    assert res.result == "green" and len(res.rungs) == len(names)
    assert spans["guards"][0] < spans["build"][1], "the guards started while the build ran"
    # what each rung took, measured: a background process's timers are coalesced (macOS), so a 0.1 s sleep took 0.3 s on the runner
    ran = {n: end - start for n, (start, end) in spans.items()}
    chains = (ran["build"] + ran["swift-tests"], sum(ran[n] for n in names[2:]))
    assert wall < 0.85 * sum(ran.values()) and wall >= max(chains) - 0.05, "the longest chain, not the sum"
    red = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c" if hs else "base", {}), tid="t", side_by_side=True,
                          rungs_for=lambda hs: names, rung=lambda n, c, only=(): (c == "base" or n not in ("unit", "swift-tests"), f"{n} red"))
    assert "red at swift-tests" in red.back["l/a"]["why"], "both chains red: the one that counts is the first in rung order"
    late = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), tid="t", side_by_side=True, rungs_for=lambda hs: names,
                           rung=rung, deadline=_t.time() + 0.15)
    assert late.result == "timeout", "the time limit holds over both chains"


@pytest.mark.parametrize("side_by_side", [True, False])
def test_a_rung_that_crashes_is_never_green_and_the_train_ends_with_the_error(side_by_side):
    """local.train.rungs-side-by-side (train-20261203-023248: both chain threads died on a pruned pinned copy, `reds` stayed None
    and three steps landed with Swift tests, security and perf never run): a rung that raises fails the train closed."""
    names = ["build", "swift-tests", "guards", "whole-tests", "security", "perf"]

    def rung(name, cand, only=()):
        if name in ("swift-tests", "security"):
            raise FileNotFoundError("/Users/Shared/fichero-pinned/pinned-dfed569")
        return True, "ok"
    with pytest.raises(FileNotFoundError):
        train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), rung=rung, rungs_for=lambda hs: names, tid="t",
                        side_by_side=side_by_side)
    with pytest.raises(FileNotFoundError):
        train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), rung=rung, rungs_for=lambda hs: names, tid="t",
                        python_at_once=True)


def test_a_second_train_stops_at_its_next_run_once_its_base_train_failed():
    """local.train.second-train-on-the-first: no waiting for the second train's whole ladder after the first went red."""
    failed, calls = [""], []

    def rung(name, cand, only=()):
        calls.append(name)
        failed[0] = "its base train-1 did not land (red)"  # the first train's result arrives while this rung runs
        return True, "ok"
    train.CANCEL["t2"] = lambda: failed[0]
    try:
        res = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), rung=rung, rungs_for=lambda hs: ["guards", "unit"], tid="t2")
    finally:
        train.CANCEL.pop("t2", None)
    assert calls == ["guards"] and res.result == "cancelled" and res.again == ["l/a"] and "did not land" in res.bisect[-1]


TAIL_161601 = ("✔ Suite RecipeSetupFlowTests passed after 89.838 seconds.\n"
               "✘ Test run with 1006 tests in 155 suites failed after 89.839 seconds with 4 issues.\n\n"
               "Test session results, code coverage, and logs:\n\t/Volumes/Fichero Development/fichero-gate/results/test.xcresult\n")


def test_a_swift_red_with_no_suite_read_from_its_names_never_runs_the_base(tmp_path, monkeypatch):
    """train-20261126-161601: selection and base_selection both "296 suite(s)", base 864.8 s, then the time limit. Without suites read
    from the failing names, the base is never run: the red stands with `no case names`, and failures=N is on the row."""
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    ran = []
    base = lambda suites: ran.append(suites) or {"ok": True}  # noqa: E731
    for r, target, why in (({"ok": False, "failing": [], "failures": 5}, "FicheroTests", "no case names"),
                           ({"ok": False, "failing": ["Test \"the way chosen\" failed"], "failures": 5}, "FicheroTests", "names no suite"),
                           ({"ok": False, "failing": ["FicheroTests/A/b()"], "failures": 5}, "", "no [check].swift_test_target")):
        ok, said, facts = train.swift_judge(r, TAIL_161601, "b1", target, base)
        assert not ok and why in said and "see tail" in said and "1006 tests in 155 suites" in said and facts == {"failures": 5}
    assert ran == [], "the base never re-ran the candidate's selection"
    ok, said, facts = train.swift_judge({"ok": False, "failing": ["FicheroTests/SegmentToolTests/draw()"], "failures": 1}, TAIL_161601, "b1",
                                        "FicheroTests", lambda s: ran.append(s) or {"ok": False, "failing": []})
    assert ran == [["FicheroTests/SegmentToolTests"]] and facts["base_selection"] == "1 suite(s)" and facts["failures"] == 1


def test_a_swift_red_with_no_case_names_searches_the_swift_steps_alone_on_their_own_suites():
    seen = []

    def rung(name, cand, only=()):
        seen.append((name, cand, tuple(only)))
        bad = name == "swift-tests" and "b" in cand.split("+")
        return (not bad), ("swift-tests: no case names, see tail: the base is not run\n" + TAIL_161601 if bad else "ok")
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abc"], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["build", "swift-tests"], tid="t", touches_swift=lambda h: h in ("b", "c"))
    assert set(r.back) == {"l/b"} and "no case names were read" in r.back["l/b"]["findings"]
    assert [c for n, c, _o in seen if n == "swift-tests"][1:4] == ["", "c", "b"], "green on the base once, then the Swift steps alone, newest first"
    assert not any(c in ("a", "a+b") for _n, c, _o in seen)


FIX_192626 = (__import__("pathlib").Path(__file__).parent / "fixtures" / "swift-train-20261126-192626-tail.log").read_text()


def test_a_whole_plan_swift_red_is_judged_on_the_bases_failing_suites_and_searched_never_bisected(tmp_path, monkeypatch):
    """train-20261126-192626: the whole plan (5075 tests, failures=59) was red; xcodebuild listed `Suite.case()`, no suite was read,
    the base never ran (base_selection None), and the prefix bisect ran a second whole plan to the time limit."""
    from fichero_builder import check_tool, journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    names = check_tool.failing_cases(FIX_192626)
    assert "PaneMenuEntriesShapeTests.testCloseIsOnePath()" in names and len(names) > 20
    suites = train.suites_of(names, "FicheroTests")
    assert suites and "FicheroTests/PaneMenuEntriesShapeTests" in suites and len(suites) < len(names)
    ran = []
    known = [n for n in names if not n.startswith("PaneMenuEntriesShapeTests")]  # every red but one is the base's own

    def base(s):
        ran.append(s)
        return {"ok": False, "failing": known}
    ok, said, facts = train.swift_judge({"ok": False, "failing": names, "failures": 59}, FIX_192626, "b1", "FicheroTests", base)
    assert ran == [suites] and facts["base_selection"] == f"{len(suites)} suite(s)" and facts["failures"] == 59
    assert not ok and said.startswith("RED: 1 case(s)") and "failing: PaneMenuEntriesShapeTests.testCloseIsOnePath()" in said
    assert train.swift_judge({"ok": False, "failing": names}, FIX_192626, "b1", "FicheroTests", base)[0] is False and len(ran) == 1, "the base's run is kept"
    seen = []

    def rung(name, cand, only=()):
        seen.append((name, cand))
        return (name != "swift-tests" or "b" not in cand.split("+")), "NOT RUN: the runner could not run the tests (not a test failure)"
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abc"], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["build", "swift-tests"], tid="t", touches_swift=lambda h: True)
    assert not any(c in ("a", "a+b") for _n, c in seen), "never a prefix bisect on Swift, whatever the red says"
    assert set(r.back) == {"l/b"}, "the Swift step that fails alone goes back"


def test_an_openapi_change_selects_the_suites_naming_its_changed_types_not_the_whole_plan(tmp_path):
    import json as _json
    import subprocess as sp
    from fichero_builder import check_tool
    g = lambda *a: sp.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    api = tmp_path / "fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json"
    api.parent.mkdir(parents=True)
    doc = {"paths": {"/a": {"get": {"operationId": "listThings", "responses": {}}}}, "components": {"schemas": {"Thing": {"type": "object"}, "Other": {"type": "string"}}}}
    api.write_text(_json.dumps(doc))
    tests = tmp_path / "fichero/FicheroTests"
    tests.mkdir(parents=True)
    (tests / "ThingTests.swift").write_text("struct ThingTests { func a() { _ = Components.Schemas.Thing() } }\n")
    (tests / "OtherTests.swift").write_text("struct OtherTests { func a() { _ = Components.Schemas.Other.self } }\n")
    g("init", "-q"), g("add", "."), g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    doc["components"]["schemas"]["Thing"]["required"] = ["id"]
    api.write_text(_json.dumps(doc))
    g("commit", "-qam", "contract")
    files = ["fichero/fichero-api-client/Sources/FicheroAPIClient/openapi.json"]
    types = check_tool.contract_types(str(tmp_path), base, g("rev-parse", "HEAD"), files)
    assert types == {"Thing"}
    cfg = check_tool.Config(swift_test_target="FicheroTests", swift_test_dir="fichero/FicheroTests", build_paths=("fichero/",))
    assert check_tool.swift_affected(tmp_path, files, cfg, types) == ["FicheroTests/ThingTests"]
    assert check_tool.swift_affected(tmp_path, files, cfg) is None, "unmapped (no types read): the whole plan, as before"
    gen = [*files, "fichero/fichero-api-client/Sources/FicheroAPIClient/openapi-generator-config.yaml"]
    assert check_tool.swift_affected(tmp_path, gen, cfg, types) is None, "the generator's own config: the whole plan"
    assert "openapi-generator-config.yaml" in check_tool.swift_whole_why(gen, cfg, True)


def test_a_swift_run_the_runner_could_not_run_is_tried_once_on_another_runner():
    from fichero_builder import check_tool
    assert check_tool.other_runner(check_tool.Config(build_remote="imac:/g1", remotes=("imac:/g1", "air:/g"))) == "air:/g"
    assert check_tool.other_runner(check_tool.Config(build_remote="imac:/g1")) == "imac:/g1", "no other: the same one, once more"


def test_two_steps_that_both_regenerate_the_identity_ride_one_train_with_the_identity_re_baked_and_no_send_back(tmp_path, monkeypatch):
    """2026-11-26/27 (kg-store 3.1, kg-readable 2.3, files-batch): each was sent back for a conflict in only the generated contract
    identity, a worker round and a whole new train each. The train side is taken and re-baked into the merge, one `rebake` row."""
    import subprocess as sp
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / "r"
    r.mkdir()
    g = lambda *a: sp.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    gen = "fichero-server/src/fichero_server/api/contract_identity_generated.py"
    (r / gen).parent.mkdir(parents=True)
    (r / gen).write_text("ID = 'base'\n")
    (r / "a.txt").write_text("a\n"), (r / "b.txt").write_text("b\n")
    g("init", "-q", "-b", "integration"), g("add", "."), g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")

    def step(name, src):
        g("checkout", "-qb", name, base)
        (r / src).write_text(f"{name} changed\n")
        (r / gen).write_text(f"ID = '{name}'\n")
        g("commit", "-qam", name)
        return g("rev-parse", "HEAD")
    ha, hb = step("sa", "a.txt"), step("sb", "b.txt")
    g("checkout", "-q", "integration")
    baked = []

    def rebake(merged):
        baked.append(merged)
        return {gen: "ID = 'sa+sb'\n"}
    cand, bad = train.git_merge(str(r), base, [ha, hb], "refs/train/t-1", (gen,), rebake, "t")
    assert bad == {} and len(baked) == 1, "no send-back"
    assert g("show", f"{cand}:{gen}") == "ID = 'sa+sb'" and g("show", f"{cand}:a.txt") == "sa changed" and g("show", f"{cand}:b.txt") == "sb changed"
    rows = [x for x in journal.read() if x.get("event") == "rebake"]
    assert len(rows) == 1 and rows[0]["ok"] and rows[0]["files"] == [gen]
    # any other conflicted path still sends the step back; so does a re-bake that cannot run
    g("checkout", "-qb", "sc", base)
    (r / "a.txt").write_text("sc too\n"), (r / gen).write_text("ID = 'sc'\n")
    g("commit", "-qam", "sc")
    hc = g("rev-parse", "HEAD")
    g("checkout", "-q", "integration")
    assert hc in train.git_merge(str(r), base, [ha, hc], "refs/train/t-2", (gen,), rebake, "t")[1]
    assert hb in train.git_merge(str(r), base, [ha, hb], "refs/train/t-3", (gen,), lambda m: None, "t")[1]


def test_a_failed_regeneration_holds_the_later_step_and_the_conflict_names_the_generated_file(tmp_path, monkeypatch):
    """local.train.disjoint-steps-board (#8421): two steps changing the generated identity board together; when the re-bake fails the later
    one is held and its conflict text names the generated file."""
    import subprocess as sp
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / "r"
    r.mkdir()
    g = lambda *a: sp.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    gen = "contract_identity_generated.py"
    (r / gen).write_text("ID = 'base'\n"), (r / "a.txt").write_text("a\n"), (r / "b.txt").write_text("b\n")
    g("init", "-q", "-b", "integration"), g("add", "."), g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    heads = []
    for name, src in (("sa", "a.txt"), ("sb", "b.txt")):
        g("checkout", "-qb", name, base)
        (r / src).write_text(f"{name}\n"), (r / gen).write_text(f"ID = '{name}'\n")
        g("commit", "-qam", name)
        heads.append(g("rev-parse", "HEAD"))
    g("checkout", "-q", "integration")

    def rebake(merged):
        rebake.why = "the re-bake's command 1 failed"
        return None
    _cand, bad = train.git_merge(str(r), base, heads, "refs/train/t-1", (gen,), rebake, "t")
    assert list(bad) == [heads[1]] and gen in bad[heads[1]]


def test_a_single_step_train_red_on_new_cases_that_pass_alone_and_on_a_rerun_lands_with_one_flaky_row(tmp_path, monkeypatch):
    """train-20261127-082731: ios-nav/nav-3 alone was green on the 8 new cases and the train ended 'unresolved', 25 minutes for
    nothing, and the same flake next train. Green again on the full candidate: flaky; the train lands, one `flaky` row."""
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    calls = []

    def rung(name, cand, only=()):
        calls.append((name, cand, tuple(only)))
        if name == "swift-tests" and not only and len([c for c in calls if c[0] == "swift-tests"]) == 1:
            return False, "RED: 1 case(s) fail on the candidate and pass on the base b1\nfailing: NavTests.testBack()\n"
        return True, "ok"
    r = train.run_train([{"key": "ios-nav/nav-3", "head": "n3"}], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["build", "swift-tests"], tid="t1", touches_swift=lambda h: True)
    assert r.result == "green" and r.landed == ["ios-nav/nav-3"] and not r.back
    assert [c for c in calls if c[2]] == [("swift-tests", "n3", ("NavTests.testBack()",))] * 2, "alone, then once more on the candidate"
    rows = [x for x in journal.read() if x.get("event") == "flaky"]
    assert len(rows) == 1 and rows[0]["cases"] == ["NavTests.testBack()"] and rows[0]["train"] == "t1"
    assert "NavTests.testBack()" in train.flaky_seen([]), "listed: counted like a base red in later trains"
    for t in range(3):
        train.flaky_passed(float("inf"))
    assert train.flaky_seen([]) == set(), "three trains in a row without it failing: off the list"


def test_new_cases_red_alone_green_but_red_again_on_the_candidate_stay_unresolved(tmp_path, monkeypatch):
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)

    def rung(name, cand, only=()):
        bad = name == "swift-tests" and "+" in cand  # only the two together fail
        return (not bad), ("RED: 1 case(s)\nfailing: NavTests.testBack()\n" if bad else "ok")
    r = train.run_train([{"key": "l/a", "head": "a"}, {"key": "l/b", "head": "b"}], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["swift-tests"], tid="t2", touches_swift=lambda h: True)
    assert r.result == "unresolved" and not r.landed and not [x for x in journal.read() if x.get("event") == "flaky"]


def test_base_reds_are_named_kept_with_their_first_seen_time_alerted_once_at_once_and_cleared_when_they_pass(tmp_path, monkeypatch):
    """2026-11-27: "7 failing case(s), every one failing on the base too" named none, so integration's own reds since 09:27 were unseen."""
    import json as _json
    import subprocess as sp
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    repo = tmp_path / "e"
    (repo / "fichero/FicheroTests").mkdir(parents=True)
    (repo / "fichero/FicheroTests/NavTests.swift").write_text("final class NavTests: XCTestCase {}\n")
    g = lambda *a: sp.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)  # noqa: E731
    g("init", "-q"), g("add", "."), g("commit", "-qm", "x")
    monkeypatch.setattr(train, "REPO", [str(repo)])
    out = ("/x/NavTests.swift:12: error: -[FicheroTests.NavTests testBack] : XCTAssertEqual failed: (\"1\") is not equal to (\"2\")\n"
           "Test Case '-[FicheroTests.NavTests testBack]' failed (0.1 seconds).\n")
    cases = ["NavTests.testBack()", "PaneTests.testClose()"]
    clock = [1000.0]
    monkeypatch.setattr(train.time, "time", lambda: clock[0])
    ok, said = train.against_base(cases, out, "b1", lambda: {"ok": False, "failing": cases}, ["FicheroTests/NavTests", "FicheroTests/PaneTests"])
    assert ok
    row = next(r for r in journal.read() if r.get("state") == "base-reds")
    assert row["cases"] == cases and "NavTests.testBack()" in row["detail"]
    d = _json.loads((journal.STATE / "base-reds.json").read_text())
    assert d["NavTests.testBack()"]["first_seen"] == 1000.0 and "XCTAssertEqual failed" in d["NavTests.testBack()"]["line"]
    assert len([r for r in journal.read() if r.get("event") == "alert"]) == 1, "#8726 (local.reliable.base-red-is-filed-at-once): a new base red is alerted at once, not after two hours"
    clock[0] += 2 * 3600 + 1
    for _ in range(2):
        train.against_base(cases, out, "b2", lambda: {"ok": False, "failing": cases}, ["FicheroTests/NavTests", "FicheroTests/PaneTests"])
    alerts = [r for r in journal.read() if r.get("event") == "alert"]
    assert len(alerts) == 1 and "NavTests.testBack()" in _json.dumps(alerts[0]), "ONE alert"
    brief = (journal.STATE / "base-reds-brief.md").read_text()
    assert "`NavTests.testBack()` in `fichero/FicheroTests/NavTests.swift`: " in brief and "XCTAssertEqual failed" in brief
    train.against_base(["PaneTests.testClose()", "OtherTests.x()"], out, "b3", lambda: {"ok": False, "failing": ["PaneTests.testClose()", "OtherTests.x()"]},
                       ["FicheroTests/NavTests", "FicheroTests/PaneTests", "FicheroTests/OtherTests"])
    assert set(_json.loads((journal.STATE / "base-reds.json").read_text())) == {"PaneTests.testClose()", "OtherTests.x()", "_alerted"}, "NavTests passed on b3: cleared"
    train.against_base(["X.y()"], out, "b4", lambda: {"ok": False, "failing": ["X.y()"]}, ["FicheroTests/X"])
    assert "PaneTests.testClose()" in _json.loads((journal.STATE / "base-reds.json").read_text()), "a base that did not run its suite clears nothing"


def test_the_rebake_tree_is_writable_by_the_generators_and_a_failed_rebake_row_names_its_command(tmp_path, monkeypatch):
    """2026-11-27 10:46 (train-20261127-104519, head 0529f382): `the re-bake did not run`. The scratch tree is the owner's checkout,
    read-only to the jailed worker, so sync_openapi_schema.sh could not write tests/contracts/openapi.json; the row said nothing more."""
    import os
    import subprocess as sp
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    tree = tmp_path / "tree"
    (tree / "fichero-server/tests/contracts").mkdir(parents=True)
    spec = tree / "fichero-server/tests/contracts/openapi.json"
    spec.write_text("{}")
    for d, _dirs, files in os.walk(tree):  # what the jailed worker meets: nothing of it is its own to write
        for f in files:
            os.chmod(os.path.join(d, f), 0o444)
    for d, _dirs, _files in sorted(os.walk(tree), reverse=True):
        os.chmod(d, 0o555)
    with pytest.raises(PermissionError):
        spec.write_text('{"x": 1}')
    train._writable(str(tree))
    spec.write_text('{"x": 1}')
    (spec.parent / "new.json").write_text("{}")
    assert spec.read_text() == '{"x": 1}'
    # a re-bake whose command fails says which and why in the row; the conflict stands
    r = tmp_path / "r"
    r.mkdir()
    g = lambda *a: sp.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    gen = "gen.py"
    (r / gen).write_text("ID = 'base'\n")
    g("init", "-q", "-b", "integration"), g("add", "."), g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    heads = []
    for name in ("sa", "sb"):
        g("checkout", "-qb", name, base)
        (r / gen).write_text(f"ID = '{name}'\n")
        g("commit", "-qam", name)
        heads.append(g("rev-parse", "HEAD"))
    g("checkout", "-q", "integration")

    def rebake(merged):
        rebake.why = "the re-bake's command 2 failed (exit 1): bash sync_openapi_schema.sh: PermissionError: openapi.json"
        return None
    _cand, bad = train.git_merge(str(r), base, heads, "refs/train/t-9", (gen,), rebake, "t")
    assert heads[1] in bad
    row = [x for x in journal.read() if x.get("event") == "rebake"][-1]
    assert not row["ok"] and "command 2 failed" in row["detail"] and "PermissionError" in row["detail"]


def test_a_rungs_facts_are_its_own_thread_s_so_the_swift_selection_never_replaces_the_whole_tests_dirs():
    """train-20261201-214411: the Swift chain and whole-tests ran at once over one shared `rung.last`; the Swift selection replaced
    the whole-tests dirs, so the row named no dirs and all 6 green steps that owed them were held back as not run."""
    import threading
    facts = threading.local()

    def rung():
        pass
    rung.facts = facts
    rows, gate = {}, threading.Barrier(2)

    def go(name, said):
        facts.last = said
        gate.wait()  # both have set their facts before either reads
        rows[name] = train._row(rung, name, True, "", 1.0, "train", "c")
    ts = [threading.Thread(target=go, args=("whole-tests", {"dirs": ["fichero-builder/tests"]})),
          threading.Thread(target=go, args=("swift-tests", {"selection": "whole: more than 150 suites"}))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert rows["whole-tests"]["dirs"] == ["fichero-builder/tests"] and "selection" not in rows["whole-tests"]
    assert rows["swift-tests"]["selection"] == "whole: more than 150 suites" and "dirs" not in rows["swift-tests"]


def test_a_second_batch_on_the_same_base_with_another_selection_does_no_base_run_and_a_new_red_is_still_caught(tmp_path, monkeypatch):
    """The base's judged suites are kept per base sha: a batch whose suites an earlier base run covered reads them, never reruns."""
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    runs = []

    def base_run():
        runs.append(1)
        return {"ok": False, "failing": ["NavTests.a()", "PaneTests.b()"]}
    ok, _ = train.against_base(["NavTests.a()"], "RED", "b" * 40, base_run, ["FicheroTests/NavTests", "FicheroTests/PaneTests"])
    assert ok and runs == [1]
    ok, out = train.against_base(["PaneTests.b()"], "RED", "b" * 40, base_run, ["FicheroTests/PaneTests"])
    assert ok and runs == [1], "a base-red case never blames a step, and no second base run"
    ok, out = train.against_base(["PaneTests.b()", "PaneTests.c()"], "RED", "b" * 40, base_run, ["FicheroTests/PaneTests"])
    assert not ok and "failing: PaneTests.c()" in out and runs == [1], "a new red in the same suite is still caught"
    train.against_base(["ZTests.z()"], "RED", "b" * 40, base_run, ["FicheroTests/ZTests"])
    assert runs == [1, 1], "a suite no base run covered is run"


def test_a_swift_base_result_is_kept_per_base_sha_and_suite_set_and_the_next_train_on_that_base_reuses_it(tmp_path, monkeypatch):
    """#8600 swift-base-cache: the base result is a file keyed by (base sha, suite set); a second train on the same base and suites runs
    no base, whether the base was red or green; another base sha, or a suite set no kept run covers, runs it again."""
    import json

    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    runs = []

    def base_red():
        runs.append("red")
        return {"ok": False, "failing": ["NavTests.a()"]}

    def base_green():
        runs.append("green")
        return {"ok": True}
    suites = ["FicheroTests/NavTests", "FicheroTests/PaneTests"]
    x, y = "a" * 40, "b" * 40
    ok, _ = train.against_base(["NavTests.a()"], "RED", x, base_red, suites)
    kept = sorted(f.name for f in tmp_path.glob(f"swift-base-{x}-*.json"))
    assert ok and len(kept) == 1, "one result file per (base sha, suite set)"
    assert json.loads((tmp_path / kept[0]).read_text()) == {"failing": ["NavTests.a()"], "suites": sorted(suites)}
    ok, _ = train.against_base(["NavTests.a()"], "RED", x, base_red, suites)
    assert ok and runs == ["red"], "the second train on the same base and suites reuses the kept result"
    ok, out = train.against_base(["NavTests.new()"], "RED", x, base_red, suites)
    assert not ok and "failing: NavTests.new()" in out and runs == ["red"], "a red judged against the kept base costs no second base run"
    train.against_base(["NavTests.a()"], "RED", y, base_green, suites)
    assert runs == ["red", "green"], "another base sha misses: the base runs again"
    ok, _ = train.against_base(["NavTests.a()"], "RED", y, base_green, suites)
    assert not ok and runs == ["red", "green"], "a green base is kept too (the case is new against it) and runs once"
    assert sorted(f.name for f in tmp_path.glob(f"swift-base-{x}-*.json")) == kept, "the other base's run did not touch this base's file"


def test_a_train_killed_mid_rungs_resumes_on_its_candidate_and_runs_only_the_rungs_not_passed():
    """2026-12-01/02: a loop restart cut 9 batches; the rungs that had passed ran again from a new merge."""
    heard = []
    w = World()
    steps = [{"key": f"l/{h}", "head": h} for h in "ab"]
    r = train.run_train(steps, merge=w.merge, rung=w.rung, rungs_for=lambda hs: ["build", "swift-tests", "unit"], tid="t1",
                        on_progress=lambda kind, v: heard.append((kind, v)))
    assert [(k, v["name"] if k == "passed" else v) for k, v in heard] == [("candidate", "a+b"), ("passed", "build"), ("passed", "swift-tests"), ("passed", "unit")]
    assert r.result == "green"
    saved = {v["name"]: v for k, v in heard if k == "passed"}
    w2 = World()
    w2.merge = lambda heads: pytest.fail("a resumed train does not merge again")
    r = train.run_train(steps, merge=w2.merge, rung=w2.rung, rungs_for=lambda hs: ["build", "swift-tests", "unit"], tid="t1",
                        resume={"candidate": "a+b", "passed": {n: saved[n] for n in ("build", "swift-tests")}})
    assert w2.runs == [("unit", "a+b")] and r.result == "green" and r.candidate == "a+b" and r.landed == ["l/a", "l/b"]
    assert [x.get("resumed") for x in r.rungs] == [True, True, None]


def test_a_resumed_train_keeps_its_conflicted_step_out_of_the_landed_ones():
    """#7196: the candidate never held a conflicted step; a restart must not count it landed."""
    heard = []
    w = World(conflict="b")
    steps = [{"key": f"l/{h}", "head": h} for h in "ab"]
    names = lambda hs: ["build", "unit"]  # noqa: E731
    train.run_train(steps, merge=w.merge, rung=w.rung, rungs_for=names, tid="t1", on_progress=lambda k, v: heard.append((k, v)))
    assert heard[0] == ("conflicts", {"b": "conflict in b.txt"}) and heard[1] == ("candidate", "a")
    w2 = World(conflict="b")
    w2.merge = lambda heads: pytest.fail("a resumed train does not merge again")
    r = train.run_train(steps, merge=w2.merge, rung=w2.rung, rungs_for=names, tid="t1",
                        resume={"candidate": "a", "passed": {"build": {"name": "build", "ok": True}}, "conflicts": dict(heard[0][1])})
    assert r.landed == ["l/a"] and "l/b" in r.back and r.back["l/b"]["kind"] == "conflict" and r.result == "conflict"


def test_a_resumed_train_reports_the_saved_row_of_a_rung_it_skips():
    w = World()
    saved = {"name": "whole-tests", "ok": True, "seconds": 3.0, "phase": "train", "on": "a", "dirs": ["pkg/tests"]}
    r = train.run_train([{"key": "l/a", "head": "a"}], merge=w.merge, rung=w.rung, rungs_for=lambda hs: ["whole-tests", "unit"], tid="t1",
                        resume={"candidate": "a", "passed": {"whole-tests": saved}})
    assert w.runs == [("unit", "a")] and r.rungs[0] == {**saved, "resumed": True}


def test_the_guards_rung_keeps_the_known_gap_rows_a_step_adds_for_its_own_new_endpoint_and_drops_a_row_for_an_old_one(tmp_path, monkeypatch):
    """#7196: the pinned copy of a known-gaps list was laid over the candidate, so a step's rows for its own new endpoints were dropped."""
    import json
    from pathlib import Path
    from fichero_builder import check_tool, journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / "r"
    (r / "scripts").mkdir(parents=True)
    g = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    gaps, api = "scripts/check_x_known_gaps.json", "api.json"
    (r / "harness.toml").write_text('[check]\ncheck_paths = ["scripts/", "harness.toml"]\nroutes_file = "api.json"\nguard_glob = "scripts/check_*.py"\n')
    (r / "scripts/check_x.py").write_text("")
    (r / gaps).write_text(json.dumps({"GET /old": "#1 old"}))
    (r / api).write_text(json.dumps({"paths": {"/old": {"get": {}}, "/x": {"get": {}}}}))
    g("init", "-q", "-b", "integration"), g("add", "."), g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    pinned = tmp_path / "pinned"
    subprocess.run(["git", "clone", "-q", str(r), str(pinned)], check=True)

    def step(rows, paths):
        g("checkout", "-q", base)
        (r / gaps).write_text(json.dumps({"GET /old": "#1 old", **rows}))
        (r / api).write_text(json.dumps({"paths": {"/old": {"get": {}}, "/x": {"get": {}}, **paths}}))
        g("commit", "-qam", "step")
        return g("rev-parse", "HEAD")
    seen = []

    def guards(tree, cfg, files):
        seen.append(json.loads((Path(tree) / gaps).read_text()))
        return {"ok": True, "results": []}
    monkeypatch.setattr(check_tool, "guards", guards)
    for rows, paths, kept in (({"POST /new": "#2 new"}, {"/new": {"post": {}}}, True), ({"GET /x": "#2 a gap on an endpoint base already has"}, {}, False)):
        h = step(rows, paths)
        _merge, rung, _for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
        cand, _bad = _merge([h])
        ok, _said = rung("guards", cand)
        assert ok and (set(seen[-1]) - {"GET /old"} == set(rows)) is kept, (rows, seen[-1])


def test_the_guards_rung_judges_a_step_with_the_guard_data_its_approve_keeps_and_without_one_the_pinned_copy(tmp_path, monkeypatch):
    """#7728: a step green at guards on its approved guard data went red in the train, which laid the pinned copy over the candidate."""
    import json
    from pathlib import Path
    from fichero_builder import check_tool, journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / "r"
    (r / "scripts").mkdir(parents=True)
    g = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    data = "scripts/check_x_known_gaps.json"
    (r / "harness.toml").write_text('[check]\ncheck_paths = ["scripts/", "harness.toml"]\nguard_glob = "scripts/check_*.py"\n')
    (r / "scripts/check_x.py").write_text("")
    (r / data).write_text(json.dumps({"GET /old": "#1"}))
    g("init", "-q", "-b", "integration"), g("add", "."), g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    subprocess.run(["git", "clone", "-q", str(r), str(tmp_path / "pinned")], check=True)
    (r / data).write_text(json.dumps({"GET /old": "#1", "GET /seeded": "#2"}))
    g("commit", "-qam", "step")
    h = g("rev-parse", "HEAD")
    seen = []
    monkeypatch.setattr(check_tool, "guards", lambda tree, cfg, files: seen.append(json.loads((Path(tree) / data).read_text())) or {"ok": True, "results": []})
    for approved, want in (({}, {"GET /old"}), ({h: (data,)}, {"GET /old", "GET /seeded"})):
        merge, rung, _for = train.real_runners(r, "integration", str(tmp_path / "pinned"), "t-1", base=base, guard_data=approved)
        cand, _bad = merge([h])
        assert rung("guards", cand)[0] and set(seen[-1]) == want, (approved, seen[-1])


def _real_rung(monkeypatch, tmp_path, swift_results, routed=None, real_kw=None, pinned="pin", base_files=None, **cfg_kw):
    """`real_runners`' rung over a one-commit repo, with every runner call replaced: `swift_tests` answers from `swift_results` in turn."""
    import subprocess as sp
    from fichero_builder import check_tool, jail, journal, land_tool
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / f"r{len(list(tmp_path.glob('r*')))}"
    r.mkdir()
    sp.run(["git", "init", "-q", "-b", "integration", str(r)], check=True)
    for name, text in (base_files or {}).items():  # files the base commit already holds
        (r / name).parent.mkdir(parents=True, exist_ok=True)
        (r / name).write_text(text)
        sp.run(["git", "-C", str(r), "add", name], check=True)
    sp.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    head = sp.run(["git", "-C", str(r), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    cfg = check_tool.Config(build_remote="imac:/g1", remotes=("imac:/g1", "air:/g"), **cfg_kw)
    calls = []
    monkeypatch.setattr(check_tool, "load", lambda pinned: cfg)
    monkeypatch.setattr(jail, "load", lambda pinned: None)
    monkeypatch.setattr(check_tool, "_jail_enter", lambda j: None)
    monkeypatch.setattr(check_tool, "_jail_exit", lambda: None)
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tmp_path / "tree"))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "contract_types", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "swift_affected", lambda *a, **k: ["T/S"])
    monkeypatch.setattr(check_tool, "routed", routed or (lambda c, *a, **k: c))
    monkeypatch.setattr(land_tool, "resolve_branch", lambda repo, branch: head)

    def swift_tests(tree, c, sel, left):
        calls.append(c.build_remote)
        return swift_results.pop(0)
    monkeypatch.setattr(check_tool, "swift_tests", swift_tests)
    merge, rung, _ = train.real_runners(r, "integration", pinned, "t", **(real_kw or {}))
    return rung, head, calls


def test_a_swift_run_that_did_not_run_is_retried_on_another_runner_and_a_second_not_run_is_held_never_red(monkeypatch, tmp_path):
    """Any `not_run` row that is not ok (not only the 'could not run the tests' text) goes to the other runner once; a second one is held."""
    not_run = {"ok": False, "not_run": True, "stdout_tail": "NOT RUN: the runner's build tree is gone"}
    rung, head, calls = _real_rung(monkeypatch, tmp_path, [dict(not_run), {"ok": True, "results": [{}], "stdout_tail": "ok"}])
    ok, _ = rung("swift-tests", head)
    assert ok is True and calls == ["imac:/g1", "air:/g"], "retried once on the other runner, whose green stands"
    rung, head, calls = _real_rung(monkeypatch, tmp_path, [dict(not_run), dict(not_run)])
    ok, out = rung("swift-tests", head)
    assert ok is None and "NOT RUN" in out and calls == ["imac:/g1", "air:/g"], "still not run: held (None), never red"


def test_a_not_run_swift_row_is_not_retried_on_a_runner_the_router_dropped(monkeypatch, tmp_path):
    from dataclasses import replace
    not_run = {"ok": False, "not_run": True, "stdout_tail": "NOT RUN: no runner fits"}
    rung, head, calls = _real_rung(monkeypatch, tmp_path, [dict(not_run), {"ok": True, "results": [{}]}],
                                   routed=lambda c, *a, **k: replace(c, build_remote="", build_remotes=()))
    ok, out = rung("swift-tests", head)
    assert ok is None and "NOT RUN" in out and calls == [""], "one call, no retry on the raw [check].remote list"


def test_a_check_that_did_not_run_is_held_not_red_for_every_rung(monkeypatch, tmp_path):
    from fichero_builder import check_tool
    rung, head, _ = _real_rung(monkeypatch, tmp_path, [])
    monkeypatch.setattr(check_tool, "build", lambda *a, **k: {"ok": False, "not_run": True, "stdout_tail": "NOT RUN: no runner image"})
    ok, out = rung("build", head)
    assert ok is None and "NOT RUN" in out


def test_a_base_run_that_was_itself_cut_early_is_not_kept_as_covering_the_selection(tmp_path, monkeypatch):
    """Review of #6589: a base run cut early was kept as having run all 126 suites, so a later narrow batch on that base never ran the
    base (a base red in a suite that never ran was blamed on a step) and base-reds.json lost the cases that never ran. An early base
    is never kept and prunes nothing; train-20261207-111304: it still judges by the cases that ran and failed there (a 386 s base run
    read as not run, train after train), and only one that failed no case judges nothing."""
    import json

    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / train.BASE_REDS).write_text(json.dumps({"S100Tests/kept()": {"first_seen": 1.0, "line": "", "base": "b0"}}))
    sel = [f"FicheroTests/S{i}Tests" for i in range(126)]
    r = {"ok": False, "failing": [f"case {i} works" for i in range(475)], "ran_failing": ["case 1 works"], "failures": 1, "early": True,
         "seconds": 94.0}
    ok, said, facts = train.swift_judge(r, "tail", "b7", "FicheroTests",
                                        lambda s: {"ok": False, "early": True, "failing": ["case 1 works"], "ran_failing": ["case 1 works"]},
                                        selection=sel, time_left=1000)
    assert ok is None and facts.get("base_red") and not facts.get("base_not_run"), "the one case fails on the early base too: a base red"
    assert not list(tmp_path.glob("swift-base-b7-*.json")), "an early base run is never kept as covering the selection"
    assert "S100Tests/kept()" in json.loads((tmp_path / train.BASE_REDS).read_text()), "a case in a suite that never ran keeps its entry"
    ok, said, facts = train.swift_judge({**r, "ran_failing": ["case 1 works", "case 2 works"]}, "tail", "b7", "FicheroTests",
                                        lambda s: {"ok": False, "early": True, "failing": ["case 1 works"], "ran_failing": ["case 1 works"]},
                                        selection=sel, time_left=1000)
    assert ok is False and "RED: 1 case(s) fail on the candidate and pass on the base" in said and "failing: case 2 works" in said
    assert not facts.get("base_not_run") and not list(tmp_path.glob("swift-base-b7-*.json"))
    ok, said, facts = train.swift_judge(r, "tail", "b8", "FicheroTests", lambda s: {"ok": False, "early": True, "failing": ["x"], "ran_failing": []},
                                        selection=sel, time_left=1000)
    assert ok is None and "the base could not run" in said and facts["base_not_run"], "an early base that failed no case judges nothing"


def test_a_base_swift_run_that_ran_no_suite_is_never_called_green():
    """train-20261207-111304: a Swift red naming no case was tried on the base, whose own diff is empty: no suite ran in 1.6 s and the
    row said `green: the red is the steps'`. It judges nothing and says so; the search goes on."""
    def rung(name, cand, only=()):
        if cand == "base":
            rung.last = {"selection": "no suite affected"}
            return True, "swift-tests: no Swift test suite the train's Swift diff can affect"
        return (name != "swift-tests"), "swift-tests red, no case named"
    rung.last = {}
    res = train.run_train([{"key": "a/1", "head": "h1"}, {"key": "b/1", "head": "h2"}], merge=lambda hs: ("+".join(hs) or "base", {}), rung=rung,
                          rungs_for=lambda hs: ["swift-tests"], tid="t", touches_swift=lambda h: True)
    assert "swift-tests on the base: no suite ran there, it judges nothing: the search goes on" in res.bisect
    assert not any("green: the red is the steps'" in b for b in res.bisect) and res.back, "the search went on and named a step"


def test_an_empty_swift_selection_is_labelled_no_suite_affected():
    """The 5.2 s green swift-tests rung on 0098c4a2 read `whole: more than 150 suites` in the journal: no suite was affected."""
    from fichero_builder import check_tool
    cfg = check_tool.Config(swift_test_target="FicheroTests", swift_test_dir="fichero/Tests/Unit")
    assert train.swift_selection_label([], ["fichero/fichero/A.swift"], cfg, False) == "no suite affected"
    assert train.swift_selection_label(["FicheroTests/A", "FicheroTests/B"], [], cfg, False) == "2 suite(s)"
    assert train.swift_selection_label(None, ["fichero/fichero/A.swift"], cfg, False) == "whole: more than 150 suites"
    assert train.swift_selection_label(None, [], check_tool.Config(), False).startswith("whole: no [check].swift_test_target")


def test_a_wide_swift_red_with_no_suite_read_runs_the_same_selection_once_on_the_base_and_a_base_red_sends_no_step_back(tmp_path, monkeypatch):
    """train-20261203-214318: 126 suites selected, 475 failing names none of which reads as a suite; the base never ran, burn-1 was sent
    back and the train size halved, though no wide Swift selection had passed on the land branch. With no suite read (or a run cut
    early) the base runs the SAME selection once, when it is at most SWIFT_SELECT_MAX suites and the train has the time."""
    import json

    from fichero_builder import check_tool, journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    sel = [f"FicheroTests/S{i}Tests" for i in range(126)]
    ran_failing = [f"case {i} works" for i in range(60)]
    r = {"ok": False, "failing": [f"case {i} works" for i in range(475)], "ran_failing": ran_failing, "failures": 60, "early": True,
         "seconds": 94.0}
    ran = []

    def base(result):
        return lambda s: ran.append(s) or result
    ok, said, facts = train.swift_judge(r, "tail", "b1", "FicheroTests",
                                        base({"ok": False, "failing": [f"case {i} works" for i in range(475)], "ran_failing": ran_failing,
                                              "failures": 60}), selection=sel, time_left=1000)
    assert ok is None and ran == [sel] and facts["base_red"] and facts["base_selection"] == "126 suite(s)" and "base_seconds" in facts
    assert "case 1 works" in json.loads((tmp_path / train.BASE_REDS).read_text())
    assert any(x.get("state") == "base-reds" for x in journal.read())
    ran.clear()
    ok, said, facts = train.swift_judge(r, "tail", "b1", "FicheroTests", base({"ok": True}), selection=sel, time_left=1000)
    assert ok is None and ran == [] and facts["base_red"], "the base's kept run is read back: a later train on that base runs no base"
    (tmp_path / train.BASE_REDS).unlink()  # the listed cases are base reds without a base run: this one is judged by a base that ran
    ok, said, facts = train.swift_judge(r, "tail", "b5", "FicheroTests", base({"ok": False, "failing": ["case 1 works"], "failures": 1}),
                                        selection=sel, time_left=1000)
    assert ok is False and ran == [sel] and not facts.get("base_red"), "one base red never hides the candidate's 59 new reds"
    assert "RED: 59 case(s) fail on the candidate and pass on the base" in said and "case 474 works" not in said.split("\n")[1]
    ran.clear()
    ok, said, facts = train.swift_judge({**r, "failing": ["FooTests/a()"], "ran_failing": ["FooTests/a()"]}, "tail", "b6", "FicheroTests",
                                        base({"ok": False, "failing": ["BarTests/b()"]}), selection=sel, time_left=1000)
    assert ok is False and said.startswith("RED: 1 case(s) fail on the candidate and pass on the base"), "early with suites read: 192626"
    ran.clear()
    ok, said, facts = train.swift_judge(r, "tail", "b2", "FicheroTests", base({"ok": True}), selection=sel, time_left=1000)
    assert ok is False and ran == [sel] and "RED: 60 case(s)" in said and not facts.get("base_red"), "green on the base: the red stands"
    assert (tmp_path / [f.name for f in tmp_path.glob("swift-base-b2-*.json")][0]).exists(), "a green base run is kept too"
    ran.clear()
    ok, said, facts = train.swift_judge(r, "tail", "b3", "FicheroTests", base({"ok": False, "not_run": True}), selection=sel, time_left=1000)
    assert ok is None and ran == [sel] and "the run ended early, see tail: the base could not run" in said and facts["base_not_run"]
    ran.clear()
    for s, left in ((sel + [f"FicheroTests/T{i}Tests" for i in range(check_tool.SWIFT_SELECT_MAX + 1 - len(sel))], 1000), (None, 1000), (sel, 50)):
        ok, _said, _facts = train.swift_judge(r, "tail", "b4", "FicheroTests", base({"ok": False, "failing": ["x"]}), selection=s, time_left=left)
        assert ok is False and ran == [], (s and len(s), left)
    calls = []

    def rung(name, cand, only=()):
        calls.append((name, cand))
        rung.last = {"base_red": True} if name == "swift-tests" else {}
        return (None, "swift-tests: red on the base too") if name == "swift-tests" else (True, "ok")
    rung.last = {}
    res = train.run_train([{"key": f"l/{h}", "head": h} for h in "ab"], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                          rungs_for=lambda hs: ["build", "swift-tests"], tid="t", touches_swift=lambda h: True)
    assert res.result == "unresolved" and not res.back and res.again == ["l/a", "l/b"] and res.base_red
    assert [c for n, c in calls if n == "swift-tests"] == ["a+b"], "no step searched alone"
    assert "no step is sent back" in res.bisect[-1]
    cfg = train.Cfg(max_steps=6)
    assert train.size_after(4, res, cfg) == 4 and train.size_after(4, train.Result(id="x", result="red"), cfg) == 2


def test_a_mixed_train_whose_swift_rung_is_not_run_lands_the_rest_after_its_rungs_rerun_and_names_the_aside(tmp_path, monkeypatch):
    """dev-workflows.check.swift-tests-command (2026-12-04 09:39-12:19: six trains cancelled on a Swift NOT RUN, nothing landed, while
    most of their steps changed no app path): the app steps are set aside, the rest lands after its non-Swift rungs re-ran on it."""
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    train._flaky_save({"FicheroTests/A/a()": {"failed_at": 0, "passes": 2}})
    flaky = train._flaky_file().read_text()
    runs = []

    def go(unit_red=(), app="a", heads="abc"):
        runs.clear()

        def rung(name, cand, only=()):
            runs.append((name, cand))
            if name == "swift-tests":
                return None, "swift-tests: NOT RUN: the test runner hung"
            return not (name == "unit" and cand in unit_red), f"{name} on {cand}"
        return train.run_train([{"key": f"l/{h}", "head": h} for h in heads], merge=lambda hs: ("+".join(hs), {}), rung=rung, tid="t",
                               rungs_for=lambda hs: (["build", "swift-tests"] if any(h in app for h in hs) else []) + ["guards", "unit"],
                               touches_app=lambda h: h in app)
    r = go()
    assert (r.result, r.landed, r.again, r.aside, r.back, r.candidate) == ("green", ["l/b", "l/c"], ["l/a"], ["l/a"], {}, "b+c")
    assert runs == [("build", "a+b+c"), ("swift-tests", "a+b+c"), ("guards", "b+c"), ("unit", "b+c")], "no Swift rung on the rest"
    assert any("set aside" in x and "l/a" in x for x in r.bisect)
    assert train._flaky_file().read_text() == flaky, "no Swift case ran: no flaky case passed one more train"
    r = go(unit_red={"b+c"})
    assert (r.result, r.landed, r.again, r.aside, r.back) == ("unresolved", [], ["l/a", "l/b", "l/c"], ["l/a"], {}), "red on the rest: all wait"
    r = go(app="abc")
    assert (r.result, r.landed, r.again, r.aside) == ("swift-held", [], ["l/a", "l/b", "l/c"], []), "every step an app step: swift-held (local.reliable.swift-held-is-its-own-result)"
    # the queue: the train row names the aside; the size memory and the recent results are untouched
    from test_train_queue import Trained
    from fichero_builder import queue
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n')
    monkeypatch.setattr(queue, "TRAIN_SIZE", [3])
    monkeypatch.setattr(queue, "RECENT", ["red"])
    monkeypatch.setattr(queue, "MEMORY_READ", [True])
    monkeypatch.setattr(queue, "CYCLES_SEEN", set())
    t = Trained(tmp_path, lambda: 1000.0, ["1", "2", "3"], cfg=train.Cfg(min_steps=3))
    lanes = queue.load()
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=100 + i)
    queue.save(lanes)
    t.fake.procs.train_run = lambda spec, tid: train.run_train(
        spec, merge=lambda hs: ("+".join(hs), {}), tid=tid, touches_app=lambda h: h == "h1",
        rung=lambda name, cand, only=(): ((None, "NOT RUN") if name == "swift-tests" else (True, "ok")),
        rungs_for=lambda hs: (["build", "swift-tests"] if "h1" in hs else []) + ["unit"])
    queue.train_when_due(t.fake.procs, None)
    (row,) = [x for x in journal.read() if x["event"] == "train" and x.get("result")]
    assert (row["result"], row["landed"], row["again"], row["aside"]) == ("green", ["l2/2", "l3/3"], ["l1/1"], ["l1/1"])
    assert queue.TRAIN_SIZE == [3] and queue.RECENT == ["red"]


def _commit_file(repo, path: str) -> str:
    import subprocess as sp
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_text("x\n")
    sp.run(["git", "-C", str(repo), "add", path], check=True)
    sp.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", path], check=True)
    return sp.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()


def _empty_selection_rung(monkeypatch, tmp_path, path, **cfg_kw):
    """`real_runners`' swift-tests rung over a candidate that adds `path`, with no suite affected; (ok, out, row, the selections run)."""
    from fichero_builder import check_tool
    rung, _head, _ = _real_rung(monkeypatch, tmp_path, [], build_paths=("fichero/",), **cfg_kw)
    monkeypatch.setattr(check_tool, "swift_affected", lambda *a, **k: [])
    ran = []

    def swift_tests(tree, c, sel, left):
        ran.append(list(sel))
        return {"ok": True, "results": [{}], "stdout_tail": "swift-tests: 9 tests, 0 failed"}
    monkeypatch.setattr(check_tool, "swift_tests", swift_tests)
    cand = _commit_file(tmp_path / "r0", path)
    ok, out = rung("swift-tests", cand)
    return ok, out, train._row(rung, "swift-tests", ok, out, 1.0, "train", cand), ran


def test_an_empty_swift_selection_over_a_compiled_swift_file_runs_the_smoke_set(monkeypatch, tmp_path):
    """#6589 (trains 003125, 050436, 060446-2, 085413, 132509): a diff of generated contract Swift that no test names selected no
    suite, and the rung was green in 6-42 s with no Swift test run. It runs [check].swift_smoke instead."""
    smoke = ("FicheroTests/ContractCompatibilityTests", "FicheroTests/AppEngineContractTests")
    ok, _out, row, ran = _empty_selection_rung(monkeypatch, tmp_path, "fichero/client/ContractIdentity.generated.swift", swift_smoke=smoke)
    assert ran == [list(smoke)] and ok is True
    assert row["selection"] == "no suite affected: the smoke set, 2 suite(s)"


def test_an_empty_swift_selection_with_no_compiled_swift_file_skips_the_rung(monkeypatch, tmp_path):
    ok, out, row, ran = _empty_selection_rung(monkeypatch, tmp_path, "fichero/README.md", swift_smoke=("FicheroTests/ContractCompatibilityTests",))
    assert ran == [] and ok is True and "no Swift test suite" in out and row["selection"] == "no suite affected"


def test_an_empty_swift_selection_over_compiled_swift_with_no_smoke_set_is_held_never_green(monkeypatch, tmp_path):
    ok, out, _row, ran = _empty_selection_rung(monkeypatch, tmp_path, "fichero/client/ContractIdentity.generated.swift")
    assert ran == [] and ok is None and "[check].swift_smoke" in out


def _wide_selection_rung(monkeypatch, tmp_path, **cfg_kw):
    """The swift-tests rung over a Swift diff whose selection is over SWIFT_SELECT_MAX suites (swift_affected says None); (ok, row, runs)."""
    from fichero_builder import check_tool
    rung, _head, _ = _real_rung(monkeypatch, tmp_path, [], build_paths=("fichero/",), swift_test_target="FicheroTests", swift_test_dir="fichero/Tests/Unit", **cfg_kw)
    monkeypatch.setattr(check_tool, "swift_affected", lambda *a, **k: None)
    ran = []

    def swift_tests(tree, c, sel, left):
        ran.append(list(sel))
        return {"ok": True, "results": [{}], "stdout_tail": "swift-tests: 9 tests, 0 failed"}
    monkeypatch.setattr(check_tool, "swift_tests", swift_tests)
    cand = _commit_file(tmp_path / "r0", "fichero/fichero/Views/Wide.swift")
    ok, out = rung("swift-tests", cand)
    return ok, train._row(rung, "swift-tests", ok, out, 1.0, "train", cand), ran


def test_a_swift_selection_over_the_cap_runs_the_smoke_set_not_the_whole_plan(monkeypatch, tmp_path):
    smoke = ("FicheroTests/ContractCompatibilityTests", "FicheroTests/AppEngineContractTests")
    ok, row, ran = _wide_selection_rung(monkeypatch, tmp_path, swift_smoke=smoke)
    assert ok is True and ran == [list(smoke)]
    assert row["selection"] == "more than 150 suites: the smoke set, 2 suite(s); the whole plan is for the tip watch and the daily build"


def test_a_swift_selection_over_the_cap_with_no_smoke_set_runs_the_whole_plan(monkeypatch, tmp_path):
    ok, row, ran = _wide_selection_rung(monkeypatch, tmp_path)
    assert ok is True and ran == [[]] and row["selection"].startswith("whole: more than 150 suites")


def _plan(timeout: int, skip=("A",)) -> str:
    import json
    return json.dumps({"configurations": [{"name": "c", "options": {"defaultTestExecutionTimeAllowance": timeout}}],
                       "testTargets": [{"target": {"name": "FicheroTests"}, "skippedTests": list(skip)}]})


def _plan_rung(monkeypatch, tmp_path, new_plan: str, **cfg_kw):
    """The swift-tests rung over a candidate that rewrites the unit test plan (the base holds a timeout of 60); (ok, row, runs)."""
    from fichero_builder import check_tool
    path = "fichero/Tests/plans/fichero.xctestplan"
    real_affected = check_tool.swift_affected
    rung, _head, _ = _real_rung(monkeypatch, tmp_path, [], build_paths=("fichero/",), swift_test_target="FicheroTests", swift_test_dir="fichero/Tests/Unit",
                                swift_tests=("xb", "-testPlan", "fichero"), base_files={path: _plan(60)}, **cfg_kw)
    monkeypatch.setattr(check_tool, "swift_affected", check_tool.swift_affected.__wrapped__ if hasattr(check_tool.swift_affected, "__wrapped__") else check_tool.swift_affected)
    monkeypatch.setattr(check_tool, "swift_affected", real_affected)
    ran = []

    def swift_tests(tree, c, sel, left):
        ran.append(list(sel))
        return {"ok": True, "results": [{}], "stdout_tail": "swift-tests: 9 tests, 0 failed"}
    monkeypatch.setattr(check_tool, "swift_tests", swift_tests)
    r = tmp_path / "r0"
    (r / path).write_text(new_plan)
    import subprocess as sp
    sp.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "plan"], check=True)
    cand = sp.run(["git", "-C", str(r), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    ok, out = rung("swift-tests", cand)
    return ok, train._row(rung, "swift-tests", ok, out, 1.0, "train", cand), ran


def test_xctestplan_timeout_edit_falls_back_to_smoke_on_train(monkeypatch, tmp_path):
    """local.train.xctestplan-options-run-smoke: a unit-plan diff that changes no test target and no skipped test (a timeout) is no
    build input that makes the train run the whole plan: the smoke set runs."""
    smoke = ("FicheroTests/ContractCompatibilityTests",)
    ok, row, ran = _plan_rung(monkeypatch, tmp_path, _plan(120), swift_smoke=smoke)
    assert ok is True and ran == [list(smoke)], "the smoke set, not the whole plan"
    assert row["selection"].startswith("no suite affected: the smoke set")


def test_xctestplan_skip_edit_still_runs_the_whole_plan_on_train(monkeypatch, tmp_path):
    smoke = ("FicheroTests/ContractCompatibilityTests",)
    ok, row, ran = _plan_rung(monkeypatch, tmp_path, _plan(60, skip=("A", "B")), swift_smoke=smoke)
    assert ok is True and ran == [[]] and "fichero.xctestplan" in row["selection"]


def test_the_five_areas_by_what_a_diff_touches():
    """#9183: builder (fichero-builder/ and scripts/ only), engine (Python outside it), app (Swift only), app+engine (both), docs."""
    bp, gi = ("fichero/",), {}
    got = {
        "builder": ["fichero-builder/fichero_builder/train.py", "scripts/check_x.py"], "engine": ["fichero-server/src/a.py", "fichero-cli/b.py"],
        "app": ["fichero/A.swift"], "app+engine": ["fichero/A.swift", "fichero-server/src/a.py"], "docs": ["docs/a.md"]}
    assert {a: train.area_of(f, bp, gi) for a, f in got.items()} == {a: a for a in got}
    assert train.area_of(["fichero-builder/x.py", "fichero-server/src/a.py"], bp, gi) == "engine", "builder and engine files together: the wider Python area"
    assert train.area_of(["fichero/A.swift", "fichero-builder/x.py"], bp, gi) == "app+engine"
    assert train.area_of(["fichero/A.swift", "docs/a.md"], bp, gi) == "app", "a doc beside Swift is no Python"


def test_a_diff_is_docs_only_when_every_path_is_docs_and_none_is_a_file_a_guard_reads():
    """local.train.one-area-per-train: docs, app (any build path), other; an unreadable or empty diff is app."""
    gi = {"check_agents": ["AGENTS.md", "fichero-server/src"], "check_spec": ["docs/contributor_manual", "scripts"]}
    bp = ("fichero/",)
    assert train.area_of(["docs/a.md", "README.md"], bp, gi) == "docs"
    assert train.area_of(["docs/contributor_manual/specs/x.md"], bp, gi) == "docs", "the docs train runs the guards its diff touches"
    assert train.area_of(["docs/a.md", "AGENTS.md"], bp, gi) == "engine", "a file a guard reads is not docs (#9183: a non-Python, non-doc file a guard reads goes to engine)"
    assert train.area_of(["docs/a.md", "fichero/x.swift"], bp, gi) == "app"
    assert train.area_of(["scripts/x.py"], bp, gi) == "builder"
    assert train.area_of(["fichero-server/src/fichero_server/resources/prompts/catalogue/x.md"], bp, gi) == "engine", "a prompt the server loads is code"
    assert train.area_of(["fichero/AGENTS.md"], bp, gi) == "app" and train.area_of(["docs/a.md", "fichero/AGENTS.md"], bp, gi) == "app"
    assert train.area_of(None, bp, gi) == "app" and train.area_of([], bp, gi) == "app"


# local.train.runner-trouble-is-not-red: [train].infra_is_not_red

class InfraWorld(World):
    """`whole-tests` proves nothing (its runner is unreachable) until `ok_on_retry`; every rung call is kept with its retry flag."""

    def __init__(self, infra_runners=("imac:/g1", "air:/g"), **kw):
        super().__init__(**kw)
        self.infra_runners, self.calls = list(infra_runners), []

    def rung(self, name, cand, only=(), retry=False):
        self.calls.append((name, retry))
        self.runs.append((name, cand))
        self.rung_facts.last = {}
        if name == "whole-tests":
            runner = self.infra_runners[1 if retry else 0] if self.infra_runners else ""
            if runner:
                self.rung_facts.last = {"infra": "no check runner answered", "runner": runner}
                return False, "NOT RUN: no check runner answered"
        return True, "ok"

    def go(self, heads, infra=True, names=("build", "whole-tests", "unit")):
        steps = [{"key": f"l/{h}", "head": h} for h in heads]
        self.rung_facts = type("F", (), {"last": {}})()
        fn = self.rung
        fn2 = lambda name, cand, **kw: fn(name, cand, **kw)  # noqa: E731
        fn2.facts = self.rung_facts
        return train.run_train(steps, merge=self.merge, rung=fn2, rungs_for=lambda hs: list(names), tid="t1", infra=infra)


def test_an_unreachable_check_remote_on_the_whole_tests_rung_is_infra_with_one_retry_on_the_second_runner():
    w = InfraWorld()
    r = w.go(["a", "b", "c", "d"])
    assert r.result == "infra" and not r.back and not r.landed and r.again == ["l/a", "l/b", "l/c", "l/d"]
    assert [c for c in w.calls if c[0] == "whole-tests"] == [("whole-tests", False), ("whole-tests", True)], "one retry, no more"
    assert r.runner == "air:/g" and "whole-tests" in r.why
    cfg = train.Cfg()
    assert train.size_after(4, r, cfg) == 4, "the size memory is left alone"
    assert r.result in train.NO_VERDICT, "the queue leaves the recent list and the second-train gate's input alone"


@pytest.mark.parametrize("second", ["not-run", "red", "green"])
def test_with_infra_is_not_red_a_base_that_did_not_run_gets_one_retry_and_then_is_infra(second):
    """#8091 (trains 061414, 063216: "unresolved" twice, no retry): a whole-tests rung held because its base did not run is retried once
    with infra_is_not_red; a second base-not-run ends the train `infra` (never unresolved), a verdict on the retry stands."""
    calls = []

    def rung(name, cand, only=(), retry=False):
        calls.append((name, retry))
        rung.facts.last = {}
        if name != "whole-tests":
            return True, "ok"
        if not retry or second == "not-run":
            rung.facts.last = {"base_not_run": True}
            return None, "whole-tests: the base b did not run: it judges nothing (the base stopped after 0 package(s): Timeout)"
        return (second == "green"), "FAILED p/tests/test_a.py::t"
    rung.facts = type("F", (), {"last": {}})()
    go = lambda infra: train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("+".join(hs), {}), rung=rung,  # noqa: E731
                                       rungs_for=lambda hs: ["whole-tests", "unit"], tid="t", infra=infra)
    r = go(True)
    assert [c for c in calls if c[0] == "whole-tests"][:2] == [("whole-tests", False), ("whole-tests", True)] and calls.count(("whole-tests", True)) == 1, "one retry"
    assert r.result == "infra" if second == "not-run" else r.result != "infra" and (second != "green" or r.result == "green")
    if second == "not-run":
        assert "the base did not run" in r.why and r.again == ["l/a"] and not r.back
    calls.clear()
    assert go(False).result == "unresolved" and calls.count(("whole-tests", True)) == 0, "off: as before, held and unresolved"


def test_a_retry_on_the_second_runner_that_answers_is_a_normal_green():
    w = InfraWorld(infra_runners=())
    assert w.go(["a", "b"]).result == "green"


def test_a_rung_that_proves_nothing_is_red_with_the_key_off():
    r = InfraWorld().go(["a", "b", "c", "d"], infra=False)
    w_calls_once = lambda res: not res.runner  # noqa: E731
    assert r.result == "unresolved" and w_calls_once(r), "off: today's behaviour, the rung is a red the search cannot place; no infra result"


def test_a_build_row_with_exit_0_and_no_ratchet_row_is_never_red():
    assert train.infra_of_build({"ok": False, "exit_code": 0, "stdout_tail": "** BUILD SUCCEEDED **"}), "exit 0 and red: infra"
    assert train.infra_of_build({"ok": False, "exit_code": 65, "stdout_tail": "** BUILD SUCCEEDED **\nkilled"}), "BUILD SUCCEEDED with no reason: infra"
    assert train.infra_of_build({"ok": False, "exit_code": 0, "warnings_grew": True, "stdout_tail": "new warning"}) == "", "a ratchet row naming a warning is red"
    assert train.infra_of_build({"ok": False, "exit_code": 65, "stdout_tail": "x", "errors": "a.swift:1:1: error: boom"}) == "", "a compiler error is red"
    assert train.infra_of_build({"ok": True, "exit_code": 0}) == ""


def test_a_rung_past_the_train_limit_is_killed_with_its_children(tmp_path):
    import os
    import time
    from fichero_builder import check_tool
    pidfile = tmp_path / "child.pid"
    check_tool.TRAIN_LIMIT.at = time.time() + 1.5
    t0 = time.time()
    try:
        r = check_tool.run_command("limit", ["sh", "-c", f"sleep 300 & echo $! > {pidfile}; wait"], tmp_path, 300, {"PATH": os.environ["PATH"]}, as_jail=False)
    finally:
        check_tool.TRAIN_LIMIT.at = None
    assert time.time() - t0 < 30 and r["timed_out"] and not r["ok"]
    pid = int(pidfile.read_text())
    time.sleep(0.5)
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_a_train_stopped_by_the_loop_is_interrupted_and_leaves_the_memory_alone():
    w = World()
    train.INTERRUPT.set()
    try:
        r = w.go(["a", "b", "c", "d"])
    finally:
        train.INTERRUPT.clear()
    assert r.result == "interrupted" and not r.back and r.again == ["l/a", "l/b", "l/c", "l/d"]
    assert train.size_after(4, r, train.Cfg()) == 4 and r.result in train.NO_VERDICT


def test_an_unknown_rule_name_starts_no_train_and_alerts_once_over_three_turns(tmp_path, monkeypatch):
    from test_train_queue import Trained
    from fichero_builder import journal, queue
    (tmp_path / "harness.toml").write_text('[check]\nautofix = ["no-such-class"]\n')
    t = Trained(tmp_path, lambda: 1000.0, ["1", "2", "3", "4"], cfg=train.Cfg(min_steps=1, infra_is_not_red=True))
    t.fake.procs.root = str(tmp_path)
    alerts = []
    monkeypatch.setattr(queue, "alert", lambda *a, **k: alerts.append(a) or "id")
    monkeypatch.setattr(queue, "RULES_ALERT", [""])
    for _ in range(3):
        queue.train_when_due(t.fake.procs, None)
    assert len(alerts) == 1 and "no-such-class" in alerts[0][2] and not t.trains, "one alert, no train, no row per attempt"
    assert not [x for x in journal.read() if x["event"] == "train"]


# local.train.python-rungs-at-once: [train].python_at_once

def _at_once(rung, names, **kw):
    return train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), rung=rung, rungs_for=lambda hs: list(names), tid="t",
                           python_at_once=True, **kw)


def test_five_python_rungs_of_a_minute_finish_in_under_ninety_seconds_on_five_slots():
    import threading
    import time as _t
    names = ["guards", "whole-tests", "unit", "security", "perf"]
    barrier = threading.Barrier(5, timeout=5)  # all five are in flight together, or the barrier breaks

    def rung(name, cand, only=()):
        barrier.wait()
        return True, "ok"
    t0 = _t.time()
    res = _at_once(rung, names)
    assert res.result == "green" and sorted(r["name"] for r in res.rungs) == sorted(names)
    assert _t.time() - t0 < 5, "five rungs of 60 s on five slots: one rung's time, not the sum"


def test_two_red_rungs_are_both_in_the_train_row_and_in_the_one_fix_brief():
    res = _at_once(lambda n, c, only=(): (n not in ("guards", "unit"), f"{n} red"), ["guards", "whole-tests", "unit"])
    assert sorted(r["name"] for r in res.rungs if not r["ok"] and r["phase"] == "train") == ["guards", "unit"]
    brief = res.back["l/a"]["findings"]
    assert "guards red" in brief and "unit red" in brief, brief


def test_with_the_key_on_no_engine_test_may_fall_back_to_this_mac_and_with_it_off_one_may(monkeypatch, tmp_path):
    from fichero_builder import check_tool
    for key, expect in ((True, True), (False, False)):
        seen = []

        def unit(tree, files, cfg, everything=False, seen=seen):
            seen.append(getattr(check_tool.TRAIN_LIMIT, "no_local", False))
            return {"ok": True, "results": [{}], "stdout_tail": "ok"}
        rung, head, _ = _real_rung(monkeypatch, tmp_path, [], real_kw={"python_at_once": key})
        monkeypatch.setattr(check_tool, "unit", unit)
        ok, _out = rung("unit", head)
        assert ok is True and seen == [expect], (key, seen)
        assert getattr(check_tool.TRAIN_LIMIT, "no_local", False) is False, "reset when the rung ends"


def test_a_rung_with_no_runner_answering_is_not_run_never_run_on_this_mac_while_the_flag_is_set(monkeypatch, tmp_path):
    from fichero_builder import check_tool, journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(check_tool, "_remote_run", lambda *a, **k: None)
    monkeypatch.setattr(check_tool.TRAIN_LIMIT, "no_local", True, raising=False)
    res = check_tool._run("unit", ["true"], "/nonexistent", 5, check_tool.Config(remotes=("imac:/g1",), build_remote="imac:/g1"), remote=True)
    assert res["not_run"] and res["infra"] and not res["ok"]


def test_the_longest_rungs_start_first():
    import threading
    ran = {}

    def rung(name, cand, only=()):
        ran[threading.current_thread().name] = name
        return True, "ok"
    res = _at_once(rung, ["guards", "unit", "perf", "whole-tests"])
    assert res.result == "green"
    # the Swift chain is thread 0; the Python rungs are threads 1.. in start order
    assert [ran[f"train-t-{i}"] for i in range(1, 5)] == ["whole-tests", "unit", "guards", "perf"]


def test_a_rung_losing_its_runner_is_retried_once_and_the_train_is_not_red_for_it():
    import threading
    w = InfraWorld(infra_runners=())
    calls = []

    def rung(name, cand, only=(), retry=False):
        calls.append((name, retry))
        w.rung_facts.last = {"infra": "lost its runner", "runner": "air:/g"} if (name == "unit" and not retry) else {}
        return (False, "NOT RUN") if (name == "unit" and not retry) else (True, "ok")
    w.rung_facts = threading.local()  # as real_runners keeps it: the guards and unit rungs run at once
    rung.facts = w.rung_facts
    res = train.run_train([{"key": "l/a", "head": "a"}], merge=w.merge, rung=rung, rungs_for=lambda hs: ["guards", "unit"], tid="t", infra=True, python_at_once=True)
    assert res.result == "green" and ("unit", False) in calls and ("unit", True) in calls and calls.count(("unit", True)) == 1


def test_with_the_key_off_the_python_rungs_run_one_after_another():
    import threading
    live, peak, lock = [0], [0], threading.Lock()

    def rung(name, cand, only=()):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
        import time as _t
        _t.sleep(0.03)
        with lock:
            live[0] -= 1
        return True, "ok"
    res = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), rung=rung, rungs_for=lambda hs: ["guards", "whole-tests", "unit"], tid="t")
    assert res.result == "green" and peak[0] == 1
    assert train.load({}).python_at_once is False and train.load({"train": {"python_at_once": True}}).python_at_once is True


def _whole_tests_world(fail_times):
    """whole-tests is red `fail_times` times on the full candidate (naming one timing case), green for the case alone."""
    state = {"full": 0}

    def rung(name, cand, only=()):
        if name == "whole-tests" and "+" in cand:  # the full candidate, not one step alone
            state["full"] += 1
            if state["full"] <= fail_times:
                return False, "RED: 1 case(s)\nfailing: tests/test_history_index.py::test_quick\n"
        return True, "ok"
    return rung


def _run_whole(rung, touching=True):
    return train.run_train([{"key": "l/a", "head": "a"}, {"key": "l/b", "head": "b"}], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                           rungs_for=lambda hs: ["whole-tests"], tid="t3", touches_swift=lambda h: False, touches=lambda n, h, new: touching)


def test_a_whole_tests_red_no_step_causes_alone_is_run_once_more_and_lands_with_one_flaky_row(tmp_path, monkeypatch):
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    r = _run_whole(_whole_tests_world(1))
    assert r.result == "green" and r.landed == ["l/a", "l/b"] and not r.back
    rows = [x for x in journal.read() if x.get("event") == "flaky"]
    assert len(rows) == 1 and rows[0]["cases"] == ["tests/test_history_index.py::test_quick"] and rows[0]["rung"] == "whole-tests"
    assert train.flaky_seen([]) == set(), "a pytest case is not put in the Swift base-red memory"


def test_a_whole_tests_red_that_fails_twice_is_not_flaky(tmp_path, monkeypatch):
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    r = _run_whole(_whole_tests_world(2), touching=False)
    assert r.result == "red" and set(r.back) == {"l/b"} and r.landed == ["l/a"], "red twice on the candidate, green on the prefix: the step that turns it red goes back"
    assert not [x for x in journal.read() if x.get("event") == "flaky"]


def test_a_red_row_tail_lists_every_failed_case_capped_at_twenty():
    out = "RED\nfailing: " + ", ".join(f"t.py::c{i:02d}" for i in range(25)) + "\n" + "x" * 3000
    row = train._row(lambda *a: None, "whole-tests", False, out, 1.0, "train", "c")
    assert row["tail"].startswith("failing: t.py::c00") and "t.py::c19" in row["tail"] and "c20" not in row["tail"].split("\n")[0]
    assert "(+5 more)" in row["tail"]


def test_a_red_that_named_every_culprit_and_landed_the_rest_keeps_the_size(tmp_path):
    cfg = train.Cfg(max_steps=6)
    assert train.next_size(4, "red-landed", cfg) == 4 and train.next_size(4, "unresolved", cfg) == 2
    assert train.next_size(4, "timeout", cfg) == 2 and train.next_size(4, "green", cfg) == 6
    landed = train.Result(id="t", result="red", landed=["l/a"], back={"l/b": {}})
    assert train.verdict(landed) == "red-landed" and train.size_after(4, landed, cfg) == 4
    assert train.verdict(train.Result(id="t", result="red", back={"l/b": {}})) == "red" and train.verdict(train.Result(id="t", result="unresolved")) == "unresolved"



class BaseWorld(World):
    """`red` maps a rung to the output it gives when red; `on_base` says whether it is red on the base (the empty merge) too."""

    def __init__(self, red, on_base, bad=()):
        super().__init__(bad=bad)
        self.red, self.on_base = dict(red), on_base

    def rung(self, name, cand):
        self.runs.append((name, cand))
        if name in self.red and (cand or self.on_base) and (cand == "" or not self.bad or set(cand.split("+")) & self.bad):
            return False, self.red[name]
        return True, "ok"


def test_a_build_red_that_is_red_on_the_base_too_sends_no_step_back():
    """local.reliable.compile-red-is-tried-on-base (#7307; 2026-12-04 00:28-05:37 six steps went back for swift-tests saying the base
    was not run, and 21 went back at build that week): a build red runs once on the base first; red there too, no step goes back."""
    w = BaseWorld({"build": "error: cannot find 'Foo' in scope"}, on_base=True)
    r = w.go(["a"])
    assert ("build", "") in w.runs, "the base ran the build"
    assert not r.back and r.again == ["l/a"] and r.result == "unresolved" and r.base_red, "a train of one step is not sent back"
    w = BaseWorld({"build": "error: cannot find 'Foo' in scope"}, on_base=False, bad={"b"})
    r = w.go(["a", "b"])
    assert set(r.back) == {"l/b"} and r.landed == ["l/a"], "green on the base: the bisect blames the step"


def test_a_whole_tests_red_naming_no_case_that_fails_to_collect_on_the_base_holds_the_train():
    """local.reliable.compile-red-is-tried-on-base: a whole-tests red with no case names (a collection error) is tried on the base."""
    out = "ERROR collecting fichero-server/tests/test_x.py\nImportError: cannot import name 'y'"
    w = BaseWorld({"whole-tests": out}, on_base=True)
    r = w.go(["a", "b"], names=("whole-tests",))
    assert [c for n, c in w.runs if n == "whole-tests"].count("") == 1, "one base run"
    assert not r.back and r.again == ["l/a", "l/b"] and r.result == "unresolved"



def test_a_base_run_that_did_not_run_holds_the_rung_and_sends_no_step_back(tmp_path, monkeypatch):
    """local.reliable.base-not-run-holds-the-train (#7307; train-20261204-213158 sent a step back with the base NOT RUN): a base run
    that did not run judges nothing: the rung is held, no step goes back, the base result is not kept, one base-not-run row is written."""
    import json

    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    ok, said, facts = train.swift_judge({"ok": False, "failing": ["FooTests/a()"]}, "tail", "b9", "FicheroTests",
                                        lambda suites: {"ok": False, "not_run": True})
    assert ok is None and facts["base_not_run"] and "did not run" in said
    assert not list(tmp_path.glob("swift-base-b9-*.json")), "the base result is not kept"
    rows = [json.loads(x) for x in (tmp_path / "journal.jsonl").read_text().splitlines()] if (tmp_path / "journal.jsonl").exists() else []
    rows = rows or [json.loads(x) for f in tmp_path.glob("*.jsonl") for x in f.read_text().splitlines()]
    assert [r.get("state") for r in rows].count("base-not-run") == 1, rows

    def rung(name, cand, only=()):
        if name == "swift-tests" and "b" in cand.split("+"):
            rung.last = {"base_not_run": True}
            return None, said
        return True, "ok"
    rung.last = {}
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "ab"], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["build", "swift-tests"], tid="t")
    assert not r.back and r.again == ["l/a", "l/b"] and r.result == "unresolved" and r.base_red and r.base_not_run, "#9191: a stopped base-not-run train says so, so no step rides solo"
    assert any("the base did not run" in b for b in r.bisect)


def test_overlap_min_green_defaults_to_four_and_zero_means_any_free_runner():
    from fichero_builder import train
    assert train.load({}).overlap_min_green == 4
    assert train.load({"train": {"overlap": 2, "overlap_min_green": 0}}).overlap_min_green == 0


def test_overlap_min_green_out_of_range_refuses():
    import pytest
    from fichero_builder import train
    with pytest.raises(ValueError, match="overlap_min_green"):
        train.load({"train": {"overlap_min_green": 6}})


def test_two_steps_that_each_fail_the_same_case_alone_both_go_back_and_the_green_rest_lands():
    """A red rest is bisected like the candidate (halves, then single steps); it does not end unresolved while it can still be split."""
    red = "RED: 1 case(s) fail on the candidate and pass on the base b\nfailing: pkg/tests/test_seam.py::test_no_new\n"
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abcd"], merge=lambda heads: ("+".join(heads), {}),
                        rung=lambda name, cand, only=(): (not (name == "whole-tests" and {"b", "d"} & set(cand.split("+"))), red),
                        rungs_for=lambda heads: ["whole-tests"], tid="t", touches=lambda n, h, names: False)
    assert set(r.back) == {"l/b", "l/d"} and r.landed == ["l/a", "l/c"] and r.result == "red", r.bisect


def test_the_train_prune_keeps_a_red_the_tip_run_wrote_for_another_plan_and_clears_a_mac_unit_one(tmp_path, monkeypatch):
    import json as _json
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "base-reds.json").write_text(_json.dumps({
        "UITests.testA()": {"first_seen": 1.0, "line": "l", "base": "b", "plan": "ios-ui"},
        "NavTests.testB()": {"first_seen": 1.0, "line": "l", "base": "b", "plan": "mac-unit"},
        "NavTests.testC()": {"first_seen": 1.0, "line": "l", "base": "b"}}))
    train.base_reds_seen([], None, "", "b2", now=2.0)  # a base run that ran everything and saw no red
    assert set(_json.loads((tmp_path / "base-reds.json").read_text())) == {"UITests.testA()", "_alerted"}


def test_a_rung_thread_stuck_past_the_deadline_ends_the_train_timeout_not_a_silent_wait(monkeypatch):
    """#7730 (trains 20261213-054927 and -071119): reds_of joined its rung threads with no limit, so one stuck rung hung the train
    until the loop's 75-min kill. Past the deadline the train ends `timeout` while the stuck thread is still out."""
    import threading
    release = threading.Event()

    def rung(name, cand, only=(), retry=False):
        if name == "unit":
            release.wait(30)
        return True, f"{name} ok"
    t0 = time.time()
    try:
        res = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda heads: ("c", {}), rung=rung, rungs_for=lambda hs: ["guards", "unit"],
                              tid="t", deadline=time.time() + 1.5, python_at_once=True)
    finally:
        release.set()
    assert res.result == "timeout" and res.again == ["l/a"] and time.time() - t0 < 10, (res.result, time.time() - t0)


def test_a_base_swift_run_that_cannot_get_the_build_lock_by_the_deadline_is_held_with_the_reason_never_red(monkeypatch, tmp_path):
    """#7730: train-20261213-071119's swift-tests red at 07:39 was judged on the base, whose run waited on the build lock with no
    deadline (lane checks kept taking it) until 08:15. A lock held by another holder now ends the base run at the train's deadline:
    the base did not run, the rung is held (no step sent back), and the row says why."""
    import fcntl
    from fichero_builder import check_tool
    lock = tmp_path / "build.lock"
    red = {"ok": False, "failing": ["FicheroTests/SegmentToolTests/draw()"], "failures": 1, "results": [{}], "stdout_tail": "1 failed"}
    rung, head, _ = _real_rung(monkeypatch, tmp_path, [], real_kw={"deadline": time.time() + 1.5, "python_at_once": True},
                               build_lock=str(lock), swift_test_target="FicheroTests")
    calls = []

    def swift_tests(tree, c, sel, left, **_k):
        calls.append(sel)
        if len(calls) == 1:
            return red
        with check_tool.build_lock(c):  # the base run's build: as _remote_build takes it
            return {"ok": True, "results": [{}]}
    monkeypatch.setattr(check_tool, "swift_tests", swift_tests)
    with open(lock, "a") as other:
        fcntl.flock(other, fcntl.LOCK_EX)  # a lane's build holds it throughout
        t0 = time.time()
        ok, out = rung("swift-tests", head)
    assert ok is None and "build lock" in out and "did not run" in out and len(calls) == 2, out
    assert time.time() - t0 < 6, "ends at the deadline, not when the lock frees"
    assert getattr(check_tool.TRAIN_LIMIT, "at", None) is None


def test_the_committed_swift_smoke_names_existing_suites_and_runs_for_a_diff_with_no_affected_suite(monkeypatch, tmp_path):
    """#6589: the committed [check].swift_smoke is 2-4 suites that exist under swift_test_dir, and a compiled Swift diff with no affected suite runs them, not a hold."""
    from pathlib import Path

    from fichero_builder import check_tool
    root = Path(__file__).resolve().parents[2]
    cfg = check_tool.load(root)
    assert 2 <= len(cfg.swift_smoke) <= 4
    for ident in cfg.swift_smoke:
        target, _, suite = ident.partition("/")
        assert target == cfg.swift_test_target
        assert any(f"class {suite}:" in p.read_text() for p in (root / cfg.swift_test_dir).rglob("*.swift")), ident
    ok, _out, row, ran = _empty_selection_rung(monkeypatch, tmp_path, "fichero/client/ContractIdentity.generated.swift", swift_smoke=cfg.swift_smoke)
    assert ran == [list(cfg.swift_smoke)] and ok is True and row["selection"].startswith("no suite affected: the smoke set")


def test_a_python_rung_green_on_the_same_tree_base_steps_and_rules_is_not_run_twice(monkeypatch, tmp_path):
    """local.train.green-rungs-are-not-run-twice (#7762): with `[check].reuse_train_greens`, a train whose steps ride again on the same
    base after a train that proved nothing (cancelled, swift-held, timeout) takes its green unit, guards, whole-tests, security and perf
    rungs from that train; a red is never kept, the Swift rungs always run, and off (the default) every rung runs."""
    from fichero_builder import check_tool, journal
    ran, answers = [], [{"ok": True, "results": [{}], "stdout_tail": "3 passed"}]

    def unit(tree, files, cfg, everything=False):
        ran.append("unit")
        return dict(answers[0])
    monkeypatch.setattr(check_tool, "unit", unit)
    swift = [{"ok": True, "results": [{}], "stdout_tail": "ok"}] * 2
    rung, head, calls = _real_rung(monkeypatch, tmp_path, list(swift), reuse_train_greens=True)
    assert rung("unit", head)[0] is True and ran == ["unit"]
    ok, said = rung("unit", head)
    assert ok is True and ran == ["unit"] and "reused: green on the same tree" in said, "the second train does not run it again"
    assert [r["rung"] for r in journal.read() if r.get("state") == "rung-reused"] == ["unit"]
    assert rung("swift-tests", head)[0] and rung("swift-tests", head)[0] and len(calls) == 2, "the Swift rungs always run"
    answers[0] = {"ok": False, "results": [{"ok": False, "stdout_tail": "1 failed"}], "stdout_tail": "1 failed"}
    rung, head, _ = _real_rung(monkeypatch, tmp_path, [], reuse_train_greens=True, guard_timeout_s=61)  # other rules: another key
    assert rung("unit", head)[0] is False and rung("unit", head)[0] is False and ran == ["unit"] * 3, "a red is never kept"
    answers[0] = {"ok": True, "results": [{}], "stdout_tail": "3 passed"}
    rung, head, _ = _real_rung(monkeypatch, tmp_path, [])
    assert rung("unit", head)[0] and rung("unit", head)[0] and ran == ["unit"] * 5, "off: every rung runs"


def test_a_green_rung_is_reused_only_on_the_same_base_rules_and_tool(monkeypatch, tmp_path):
    """#8217: an interrupted train's restart repeats no eligible rung; a changed tree, base, rules or tool identity runs it fresh."""
    from fichero_builder import check_tool
    ran = []
    monkeypatch.setattr(check_tool, "unit", lambda tree, files, cfg, everything=False: ran.append("unit") or {"ok": True, "results": [{}], "stdout_tail": "3 passed"})

    def go(base="b", pinned="pin", **cfg_kw):
        rung, head, _ = _real_rung(monkeypatch, tmp_path, [], real_kw={"base": base}, pinned=pinned, reuse_train_greens=True, **cfg_kw)
        return rung, head
    rung, head = go()
    rung("unit", head)
    assert ran == ["unit"]
    rung("unit", head)
    assert ran == ["unit"], "a restart over the same tree, base, steps, rules and tool runs nothing again"
    rung, head = go(base="other-base")
    rung("unit", head)
    assert len(ran) == 2, "another base runs fresh"
    rung, head = go(guard_timeout_s=62)
    rung("unit", head)
    assert len(ran) == 3, "other rules run fresh"
    rung, head = go(pinned="pin2")
    rung("unit", head)
    assert len(ran) == 4, "another tool identity runs fresh"
    import subprocess as sp
    repo = max(tmp_path.glob("r*"), key=lambda p: int(p.name[1:]))
    (repo / "f").write_text("changed")
    sp.run(["git", "-C", str(repo), "add", "f"], check=True)
    sp.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "tree"], check=True)
    cand = sp.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    rung("unit", cand)
    assert len(ran) == 5, "another tree runs fresh"
    rung("unit", cand)
    assert len(ran) == 5, "and is then reused on that tree"


def _owing_whole_tests(monkeypatch, tmp_path, ran, **real_kw):
    """A `whole-tests` rung over a one-commit repo whose step owes `pkg/tests`; every pytest run is counted in `ran`."""
    from fichero_builder import check_tool
    monkeypatch.setattr(check_tool, "green_runs", lambda root, files, dirs, cfg, t, only=None: ran.append(list(dirs)) or {"ok": True, "runs": [{"stdout_tail": "3 passed"}], "stdout_tail": "3 passed"})
    seen = {}
    real = train.real_runners
    monkeypatch.setattr(train, "real_runners", lambda *a, **k: seen.setdefault("r", real(*a, **k)))
    rung, head, _ = _real_rung(monkeypatch, tmp_path, [], real_kw={"owed": {"h": ["pkg/tests"]}, **real_kw}, reuse_train_greens=True)
    seen["r"][2](["h"])  # rungs_for: the train's steps are in; heads_now is what the key and the owed dirs read
    return rung, head


def test_a_reused_whole_tests_green_carries_the_dirs_it_covered_so_the_step_it_owes_still_lands(monkeypatch, tmp_path):
    """local.train.green-rungs-are-not-run-twice: train-20261222-114708 reused a whole-tests green with no `dirs`, so the landing guard withheld the step."""
    import types

    from fichero_builder import queue
    ran = []
    rung, head = _owing_whole_tests(monkeypatch, tmp_path, ran)
    ok, _ = rung("whole-tests", head)
    assert ok is True and ran == [["pkg/tests"]] and rung.facts.last["dirs"] == ["pkg/tests"]
    ok, said = rung("whole-tests", head)
    assert ok is True and "reused" in said and ran == [["pkg/tests"]], "the second train runs no pytest"
    assert rung.facts.last["dirs"] == ["pkg/tests"], "the reused green says which dirs it covered"
    res = types.SimpleNamespace(rungs=[{"name": "whole-tests", "ok": True, **rung.facts.last}])
    assert queue._owed_short({"owed": ["pkg/tests"]}, res) == [], "owed_held is satisfied exactly as the original run satisfied it"


def test_a_train_green_entry_without_dirs_runs_the_whole_tests_rung_again(monkeypatch, tmp_path):
    import json
    from fichero_builder import journal
    ran = []
    rung, head = _owing_whole_tests(monkeypatch, tmp_path, ran)
    rung("whole-tests", head)
    path = journal.STATE / train.TRAIN_GREENS
    greens = json.loads(path.read_text())
    for g in greens.values():
        g.pop("dirs", None)  # an entry an older tool wrote
    path.write_text(json.dumps(greens))
    ok, said = rung("whole-tests", head)
    assert ok is True and "reused" not in said and len(ran) == 2, "no coverage evidence: the rung runs fresh, never a reuse that lands nothing"


# Phase P1 of the builder throughput plan (#7762): one list of known reds


@pytest.fixture
def one_list(tmp_path, monkeypatch):
    import json

    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(train, "REDS", [train.Cfg(reds_list=True)])
    (tmp_path / "pytest-base-reds.json").write_text(json.dumps({"tests/test_a.py::test_x": {"first_seen": 1.0, "line": "E", "base": "b1"}}))
    (tmp_path / "flaky.json").write_text(json.dumps({"FlakyTests.wobbles()": {"passes": 1, "failed_at": 2.0}}))
    (tmp_path / "known-reds.json").write_text(json.dumps({"tests/test_k.py::test_y": {"issue": 9, "first_seen": "2026-12-01", "file": "x"}}))
    (tmp_path / "base-reds.json").write_text(json.dumps({"OldTests.red()": {"first_seen": 3.0, "line": "", "base": "b1"}, "_alerted": []}))
    return tmp_path


def test_one_list_the_three_old_files_become_entries_with_their_kind_and_state_once(one_list):
    from fichero_builder import journal
    e = train.reds_entries()
    assert {c: (v["kind"], v["state"]) for c, v in e.items()} == {
        "OldTests.red()": ("swift", "base-red"), "tests/test_a.py::test_x": ("pytest", "base-red"),
        "FlakyTests.wobbles()": ("swift", "flaky"), "tests/test_k.py::test_y": ("pytest", "base-red")}
    train.reds_entries()
    (row,) = [r for r in journal.read() if r["event"] == "reds"]
    assert row["state"] == "migrated" and row["entries"] == 4, "a second load copies nothing"


def test_one_list_off_writes_nothing_new(one_list, monkeypatch):
    monkeypatch.setattr(train, "REDS", [train.Cfg()])
    assert train.reds_entries() == {} and "_migrated" not in (one_list / "base-reds.json").read_text()


def test_a_candidate_whose_only_reds_are_entries_is_green_with_no_base_run(one_list):
    runs = []
    train.JUDGE.known_reds, train.JUDGE.base_runs = 0, 0
    ok, out = train.against_base(["tests/test_a.py::test_x"], "RED", "c" * 40, lambda: runs.append(1) or {"ok": True}, ("tests",), label="whole-tests")
    assert ok and runs == [] and "no base run" in out
    assert (train.JUDGE.known_reds, train.JUDGE.base_runs) == (1, 0)


def test_a_new_red_beside_an_entry_runs_the_base_once_and_the_entry_is_not_named(one_list):
    runs = []
    base = lambda: runs.append(1) or {"ok": True}  # noqa: E731 - the new case passes on the base
    ok, out = train.against_base(["tests/test_a.py::test_x", "tests/test_n.py::test_new"], "RED", "c" * 40, base, ("tests",), label="whole-tests")
    assert ok is False and runs == [1] and "failing: tests/test_n.py::test_new" in out
    assert "test_x" not in out.split("\n")[1]


def test_two_trains_on_one_base_with_the_same_new_base_red_run_the_base_once(one_list):
    runs = []
    base = lambda: runs.append(1) or {"ok": False, "failing": ["tests/test_b.py::test_base"]}  # noqa: E731
    assert train.against_base(["tests/test_b.py::test_base"], "RED", "d" * 40, base, ("tests",), label="whole-tests")[0]
    assert train.against_base(["tests/test_b.py::test_base"], "RED", "d" * 40, base, ("other",), label="whole-tests")[0]
    assert runs == [1], "the second answered by the list: one base run, not two"
    assert train.reds_entries()["tests/test_b.py::test_base"]["kind"] == "pytest"


def test_a_listed_guard_red_is_not_the_trains_and_a_listed_guard_that_passes_leaves(one_list):
    train.reds_add(["guard:check_a"], "guard", "base-red", "b")
    runs = []
    cand = {"ok": False, "results": [{"name": "check_a", "ok": False}, {"name": "check_b", "ok": True}]}
    ok, out = train.guards_against_base(cand, lambda names: runs.append(names) or {"results": []})
    assert ok and runs == [], "no base run for a listed guard"
    cand = {"ok": True, "results": [{"name": "check_a", "ok": True}]}
    assert train.guards_against_base(cand, lambda n: {})[0] and "guard:check_a" not in train.reds_entries()


def test_a_reds_never_case_is_not_added_as_flaky_and_entry_26_is_not_added(one_list, monkeypatch):
    monkeypatch.setattr(train, "REDS", [train.Cfg(reds_list=True, reds_never=("tests/contracts/*",), reds_max=5)])
    assert train.reds_add(["tests/contracts/test_c.py::t"], "pytest", "flaky", "") == []
    assert train.reds_add(["X.one()"], "swift", "flaky", "") == ["X.one()"]
    assert train.reds_add(["X.two()"], "swift", "flaky", "") == [], "the cap (5): no new flaky entry"
    assert train.reds_add(["X.three()"], "swift", "base-red", "b") == ["X.three()"], "a base red is a fact, never capped"


def test_a_flaky_entry_leaves_after_three_green_trains_in_a_row(one_list):
    import time as t
    train.reds_entries()
    for _ in range(3):
        train.flaky_passed(t.time() + 10)
    assert "FlakyTests.wobbles()" not in train.reds_entries()


def test_a_cleared_entry_is_not_copied_back_from_an_old_file(one_list):
    train.reds_entries()
    train.reds_clear(["tests/test_a.py::test_x"], "passed on the land branch")
    assert "tests/test_a.py::test_x" not in train.reds_entries()


def test_a_red_builder_test_whose_id_lost_its_dir_is_placed_in_any_dir(tmp_path, monkeypatch):
    """local.reds.case-ids-are-placed: 22 trains cancelled "no whole-tests dir or tree path holds test_security_rung.py"."""
    from fichero_builder import check_tool
    (tmp_path / "tool" / "tests").mkdir(parents=True)
    (tmp_path / "tool" / "tests" / "test_security_rung.py").write_text("def test_x(): pass\n")
    (tmp_path / "srv" / "tests").mkdir(parents=True)
    ran = []
    monkeypatch.setattr(check_tool, "pytest_rung", lambda tree, fs, cfg, t: ran.append(("files", tuple(fs))) or {"ok": True})
    monkeypatch.setattr(check_tool, "whole_tests_rung", lambda tree, d, cfg, t, fs=(): ran.append(("dir", d)) or {"ok": True})
    r = check_tool.rerun_files(tmp_path, ("srv/tests",), ["test_security_rung.py::test_x"], check_tool.Config(), 60)
    assert r["unplaced"] == ["test_security_rung.py"], "the key off: as before"
    ran.clear()
    r = check_tool.rerun_files(tmp_path, ("srv/tests",), ["test_security_rung.py::test_x"], check_tool.Config(), 60, place_anywhere=True)
    assert r["unplaced"] == [] and r["placed"] == {"test_security_rung.py": "tool/tests/test_security_rung.py"}
    assert ran == [("files", ("tool/tests/test_security_rung.py",))], "that one file runs"
    ran.clear()
    r = check_tool.rerun_files(tmp_path, ("srv/tests",), ["gone.py::t"], check_tool.Config(), 60, place_anywhere=True)
    assert r["unplaced"] == [] and r["whole_for"] == ["gone.py"] and ran == [("dir", "srv/tests")], "in no tree: its whole dir runs, never a cancel"


def test_the_train_cfg_reads_the_list_keys():
    c = train.load({"train": {"reds_list": True, "reds_never": ["a/*"], "reds_max": 10}})
    assert c.reds_list and c.reds_never == ("a/*",) and c.reds_max == 10 and c.reds_fix_after_min == 120
    assert not train.load({}).reds_list


def test_an_entry_at_121_min_has_one_fix_step_and_a_second_pass_files_none(one_list, monkeypatch):
    """local.reds.each-entry-has-a-fix-step-a-cap-and-an-end: no lane landed its file, so the fix step goes to the front of base-reds-now."""
    import time as t

    from fichero_builder import journal, queue
    (one_list / "brief").write_text("b")
    queue.add(queue.REDS_LANE, "/w/reds", "1.1", str(one_list / "brief"), [1])
    monkeypatch.setattr(queue, "TRAIN", [train.REDS[0]])
    monkeypatch.setattr(queue, "REDS_TOLD", {})
    (one_list / "base-reds.json").write_text("{}")
    for f in ("pytest-base-reds.json", "flaky.json", "known-reds.json"):
        (one_list / f).unlink()
    now = t.time()
    train.reds_add(["tests/test_q.py::test_r"], "pytest", "base-red", "b", now=now - 121 * 60)
    train.reds_add(["tests/test_q.py::test_young"], "pytest", "base-red", "b", now=now - 60)
    filed = queue.reds_tick(str(one_list), now=now)
    assert filed == [f"{queue.REDS_LANE}/reds-fix-test-r"]
    steps = [s["step"] for s in queue.load()[0]["steps"]]
    assert steps[0] == "reds-fix-test-r" and "tests/test_q.py" in (one_list / f"brief-{queue.REDS_LANE}-reds-fix-test-r.txt").read_text()
    assert queue.reds_tick(str(one_list), now=now + 60) == [], "a second pass files none"
    assert train.reds_entries()["tests/test_q.py::test_r"]["fix"] == filed[0]
    queue.reds_tick(str(one_list), now=now + 73 * 3600)
    assert any(r.get("step") == "reds-expired" for r in journal.read() if r["event"] == "alert"), "an entry over 72 h is one alert"


def test_adaptive_departure_never_falls_under_a_configured_min_steps_of_three_and_a_singleton_still_times_out():
    """train-fill (#6589): after five greens one and two ordinary steps wait, three board, a lone step boards when max_wait/2 is up."""
    cfg = train.Cfg(min_steps=3, max_steps=8, max_wait_min=15)
    green = ["green"] * 5
    assert not train.due([0], 10, cfg, recent=green) and not train.due([0, 1], 10, cfg, recent=green)
    assert train.due([0, 1, 2], 10, cfg, recent=green)
    assert train.due([0], 7.5 * 60, cfg, recent=green), "the timeout is kept"
    assert not train.due([0, 1], 10, train.Cfg(min_steps=3, max_steps=8), recent=["green"]), "a green share does not take it under 3"


def test_a_swift_held_on_an_all_app_train_does_not_wait_for_the_sibling_rungs(tmp_path, monkeypatch):
    """#8354: every step is an app step, swift-tests was held at once, and the train still joined a 16.7 min whole-tests run."""
    import threading
    import time as _t
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    release = threading.Event()

    def rung(name, cand, only=()):
        if name == "swift-tests":
            return None, "swift-tests: NOT RUN: every runner is benched"
        release.wait(30)  # the sibling whole-tests rung: still running when the hold arrives
        return True, name
    t0 = _t.time()
    try:
        r = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("a", {}), rung=rung, tid="t", side_by_side=True,
                            rungs_for=lambda hs: ["swift-tests", "unit"], touches_app=lambda h: True)
    finally:
        release.set()
    assert r.result == "swift-held" and _t.time() - t0 < 10


def test_six_steps_fourth_breaks_test_target():
    """local.train.compile-red-bisects-builds-only: a candidate that fails to compile on a compiling base is bisected by builds alone (no
    test run per prefix, no single-step searches); the first breaking step goes back with the diagnostic, the rest are judged again."""
    diag = "RED: swift-tests: the test target did not compile\nFicheroTests/ATests.swift:12:5: error: cannot find 'gone' in scope\n"
    seen = []

    def rung(name, cand, only=()):
        seen.append((name, cand, tuple(only)))
        broken = "d" in cand.split("+") and cand != ""
        if name in ("swift-tests", "swift-compile") and broken:
            return False, diag
        return True, "ok"
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abcdef"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                        rungs_for=lambda heads: ["build", "swift-tests", "unit"], tid="t", touches_swift=lambda h: True)
    assert set(r.back) == {"l/d"} and "cannot find 'gone' in scope" in r.back["l/d"]["findings"]
    assert r.landed == ["l/a", "l/b", "l/c", "l/e", "l/f"] and r.result == "red"
    assert not any(o for _n, _c, o in seen), "no single-step search with named cases"
    prefixes = [c for n, c, _o in seen if n == "swift-compile"]
    assert prefixes and not any(n == "swift-tests" and c in ("a+b", "a+b+c", "a+b+c+d") for n, c, _o in seen), "no test run per prefix"
    assert [c for n, c, _o in seen if n == "swift-tests"][-1] == "a+b+c+e+f", "the rest is judged again"


def _timed_whole(culprit, deadline, step_s=100.0):
    """A whole-tests red whose culprit is `culprit`; every rung run takes `step_s` on a fake clock that starts at 0."""
    now = [0.0]

    def rung(name, cand, only=(), retry=False):
        now[0] += step_s
        hit = [h for h in cand.split("+") if h == culprit]
        return (not hit), (f"{name} failed: {hit[0]}" if hit else "ok")
    steps = [{"key": f"l/{h}", "head": h} for h in "abcd"]
    return train.run_train(steps, merge=lambda hs: ("+".join(hs), {}), rung=rung, rungs_for=lambda hs: ["whole-tests"], tid="t1",
                           clock=lambda: now[0], deadline=deadline)


def test_a_whole_tests_search_past_its_budget_lands_the_proven_greens_and_sends_back_the_step_it_was_closing_on():
    """#8306: two 75-minute trains landed nothing, spent in whole-tests bisect; the search now has a budget inside the train's time."""
    r = _timed_whole("d", deadline=330)
    assert r.result == "red" and r.landed == ["l/a", "l/b"] and set(r.back) == {"l/d"} and r.again == ["l/c"], (r.result, r.bisect)
    assert any("past its budget" in x for x in r.bisect)
    assert "ran out of time" in r.back["l/d"]["why"]


def test_an_exhausted_whole_tests_budget_in_the_single_step_search_lands_no_untouched_step():
    """#8741: A fails whole-tests outside its declared reach; C and D touch the case; the budget runs out after D passes alone. A and B were
    never run alone: they are not proven green, so none lands; C, the step the search was on, goes back."""
    now = [0.0]
    red = "RED: 1 case(s) fail on the candidate and pass on the base b\nfailing: pkg/tests/test_x.py::test_a\n"

    def rung(name, cand, only=()):
        now[0] += 100.0
        bad = "a" in cand.split("+") and not only
        return (not bad), (red if bad else "ok")
    r = train.run_train([{"key": f"l/{h}", "head": h} for h in "abcd"], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["whole-tests"], tid="t", clock=lambda: now[0], deadline=250,
                        touches=lambda n, h, names: h in ("c", "d"))
    assert any("past its budget" in x for x in r.bisect), r.bisect
    assert "l/a" not in r.landed and "l/b" not in r.landed and r.landed == [], (r.landed, r.bisect)
    assert set(r.back) == {"l/c"} and set(r.again) == {"l/a", "l/b", "l/d"}


def test_a_whole_tests_search_inside_its_budget_is_the_ordinary_bisect():
    r = _timed_whole("d", deadline=100000)
    assert r.result == "red" and r.landed == ["l/a", "l/b", "l/c"] and set(r.back) == {"l/d"} and not r.again
    assert not any("past its budget" in x for x in r.bisect)


def test_an_area_tables_max_steps_caps_the_size_of_that_area_only_and_refuses_a_bad_cap():
    """local.train.size-follows-the-last-result: `[train.app] max_steps = 3`: the app size doubles up to 3, docs up to max_steps."""
    cfg = train.load({"train": {"max_steps": 8, "app": {"max_steps": 3}}})
    assert train.next_size(2, "green", cfg, "app") == 3 and train.next_size(2, "green", cfg, "docs") == 4
    assert train.next_size(8, "green", cfg, "docs") == 8 and train.next_size(2, "green", cfg) == 4, "no area: max_steps"
    assert train.size_after(3, train.Result(id="x", result="green"), cfg, "app") == 3
    assert train.next_size(3, "red-landed", train.load({"train": {"size_min": 5, "app": {"max_steps": 3}}}), "app") == 3, "the floor never passes the cap"
    with pytest.raises(ValueError, match="max_steps"):
        train.load({"train": {"app": {"max_steps": 0}}})

def test_the_live_harness_caps_app_trains_at_four_steps_and_leaves_other_areas_alone():
    """local.train.size-follows-the-last-result (#8600 app-train-size): `[train.app] max_steps = 4` in harness.toml; docs and other keep [train].max_steps."""
    import tomllib
    from pathlib import Path
    cfg = train.load(tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text()))
    assert train.next_size(cfg.max_steps, "green", cfg, "app") == 4 and train.next_size(cfg.max_steps, "green", cfg, "other") == cfg.max_steps
    assert train.next_size(2, "green", cfg, "docs") == min(4, cfg.max_steps)

def _files_repo(tmp_path):
    import subprocess as sp
    r = tmp_path / "files-r"
    r.mkdir()
    g = lambda *a: sp.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    (r / "a.txt").write_text("a\n"), (r / "plan.txt").write_text("plan\n")
    g("init", "-q", "-b", "integration"), g("add", "."), g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    g("checkout", "-qb", "step", base)
    (r / "plan.txt").write_text("plan changed\n")
    g("commit", "-qam", "step touches the plan")
    old = g("rev-parse", "HEAD")
    (r / "a.txt").write_text("a changed\n")
    g("commit", "-qam", "step touches a")
    head = g("rev-parse", "HEAD")
    return r, g, base, old, head


def test_local_train_files_are_the_candidates_diff_a_change_already_on_the_base_is_not_a_file_of_the_train(tmp_path):
    """#8422: paused-never-boards-8420 landed by hand, its old branch still listed the xctestplan, and the whole Swift suite was chosen."""
    r, g, base, old, head = _files_repo(tmp_path)
    g("checkout", "-q", "integration")
    g("cherry-pick", old)  # the plan change reaches the base by another route
    new_base = g("rev-parse", "HEAD")
    assert train_files.files_changed(str(r), new_base, head) == ["a.txt"], "only what the merge changes"


def test_local_train_files_are_the_candidates_diff_a_normal_head_lists_what_it_changed(tmp_path):
    r, g, base, old, head = _files_repo(tmp_path)
    assert train_files.files_changed(str(r), base, head) == sorted(g("diff", "--name-only", f"{base}...{head}").split()) == ["a.txt", "plan.txt"]


def test_local_train_files_are_the_candidates_diff_a_head_with_an_empty_diff_is_already_present_and_never_boards(tmp_path):
    r, g, base, old, head = _files_repo(tmp_path)
    g("checkout", "-q", "integration")
    g("merge", "-q", "--ff-only", head)
    assert train_files.already_present(str(r), g("rev-parse", "HEAD"), head) and not train_files.already_present(str(r), base, head)
    boarded = []
    res = train_files.run_train(train.run_train, [{"key": "l/a", "head": "a"}, {"key": "l/b", "head": "b"}], lambda h: h == "a", merge=lambda hs: (boarded.append(hs) or "+".join(hs), {}),
                          rung=lambda n, c, only=(): (True, "ok"), rungs_for=lambda hs: ["unit"], tid="t")
    assert boarded == [["b"]] and res.landed == ["l/a", "l/b"] and res.steps == ["l/a", "l/b"] and res.result == "green"
    only = train_files.run_train(train.run_train, [{"key": "l/a", "head": "a"}], lambda h: True, merge=lambda hs: 1 / 0, rung=lambda n, c, only=(): 1 / 0, rungs_for=lambda hs: ["unit"], tid="t")
    assert only.landed == ["l/a"] and only.result == "green" and not only.rungs


def test_a_green_whole_tests_rerun_credits_the_dirs_of_the_red_run_on_the_same_candidate_only():
    """local.train.flaky-cases (#8422): the rerun of the flaky cases records no dirs; the red run on the same candidate did."""
    red = {"name": "whole-tests", "ok": False, "on": "c1", "dirs": ["fichero-builder/tests"]}
    other = {"name": "whole-tests", "ok": False, "on": "c2", "dirs": ["other/tests"]}
    row = train.credit_dirs({"name": "whole-tests", "ok": True, "on": "c1"}, [other, red])
    assert row["dirs"] == ["fichero-builder/tests"]
    assert "dirs" not in train.credit_dirs({"name": "whole-tests", "ok": False, "on": "c1"}, [red])


def test_overlap_is_one_or_two():
    """local.train.second-train-on-the-first: [train].overlap is 1 or 2 (the queue has one second-train slot); the code default stays 1."""
    assert train.load({}).overlap == 1
    for n in (1, 2):
        assert train.load({"train": {"overlap": n}}).overlap == n
    for n in (0, 3):
        with pytest.raises(ValueError, match="overlap"):
            train.load({"train": {"overlap": n}})


@pytest.mark.parametrize("side_by_side", [False, True])
def test_an_infra_result_on_the_build_rung_then_green_gives_a_landed_train(side_by_side):
    """#8487 fix 3: 4 of 9 app trains were lost to infra. A build rung that proved nothing runs once more, on another runner,
    before the train ends; green on that retry lands the train."""
    calls = []

    def rung(name, cand, only=(), retry=False):
        calls.append((name, retry))
        rung.facts.last = {}
        if name == "build" and not retry:
            rung.facts.last = {"infra": "ssh imac: timed out after 30 s", "runner": "imac:~/g"}
            return False, "ssh imac: timed out after 30 s"
        return True, "ok"
    rung.facts = type("F", (), {"last": {}})()
    r = train.run_train([{"key": "l/a", "head": "a"}, {"key": "l/b", "head": "b"}], merge=lambda hs: ("+".join(hs), {}), rung=rung,
                        rungs_for=lambda hs: ["build", "guards", "unit"], tid="t", infra=True, side_by_side=side_by_side)
    assert r.result == "green" and r.landed == ["l/a", "l/b"] and not r.back
    assert [c for c in calls if c[0] == "build"] == [("build", False), ("build", True)], "one retry, no more"


def test_a_whole_tests_rung_that_was_not_run_for_want_of_a_runner_is_run_again_on_the_next_train_for_the_same_candidate(monkeypatch, tmp_path):
    """#8483, local.train.green-rungs-are-not-run-twice: a train's whole-tests that no runner answered proved nothing and is never
    kept; the next train over the same candidate runs it, and its green carries the owed dirs, so the step can land."""
    from fichero_builder import check_tool, journal
    got = []
    real = train.real_runners
    monkeypatch.setattr(train, "real_runners", lambda *a, **k: got.append(real(*a, **k)) or got[-1])
    answers = [{"ok": False, "infra": True, "exit_code": 1, "stdout_tail": "NOT RUN: no check runner answered: x", "stderr_tail": "", "runs": []},
               {"ok": True, "exit_code": 0, "stdout_tail": "3 passed", "stderr_tail": "", "runs": [{"ok": True, "stdout_tail": "3 passed"}]}]
    ran = []
    monkeypatch.setattr(check_tool, "green_runs", lambda *a, **k: ran.append(a[2]) or answers[len(ran) - 1])
    rung, head, _ = _real_rung(monkeypatch, tmp_path, [], reuse_train_greens=True, real_kw={"owed": {"h1": ["pkg/tests"]}, "infra": True})
    got[0][2](["h1"])
    ok, _ = rung("whole-tests", head)
    assert ok is False and rung.facts.last.get("infra"), "the first train's whole-tests did not run"
    rung.facts.last = {}
    ok, said = rung("whole-tests", head)
    assert ok is True and ran == [("pkg/tests",)] * 2 and "reused" not in said, "the second train ran it, not a cached result"
    assert rung.facts.last.get("dirs") == ["pkg/tests"], "its green names the owed dir it ran"
    assert not [r for r in journal.read() if r.get("state") == "rung-reused"]


def test_with_tests_by_reach_the_trains_unit_tier_runs_the_selection_and_without_it_the_whole_suite(monkeypatch, tmp_path):
    """#9092 item 1: the train's unit tier runs the tests its steps touch (plus always_tests) when `[check].tests_by_reach` is on."""
    from fichero_builder import check_tool
    for key, expect in ((True, False), (False, True)):
        seen = []

        def unit(tree, files, cfg, seen=seen, **kw):
            seen.append(kw)
            return {"ok": True, "results": [{}], "stdout_tail": "ok"}
        rung, head, _ = _real_rung(monkeypatch, tmp_path, [], tests_by_reach=key)
        monkeypatch.setattr(check_tool, "unit", unit)
        ok, _out = rung("unit", head)
        assert ok is True and seen == [{"tests_run_elsewhere": False, "end_known": True} if key else {"everything": True}], (key, seen)  # the selected run keeps a changed test and ends known reds


def test_a_doc_beside_code_takes_the_area_of_that_code():
    """#9183 review: a doc file never turns a builder step into engine, and a guard-read file is still code."""
    bp, gi = ("fichero/",), {"x": ["AGENTS.md"]}
    assert train.area_of(["fichero-builder/x.py", "docs/a.md", "README.md"], bp, gi) == "builder"
    assert train.area_of(["fichero-server/src/a.py", "docs/a.md"], bp, gi) == "engine"
    assert train.area_of(["fichero-builder/x.py", "AGENTS.md"], bp, gi) == "engine"


def test_guards_not_ok_with_no_named_red_is_red():
    """local.train.guards-on-candidate, #8742: blind (too few guards) returns ok False with no results; that is red, never green."""
    blind = {"ok": False, "reason": "fewer than 3 guards to run (1): blind is not green", "results": []}
    ok, out = train.guards_against_base(blind, lambda names: {"results": []})
    assert not ok and "NOT RUN" in out and "blind is not green" in out
