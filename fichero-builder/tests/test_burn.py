"""dev-workflows.tool.burn: a burn-<milestone> lane continues until the milestone has no issue the builder may work; every issue gets a
verdict; an awaiting-owner or owner issue is never closed. Fake gh output throughout."""
from __future__ import annotations

import json

import pytest

from fichero_builder import burn, console, journal, queue


def issue(n, body="x", labels=()):
    return {"number": n, "title": f"issue {n}", "body": body, "labels": [{"name": x} for x in labels]}


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


class FakeGh:
    """Records each gh call; `issues` is {n: {state, labels}} for `issue view`."""

    def __init__(self, issues=None, labels=()):
        self.calls, self.issues, self.labels = [], issues or {}, list(labels)

    def __call__(self, gh, cwd, *args):
        self.calls.append(args)
        if args[:2] == ("issue", "view"):
            return json.dumps(self.issues[int(args[2])])
        if args[:2] == ("label", "list"):
            return json.dumps([{"name": x} for x in self.labels])
        return ""

    def verbs(self):
        return [a[:2] + (a[2],) if len(a) > 2 else a for a in self.calls if a[:2] not in (("issue", "view"), ("label", "list"))]


def verdicts(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def test_batch_is_smallest_first_and_never_holds_an_owner_issue():
    got = burn.batch([issue(3, "long text" * 20), issue(1, "s"), issue(2, "mid text"), issue(4, "", ["awaiting-owner"]), issue(5, "", ["owner"])])
    assert [i["number"] for i in got] == [1, 2, 3]
    assert len(burn.batch([issue(n) for n in range(100)])) == burn.BATCH


def test_step_n_reads_spec_1_as_the_step_before_burn_1():
    assert (burn.step_n("spec-1"), burn.step_n("burn-1"), burn.step_n("burn-12"), burn.step_n("fix-3"), burn.step_n("burn-1.p1")) == (0, 1, 12, None, None)


def test_landed_step_queues_the_next_with_texts_and_spec(state):
    lane = {"id": "burn-m1", "milestone": "m1", "steps": [{"step": "burn-1"}]}
    added = []
    new = burn.continue_lane(lane, "burn-1", root=state, workroot=str(state / "w"), add=lambda *a, **k: added.append((a, k)),
                             listing=lambda m, **k: [issue(9, "big" * 50), issue(7, "tiny")])
    assert new == "burn-2"
    (lane_id, wt, step, brief, issues), kw = added[0]
    assert (lane_id, step, issues, kw["milestone"]) == ("burn-m1", "burn-2", [7, 9], "m1")
    text = open(brief).read()
    assert text.index("#7") < text.index("#9") and "tiny" in text and "verdicts-burn-2.jsonl" in text


def test_the_lane_stops_when_nothing_is_open_or_only_owner_issues_are(state):
    lane = {"id": "burn-m1", "milestone": "m1", "steps": [{"step": "burn-3"}]}
    for open_now in ([], [issue(1, "", ["awaiting-owner"]), issue(2, "", ["owner"])]):
        assert burn.continue_lane(lane, "burn-3", root=state, workroot=str(state), add=lambda *a, **k: 1 / 0, listing=lambda m, **k: open_now) == ""
    assert [r["state"] for r in journal.read_cached() if r.get("event") == "burn"] == ["finished", "finished"]


def test_next_step_is_not_queued_twice_and_other_lanes_are_left_alone(state):
    listing = lambda m, **k: [issue(1)]  # noqa: E731
    lane = {"id": "burn-m1", "milestone": "m1", "steps": [{"step": "burn-1"}, {"step": "burn-2"}]}
    assert burn.continue_lane(lane, "burn-1", root=state, workroot=str(state), add=lambda *a, **k: 1 / 0, listing=listing) == ""
    assert burn.continue_lane({"id": "fixes", "milestone": "m1", "steps": []}, "burn-1", root=state, workroot=str(state), add=lambda *a, **k: 1 / 0, listing=listing) == ""


def test_spec_1_landing_queues_burn_1(state):
    lane = {"id": "burn-m1", "milestone": "m1", "steps": [{"step": "spec-1"}]}
    assert burn.continue_lane(lane, "spec-1", root=state, workroot=str(state), add=lambda *a, **k: None, listing=lambda m, **k: [issue(1)]) == "burn-1"


def test_verdicts_close_comment_and_label(state, monkeypatch):
    fake = FakeGh({n: {"state": "OPEN", "labels": []} for n in (1, 2, 3, 4, 5)}, labels=["awaiting-owner"])
    monkeypatch.setattr(burn, "_gh", fake)
    lane, step = {"id": "burn-m1", "milestone": "m1"}, {"step": "burn-1", "issues": [1, 2, 3, 4, 5]}
    verdicts(burn.verdict_file(state, "burn-m1", "burn-1"),
             {"issue": 1, "verdict": "done", "evidence": "foo.py, test_foo.py::test_a"}, {"issue": 2, "verdict": "partial", "text": "left: the bar"},
             {"issue": 3, "verdict": "duplicate", "of": 1}, {"issue": 4, "verdict": "owner", "text": "which default?"},
             {"issue": 5, "verdict": "never-done"})
    got = burn.apply_step(lane, step, "abcdef123456", root=state, workroot=str(state))
    assert all(r["applied"] for r in got)
    assert [a[:3] for a in fake.calls if a[0] == "issue" and a[1] in ("close", "edit")] == [
        ("issue", "close", "1"), ("issue", "edit", "2"), ("issue", "close", "3"), ("issue", "edit", "4")]
    assert ("issue", "edit", "4", "--add-label", "awaiting-owner") in fake.calls
    assert next(a for a in fake.calls if a[:3] == ("issue", "close", "1"))[-1].endswith("(landed abcdef123)")
    assert {r["verdict"] for r in journal.read_cached() if r.get("event") == "burn-verdict" and r["applied"]} == {"done", "partial", "duplicate", "owner", "never-done"}


def test_an_owner_labelled_issue_is_never_closed(state, monkeypatch):
    fake = FakeGh({1: {"state": "OPEN", "labels": [{"name": "awaiting-owner"}]}, 2: {"state": "OPEN", "labels": [{"name": "owner"}]}, 3: {"state": "OPEN", "labels": []}})
    monkeypatch.setattr(burn, "_gh", fake)
    verdicts(burn.verdict_file(state, "burn-m1", "burn-1"), *[{"issue": n, "verdict": v, "evidence": "e", "of": 3} for n in (1, 2) for v in ("done",)],
             {"issue": 3, "verdict": "done", "evidence": "e"})
    got = burn.apply_step({"id": "burn-m1"}, {"step": "burn-1", "issues": [1, 2, 3]}, "", root=state, workroot=str(state))
    assert [(r["issue"], r["applied"]) for r in got] == [(1, False), (2, False), (3, True)]
    assert [a[2] for a in fake.calls if a[:2] == ("issue", "close")] == ["3"]
    for verdict in ("obsolete", "duplicate"):
        verdicts(burn.verdict_file(state, "burn-m1", "burn-2"), {"issue": 1, "verdict": verdict, "evidence": "e", "of": 3})
        assert not burn.apply_step({"id": "burn-m1"}, {"step": "burn-2", "issues": [1]}, "", root=state, workroot=str(state))[0]["applied"]


def test_a_forged_or_incomplete_verdict_file_changes_nothing(state, monkeypatch):
    fake = FakeGh({1: {"state": "OPEN", "labels": []}, 2: {"state": "OPEN", "labels": []}})
    monkeypatch.setattr(burn, "_gh", fake)
    verdicts(burn.verdict_file(state, "burn-m1", "burn-1"), {"issue": 99, "verdict": "done", "evidence": "e"}, {"issue": 1, "verdict": "wipe"},
             {"issue": 2, "verdict": "done", "evidence": ""})
    got = burn.apply_step({"id": "burn-m1"}, {"step": "burn-1", "issues": [1, 2]}, "", root=state, workroot=str(state))
    assert [(r["issue"], r["applied"]) for r in got] == [(2, False)]
    assert not [a for a in fake.calls if a[:2] == ("issue", "close")]
    assert any("#99 is not in this step" in r["detail"] for r in journal.read_cached() if r.get("event") == "burn")


def test_place_moves_an_unplaced_issue(state, monkeypatch):
    fake = FakeGh({1: {"state": "OPEN", "labels": []}})
    monkeypatch.setattr(burn, "_gh", fake)
    verdicts(burn.verdict_file(state, "burn-unplaced", "burn-1"), {"issue": 1, "verdict": "place", "milestone": "importer"})
    burn.apply_step({"id": "burn-unplaced", "milestone": burn.NONE}, {"step": "burn-1", "issues": [1]}, "", root=state, workroot=str(state))
    assert ("issue", "edit", "1", "--milestone", "importer") in fake.calls


def test_add_lane_picks_spec_1_without_a_builder_spec_and_burn_1_with_one(state, monkeypatch):
    specs = state / "docs/contributor_manual/specs"
    specs.mkdir(parents=True)
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): a milestone's spec is the one whose `> Milestone:` line names it.
    (specs / "ui").mkdir()
    (specs / "ui/old.md").write_text("# Old\n\n> Milestone: old\n\nprose, no tagged behaviour\n")
    (specs / "ui/new.md").write_text("# New\n\n> Milestone: new\n\n- `new.thing.works` [GAP] (#1) it works.\n")
    (state / "harness.toml").write_text('[loop]\nonly = ["a", "b"]\nlanes = 2\n')
    added = []
    monkeypatch.setattr(queue, "load", lambda: [])
    add = lambda *a, **k: added.append((a[0], a[2], k))  # noqa: E731
    assert burn.add_lane(state, "old", workroot=str(state / "w"), add=add, listing=lambda m, **k: [issue(1)]) == "spec-1"
    assert burn.add_lane(state, "new", workroot=str(state / "w"), add=add, listing=lambda m, **k: [issue(2)]) == "burn-1"
    assert [x[:2] for x in added] == [("burn-old", "spec-1"), ("burn-new", "burn-1")]
    assert 'only = ["a", "b", "burn-old", "burn-new"]' in (state / "harness.toml").read_text()
    assert burn.add_only(state, "burn-old") is False
    with pytest.raises(ValueError, match="no open issue"):
        burn.add_lane(state, "new", workroot=str(state), add=add, listing=lambda m, **k: [issue(3, "", ["awaiting-owner"])])


def test_unplaced_pass_is_a_triage_only_step_that_ticks_first(state, monkeypatch):
    (state / "harness.toml").write_text('[loop]\nonly = []\n')
    monkeypatch.setattr(queue, "load", lambda: [])
    seen = {}
    burn.add_lane(state, burn.NONE, workroot=str(state / "w"), add=lambda *a, **k: seen.update(a=a, k=k), listing=lambda m, **k: [issue(1)])
    assert seen["a"][0] == "burn-unplaced" and seen["k"]["triage_only"] and "place" in open(seen["a"][3]).read()
    lanes = [{"id": "p", "cursor": 0, "steps": [{"state": "queued"}]}, {"id": "t", "cursor": 0, "steps": [{"state": "queued", "triage_only": True}]},
             {"id": "d", "cursor": 0, "steps": [{"state": "done"}]}]
    assert [x["id"] for x in sorted(lanes, key=queue._green_first)] == ["d", "t", "p"]


def test_queue_add_records_triage_only(state):
    (state / "b").write_text("brief")
    queue.add("burn-x", "/w/x", "burn-1", str(state / "b"), [1], triage_only=True)
    assert queue.load()[0]["steps"][0]["triage_only"] is True


def test_counts_per_milestone_open_closed_this_week_and_verdicts():
    rows = [{"event": "burn-verdict", "milestone": "m1", "verdict": "done", "applied": True}, {"event": "burn-verdict", "milestone": "m1", "verdict": "done", "applied": True},
            {"event": "burn-verdict", "milestone": "m1", "verdict": "owner", "applied": True}, {"event": "burn-verdict", "milestone": "m1", "verdict": "done", "applied": False}]
    issues = [{"milestone": "m1", "closed": ""}, {"milestone": "m1", "closed": "2026-12-03"}, {"milestone": "m1", "closed": "2026-11-01"}, {"milestone": "other", "closed": ""},
              {"milestone": "", "closed": ""}]
    c = burn.counts(issues, rows, "2026-12-05", [{"id": "burn-m2", "milestone": "m2"}, {"id": "fixes", "milestone": "m3"}])
    assert c == {"m1": {"open": 1, "closed_week": 1, "verdicts": {"done": 2, "owner": 1}}, "m2": {"open": 0, "closed_week": 0, "verdicts": {}}}
    assert "burn m1: 1 open, 1 closed this week; done 2, owner 1" in burn.line(c)


def test_landing_a_burn_step_applies_and_continues(state, monkeypatch):
    (state / "harness.toml").write_text('[jail]\nworkroot = "%s"\n' % (state / "w"))
    fake = FakeGh({1: {"state": "OPEN", "labels": []}})
    monkeypatch.setattr(burn, "_gh", fake)
    monkeypatch.setattr(burn, "list_open", lambda m, **k: [issue(2, "next")])
    verdicts(burn.verdict_file(state / "w", "burn-m1", "burn-1"), {"issue": 1, "verdict": "done", "evidence": "e"})
    procs = type("P", (), {"root": str(state)})()
    lane = {"id": "burn-m1", "milestone": "m1", "steps": [{"step": "burn-1"}]}
    burn.landed(procs, lane, {"step": "burn-1", "issues": [1]}, "abc1234", None, [])
    assert ("issue", "close", "1") == next(a for a in fake.calls if a[:2] == ("issue", "close"))[:3]
    assert [s["step"] for s in queue.load()[0]["steps"]] == ["burn-2"]
    burn.landed(procs, {"id": "fixes", "steps": []}, {"step": "fix-1", "issues": [1]}, "abc", None, [])  # not a burn lane: nothing
    assert len(queue.load()) == 1


def test_console_roadmap_carries_the_burn_counts(state, monkeypatch):
    from fichero_builder import eta
    monkeypatch.setattr(eta, "fetch", lambda root: [{"milestone": "m1", "created": "2026-11-01", "closed": ""}])
    monkeypatch.setattr(queue, "load", lambda: [{"id": "burn-m1", "milestone": "m1", "steps": []}])
    monkeypatch.setattr(console, "ROOT", state)
    console._ROADMAP_BUSY.acquire()
    console.roadmap_refresh()
    assert console._ROADMAP["data"]["burn"]["m1"]["open"] == 1


def test_a_lane_without_milestone_reads_it_from_its_steps_and_a_lane_with_none_says_so(state):
    """#7769: six burn lanes stopped silently after burn-1 because the lane had no `milestone`."""
    added = []
    lane = {"id": "burn-m1", "steps": [{"step": "burn-1", "milestone": "m1"}]}
    new = burn.continue_lane(lane, "burn-1", root=state, workroot=str(state / "w"), add=lambda *a, **k: added.append((a, k)), listing=lambda m, **k: [issue(7, "tiny")])
    assert new == "burn-2" and added[0][1]["milestone"] == "m1"
    bare = {"id": "burn-m2", "steps": [{"step": "burn-1"}]}
    assert burn.continue_lane(bare, "burn-1", root=state, workroot=str(state), add=lambda *a, **k: 1 / 0, listing=lambda m, **k: [issue(1)]) == ""
    assert [r["state"] for r in journal.read_cached() if r.get("event") == "burn"][-1] == "no-milestone"


def test_a_triage_batch_is_ten_and_its_brief_is_read_only(state):
    assert burn.BATCH == 10 and len(burn.batch([issue(n) for n in range(100)])) == 10
    text = burn.brief_text(lane_id="burn-m1", step="burn-1", milestone="m1", spec="", issues=[issue(1)], left=1, workroot=state)
    assert "triage only" in text and "Do not build it here" in text and "no commit" in text and "Build at most" not in text


def test_a_triage_step_is_queued_read_only_on_the_triage_role(state):
    queue_added = {}
    burn.queue_step(root=state, lane_id="burn-m1", n=1, milestone="m1", issues=[issue(1)], left=1, gh="gh", workroot=str(state), add=lambda *a, **k: queue_added.update(k))
    assert (queue_added["read_only"], queue_added["model_role"], queue_added["triage_only"]) == (True, "triage", True)


def test_never_done_issues_get_one_issue_coding_steps_before_the_next_triage(state):
    lane = {"id": "burn-m1", "milestone": "m1", "steps": [{"step": "burn-1"}]}
    added = []
    new = burn.continue_lane(lane, "burn-1", root=state, workroot=str(state / "w"), add=lambda *a, **k: added.append((a, k)), built=[7, 9],
                             listing=lambda m, **k: [issue(7, "seven"), issue(9, "nine"), issue(11, "eleven")])
    assert new == "burn-2"
    assert [a[2] for a, _k in added] == ["burn-1-7", "burn-1-9", "burn-2"], "the coding steps come first in the lane, then the next triage"
    assert [a[4] for a, _k in added] == [[7], [9], [11]], "one issue a coding step; the triage reads only the others"
    assert all("read_only" not in k and "model_role" not in k for a, k in added[:2]) and added[2][1]["read_only"]
    assert "Fixes #7" in open(added[0][0][3]).read() and "seven" in open(added[0][0][3]).read()


def test_a_coding_step_landing_queues_nothing(state):
    procs = type("P", (), {"root": str(state)})()
    burn.landed(procs, {"id": "burn-m1", "milestone": "m1", "steps": []}, {"step": "burn-1-7", "issues": [7]}, "abc", None, [])
    assert queue.load() == []


def test_queue_add_records_read_only_and_model_role(state):
    (state / "b").write_text("brief")
    queue.add("burn-x", "/w/x", "burn-1", str(state / "b"), [1], read_only=True, model_role="triage")
    s = queue.load()[0]["steps"][0]
    assert (s["read_only"], s["model_role"]) == (True, "triage")


def test_a_read_only_step_lands_on_its_done_with_no_commit_check_or_train(state, monkeypatch):
    from test_queue_verb import Fake
    (state / "b").write_text("brief")
    queue.add("burn-x", "/w/x", "burn-1", str(state / "b"), [1], read_only=True, model_role="triage")
    fake = Fake(moved=False)
    h: dict = {}
    for _ in range(4):  # the start, then its row says DONE with no commit
        queue.tick(fake.procs, h, workers_n=1, push=False, out=lambda s: None)
    lane = queue.load()[0]
    assert (lane["steps"][0]["state"], lane["cursor"]) == ("landed", 1) and fake.landed_calls == []


def test_a_step_runs_on_its_own_role_in_a_session_of_its_own(state):
    from test_queue_verb import Fake
    for n, kw in (("1", {"model_role": "triage"}), ("2", {})):
        (state / f"b{n}").write_text("brief")
        queue.add("burn-x", "/w/x", f"burn-{n}", str(state / f"b{n}"), [int(n)], read_only=bool(kw), **kw)
    fake = Fake(moved=False)
    h: dict = {}
    for _ in range(4):
        queue.tick(fake.procs, h, workers_n=1, push=False, out=lambda s: None)
    assert [x[1] for x in fake.starts] == ["burn-1", "burn-2"] and fake.stops, "the triage session is ended; the next step starts fresh on the lane's model"


def test_a_needs_your_test_or_residue_issue_is_never_closed_by_a_done_verdict(state, monkeypatch):
    """#8414: the one closure decision holds needs-your-test and residue for burn too."""
    fake = FakeGh({1: {"state": "OPEN", "labels": [{"name": "needs-your-test"}]}, 2: {"state": "OPEN", "labels": [{"name": "residue"}]}})
    monkeypatch.setattr(burn, "_gh", fake)
    verdicts(burn.verdict_file(state, "burn-m1", "burn-1"), {"issue": 1, "verdict": "done", "evidence": "e"}, {"issue": 2, "verdict": "done", "evidence": "e"})
    got = burn.apply_step({"id": "burn-m1"}, {"step": "burn-1", "issues": [1, 2]}, "", root=state, workroot=str(state))
    assert [(r["issue"], r["applied"]) for r in got] == [(1, False), (2, False)]
    assert not [a for a in fake.calls if a[:2] == ("issue", "close")]


def test_a_pass_over_several_verdicts_reads_the_specs_once(state, monkeypatch):
    """#8414 review: closure.owning (the one reader of the owning bullets) runs once per pass, not once per issue."""
    from fichero_builder import closure, triage
    reads = []
    monkeypatch.setattr(triage, "spec_files", lambda root: reads.append(root) or [])
    fake = FakeGh({n: {"state": "OPEN", "labels": []} for n in (1, 2, 3)})
    monkeypatch.setattr(burn, "_gh", fake)
    verdicts(burn.verdict_file(state, "burn-m1", "burn-1"), *({"issue": n, "verdict": "done", "evidence": "e"} for n in (1, 2, 3)))
    got = burn.apply_step({"id": "burn-m1"}, {"step": "burn-1", "issues": [1, 2, 3]}, "", root=state, workroot=str(state))
    assert [r["applied"] for r in got] == [True, True, True] and len(reads) == 1, reads
    assert closure.owning.__doc__ and "once per pass" in closure.owning.__doc__
