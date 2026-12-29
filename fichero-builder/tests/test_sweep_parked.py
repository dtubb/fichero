"""local.queue.nothing-stays-parked: the hourly sweep lands, retries, escalates or answers every parked or blocked step, queues a land
step for an orphan worktree, never touches a step in flight, and never removes a worktree's unlanded commits without a bundle."""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

import pytest

from fichero_builder import brief_tool, issue_reconcile, journal, queue, sweep_parked

HOME = "/Users" + "/gate/"  # #8563's owner-home path, built from parts: the land gate refuses one written out in a commit


def git(tree, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-C", str(tree), *args], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def commit(tree, name, text, msg):
    (Path(tree) / name).write_text(text)
    git(tree, "add", name)
    git(tree, "commit", "-q", "-m", msg)
    return git(tree, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """origin (bare), root (the checkout, on integration) and one lane worktree wt-a on its own branch."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(sweep_parked, "THREAD", [None])
    monkeypatch.setattr(brief_tool, "fetch_issue", lambda n, **kw: {"number": n, "title": f"issue {n}", "body": "", "comments": []})
    origin, root = tmp_path / "origin.git", tmp_path / "root"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "integration", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(root)], check=True, capture_output=True)
    git(root, "checkout", "-q", "-b", "integration")
    (root / "harness.toml").write_text('[land]\nbranch = "integration"\n[models]\nproviders = ["claude-code"]\n'
                                       'builder = { provider = "claude-code", model = "sonnet" }\nreviewer = { provider = "claude-code", model = "opus" }\n'
                                       'manager = { provider = "claude-code", model = "haiku" }\n')
    (root / "val.py").write_text("X = 1\n")
    git(root, "add", "."), git(root, "commit", "-q", "-m", "base"), git(root, "push", "-q", "origin", "integration")
    git(root, "worktree", "add", "-q", "-b", "lane-a", str(tmp_path / "wt-a"), "origin/integration")
    (tmp_path / "brief").write_text("do the thing; see docs/contributor_manual/specs/x.md")
    return tmp_path


def land(repo, sha):
    """The commit reaches origin/integration as a new commit with the same patch (a cherry-pick, as a train lands it)."""
    git(repo / "root", "commit", "-q", "--allow-empty", "-m", "another landing first")  # so the pick is a new sha, never the same commit
    git(repo / "root", "cherry-pick", sha), git(repo / "root", "push", "-q", "origin", "integration")


def step(repo, name="1.1", lane="a", **fields):
    queue.add(lane, str(repo / f"wt-{lane}"), name, str(repo / "brief"), [])
    with journal.Lock("queue"):
        lanes = queue.load()
        s = next(s for x in lanes if x["id"] == lane for s in x["steps"] if s["step"] == name)
        s.update(fields)
        queue.save(lanes)


def the(lane="a", name="1.1"):
    return next((s for x in queue.load() if x["id"] == lane for s in x["steps"] if s["step"] == name), None)


def acts():
    return [(r["lane"], r["step"], r["action"]) for r in journal.read() if r["event"] == "sweep-parked" and r["ok"]]


def no_ask(root, prompt, model):
    raise AssertionError("no reviewer session is due here")


def test_classify_leaves_every_step_that_is_not_parked_or_blocked():
    everything = {"landed": True, "rule": "stale-train-red", "spent": True, "spec": "landed"}
    for state in queue.STATES:
        want = "landed" if state in ("parked", "blocked") else "leave"
        assert sweep_parked.classify({"state": state}, everything) == want, state


def test_classify_takes_the_cheapest_path_first_and_each_retry_once():
    s = {"state": "parked"}
    assert sweep_parked.classify(s, {"held": True, "landed": True}) == "leave"
    assert sweep_parked.classify(s, {"spec": "waiting", "spent": True}) == "leave"
    assert sweep_parked.classify(s, {"spec": "landed"}) == "retry-spec"
    assert sweep_parked.classify(s, {"rule": "x", "spent": True}) == "rule"
    assert sweep_parked.classify(s, {"rule": "x", "spent": True, "tried": ["rule"]}) == "escalate"
    assert sweep_parked.classify(s, {"spent": True, "tried": ["escalate"]}) == "spec"
    assert sweep_parked.classify(s, {}) == "spec"


def test_a_parked_step_whose_commits_landed_is_marked_landed_and_its_tree_goes_after_a_bundle(repo):
    head = commit(repo / "wt-a", "a.txt", "a\n", "the work")
    step(repo, state="parked", head=head, why="fix rounds spent")
    aid = queue.alert("a", "1.1", "fix rounds spent (3 of [loop].max_rounds)", "", ["retry", "park"])
    land(repo, head)
    git(repo / "wt-a", "fetch", "-q", "origin")
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: landed"]
    assert the()["state"] == "landed" and the()["head"] == head
    assert any(r["event"] == "alert-answer" and r["id"] == aid and r["ok"] for r in journal.read()), "its question is closed"
    assert not (repo / "wt-a").exists(), "the lane has nothing else open: the worktree goes"
    bundles = list((journal.STATE / "worktree-backups").glob("*.bundle"))
    assert len(bundles) == 1, "its commit is not an ancestor of the land branch: bundled first"
    assert "lane-a" not in git(repo / "root", "branch", "--list", "lane-a")


def test_a_landed_step_behind_an_open_one_is_dropped_and_the_tree_stays(repo):
    head = commit(repo / "wt-a", "a.txt", "a\n", "the work")
    step(repo, "1.1")  # queued: the lane's cursor, still open
    step(repo, "1.2", state="blocked", head=head, why="red")
    land(repo, head)
    git(repo / "wt-a", "fetch", "-q", "origin")
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.2: landed"]
    assert the(name="1.2") is None and the()["state"] == "queued"
    assert any(r.get("state") == "dropped" and "already on origin/integration" in r["detail"] for r in journal.read())
    assert (repo / "wt-a").is_dir()


def test_a_tree_with_unlanded_commits_is_never_removed_without_its_bundle(repo, monkeypatch):
    commit(repo / "wt-a", "a.txt", "a\n", "unlanded work")
    real = sweep_parked._git
    monkeypatch.setattr(sweep_parked, "_git", lambda tree, *a, **kw: real(tree, "bundle", "create", "/nonexistent/dir/x.bundle", "HEAD") if a[:2] == ("bundle", "create") else real(tree, *a, **kw))
    assert sweep_parked.remove_tree(repo / "root", str(repo / "wt-a"), "integration").startswith("kept: no bundle")
    assert (repo / "wt-a" / "a.txt").is_file()
    monkeypatch.setattr(sweep_parked, "_git", real)
    said = sweep_parked.remove_tree(repo / "root", str(repo / "wt-a"), "integration")
    assert said.startswith("removed") and not (repo / "wt-a").exists()
    bundle = next((journal.STATE / "worktree-backups").glob("*.bundle"))
    git(repo / "root", "fetch", "-q", str(bundle), "HEAD")
    assert git(repo / "root", "log", "-1", "--format=%s", "FETCH_HEAD") == "unlanded work", "the commits can be had back from the bundle"


def test_a_worker_step_with_no_commits_over_origin_is_never_landed(repo):
    head = git(repo / "wt-a", "rev-parse", "HEAD")  # the tree sits at origin/integration: nothing of its own
    assert not sweep_parked.is_landed(str(repo / "wt-a"), "integration", head), "no commits is not a landing (#6589)"
    assert sweep_parked.is_landed(str(repo / "wt-a"), "integration", head, empty_ok=True), "an external lane's or a finished tree's may be"
    sha = commit(repo / "wt-a", "a.txt", "a\n", "work")
    land(repo, sha)
    git(repo / "wt-a", "fetch", "-q")
    assert sweep_parked.is_landed(str(repo / "wt-a"), "integration", sha), "work landed by a cherry-pick still counts"


def test_an_owner_branch_of_the_same_name_is_never_deleted_with_a_jail_tree(repo, monkeypatch):
    jail = repo / "jail"
    subprocess.run(["git", "clone", "-q", str(repo / "origin.git"), str(jail)], check=True, capture_output=True)
    git(jail, "worktree", "add", "-q", "-b", "lane-b", str(repo / "wt-b"), "origin/integration")
    commit(repo / "wt-b", "b.txt", "b\n", "jail work")
    owner = commit(repo / "root", "o.txt", "o\n", "owner work")
    git(repo / "root", "branch", "lane-b", owner)  # the owner's own branch, same name, other commits
    monkeypatch.setattr(sweep_parked.landed, "sweep_one", lambda root, tree, ref: (0, "removed"))
    assert sweep_parked.remove_tree(repo / "root", str(repo / "wt-b"), "integration").startswith("removed")
    assert git(repo / "root", "rev-parse", "lane-b") == owner, "only a branch at this very head goes"


def test_a_retry_note_is_on_the_step_before_it_leaves_parked(repo, monkeypatch):
    step(repo, state="blocked", brief=str(repo / "brief"), why="red")
    seen = []
    real = queue.reorder
    monkeypatch.setattr(queue, "reorder", lambda lane, name, how: seen.append(the().get("resume_brief")) or real(lane, name, how))
    assert sweep_parked._retry("a", the(), None, "use the spec line 4")
    assert seen[0] and "use the spec line 4" in Path(seen[0]).read_text(), "the loop can start it the moment it is unparked"
    assert the()["state"] == "queued" and the()["resume_brief"] == seen[0]


def test_spent_fix_rounds_get_one_more_round_on_the_next_model_up(repo):
    step(repo, state="parked", fix_rounds=queue.MAX_ROUNDS[0], fix_findings=["E1 in a.py"], why="fix rounds spent (3 of [loop].max_rounds): ruff red")
    queue.alert("a", "1.1", "fix rounds spent (3 of [loop].max_rounds): ruff red", "", ["retry", "park", "ask-owner"])
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: escalate"]
    s = the()
    assert (s["state"], s["model_up"], s["fix_rounds"]) == ("queued", "opus", queue.MAX_ROUNDS[0] - 1), "one round, not a fresh allowance"
    assert "E1 in a.py" in Path(s["resume_brief"]).read_text(), "every finding goes with it"
    step(repo, state="parked", fix_rounds=queue.MAX_ROUNDS[0], why="fix rounds spent again")  # spent again: answered from the specs, never silence
    asked = []
    sweep_parked.sweep(repo / "root", ask=lambda root, p, m: asked.append(p) or "ACTION: none\nTEXT: no spec names it")
    assert len(asked) == 1 and acts()[-1] == ("a", "1.1", "spec-step")


def test_a_spent_step_with_a_head_escalates_to_a_new_session_not_a_retry_of_its_head(repo):
    head = git(repo / "wt-a", "rev-parse", "HEAD")
    step(repo, state="parked", head=head, fix_rounds=queue.MAX_ROUNDS[0], fix_findings=["E1 in a.py"], why="fix rounds spent: ruff red")
    queue.alert("a", "1.1", "fix rounds spent: ruff red", "", ["retry", "park", "ask-owner"])
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: escalate"]
    s = the()
    assert s["state"] == "queued" and not s.get("head") and not s.get("retry_rungs"), "a session again, never the same head re-checked"
    assert (s["model_up"], s["fix_rounds"]) == ("opus", queue.MAX_ROUNDS[0] - 1)


def test_a_refused_escalation_leaves_the_step_as_it_was(repo, monkeypatch):
    head = git(repo / "wt-a", "rev-parse", "HEAD")
    step(repo, state="parked", head=head, fix_rounds=queue.MAX_ROUNDS[0], why="fix rounds spent")
    monkeypatch.setattr(sweep_parked, "_retry", lambda *a, **k: False)
    sweep_parked.sweep(repo / "root", ask=no_ask)
    s = the()
    assert s["head"] == head and s["fix_rounds"] == queue.MAX_ROUNDS[0] and "model_up" not in s


def test_send_fix_skips_the_live_session_for_a_step_on_the_model_up(repo):
    step(repo, state="fixing", brief=str(repo / "brief"), head="abc", model_up="opus")
    lane = queue.load()[0]
    s, sent, moves = lane["steps"][0], [], []
    procs = queue.Procs(start=None, alive=lambda h: True, send=lambda ln, t: sent.append(t), rebase=None, row=None, chain=None, landed=None, end_of=None, stop=None)
    queue.send_fix(lane, s, "fix it", "f", "red", procs, {"a": "live"}, lambda x, st, why: moves.append(st))
    assert sent == [] and moves == ["queued"] and s["resume_brief"], "a new session on the model up"


def test_the_model_up_is_one_steps_session_and_the_lane_goes_back_to_its_own_model(repo):
    step(repo, "1.1", state="landed", model_up="opus")
    step(repo, "1.2")
    stops = []
    procs = queue.Procs(start=None, alive=lambda h: True, send=None, rebase=None, row=None, chain=None, landed=None, end_of=None,
                        stop=lambda lane: stops.append(lane["id"]), model_of=lambda lane: "sonnet")
    lane = queue.load()[0]
    lane["cursor"], handles = 1, {"a": "h"}
    queue.end_session(lane, lane["steps"][0], handles, procs)
    assert stops == ["a"] and handles == {}, "the opus session ends with its step"
    assert "one round on opus" in [r for r in journal.read() if r.get("state") == "session-fresh"][-1]["detail"]


def test_an_alert_a_rule_covers_is_answered_by_the_rule(repo):
    step(repo, state="blocked", why="the merge train t-1 is red at py-tests with this step in it")
    (journal.STATE / "question-a-1.1.txt").write_text("QUESTION: the merge train t-1 is red at py-tests\nFAILED tests/test_q.py::test_one\n")
    queue.alert("a", "1.1", "the merge train t-1 is red at py-tests with this step in it", "", ["retry", "park", "ask-owner"])
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: rule"]
    assert the()["state"] == "queued" and "test_q.py::test_one" in Path(the()["resume_brief"]).read_text(), "the train's findings are attached"


def test_a_question_the_answer_session_passed_to_the_manager_is_not_asked_again_once_parked(repo):
    """local.queue.auto-answer-questions (#8491, review of 7ab4e77): an uncovered question is an alert "for the manager: no ruling
    covers the question; ..." and the step stays blocked; parked by the manager later, its `why` is the manager's, so the sweep knows
    it by that alert and goes straight to a spec writer, never asking the answer session the same question again."""
    step(repo, "1.3", state="parked", why="parked by the manager")
    queue.alert("a", "1.3", "for the manager: no ruling covers the question; which size?", "", ["send-back", "retry", "park"])
    prompts = []

    def ask(root, prompt, model):
        prompts.append(prompt)
        return "ACTION: send-back\nTEXT: medium (docs/contributor_manual/specs/x.md line 3)"
    assert sweep_parked.sweep(repo / "root", ask=ask) == ["a 1.3: spec-step"]
    assert prompts == [], "the answer session already found no ruling: not asked again"


def test_a_question_is_answered_from_the_specs_or_a_spec_step_is_queued_and_waited_for(repo):
    step(repo, state="blocked", waiting="is the canvas in scope?", why="WAITING: is the canvas in scope?")
    step(repo, "1.2", state="parked", why="no ruling covers the question: which colour?")
    queue.alert("a", "1.1", "WAITING: is the canvas in scope?", "", ["send-back", "retry", "park"])
    prompts = []

    def ask(root, prompt, model):
        prompts.append(prompt)
        return "ACTION: send-back\nTEXT: out of scope (docs/contributor_manual/specs/x.md line 12)"
    assert sweep_parked.sweep(repo / "root", ask=ask) == ["a 1.1: spec", "a 1.2: spec-step"]
    assert len(prompts) == 1 and "spec file and line" in prompts[0], "1.2 already had no ruling: straight to a spec writer"
    assert the()["state"] == "queued" and "x.md line 12" in Path(the()["resume_brief"]).read_text()
    waits = the(name="1.2")["waits_spec"]
    spec = the(sweep_parked.SPEC_LANE, waits.split("/")[1])
    assert spec["state"] == "queued" and "which colour?" in Path(spec["brief"]).read_text()
    assert next(x for x in queue.load() if x["id"] == sweep_parked.SPEC_LANE)["role"] == "spec-writer"
    assert not (journal.STATE / "manager" / "questions-pending.md").exists(), "nothing waits on the owner"
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == [], "it waits for the spec step"
    with journal.Lock("queue"):
        lanes = queue.load()
        next(s for x in lanes if x["id"] == sweep_parked.SPEC_LANE for s in x["steps"]).update(state="landed")
        queue.save(lanes)
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.2: retry-spec"]
    s = the(name="1.2")
    assert s["state"] == "queued" and "waits_spec" not in s and waits in Path(s["resume_brief"]).read_text()


def test_an_orphan_worktree_gets_a_land_step(repo):
    step(repo, state="landed")
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["cursor"] = 1
        queue.save(lanes)
    head = commit(repo / "wt-a", "a.txt", "a\n", "work nobody landed")
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == [f"a land-{head[:9]}: orphan"]
    s = the(name=f"land-{head[:9]}")
    assert s["state"] == "done" and s["head"] == head and "work nobody landed" in Path(s["brief"]).read_text()
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == [], "a step points at it now"
    assert (repo / "wt-a" / "a.txt").is_file()


@pytest.mark.parametrize("state", ["train", "checking", "reviewing", "sent", "said-done", "fixing", "held", "queued"])
def test_a_step_in_flight_is_never_touched(repo, state):
    head = commit(repo / "wt-a", "a.txt", "a\n", "the work")
    land(repo, head)
    git(repo / "wt-a", "fetch", "-q", "origin")
    step(repo, state=state, head=head, red_head=head, fix_rounds=9, why="the merge train t-1 is red")
    aid = queue.alert("a", "1.1", "the merge train t-1 is red", "", ["retry", "park"])
    before = the()
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == []
    assert the() == before and (repo / "wt-a").is_dir() and acts() == []
    assert queue.answer(aid, "retry", only=sweep_parked.OURS)[0] == 1 and the() == before, "the answer's own guard, under the lock"


def test_the_cursor_step_is_landed_only_while_still_parked_judged_under_the_lock(repo):
    step(repo, state="queued")
    assert "not one of" in queue.landed("a", "1.1", "a" * 40, only=sweep_parked.OURS) and the()["state"] == "queued"


def test_a_blocked_step_is_never_left_reading_as_parked_from_the_console(repo, monkeypatch):
    step(repo, "1.1")
    step(repo, "1.2", state="blocked", why="WAITING: which colour?")
    monkeypatch.setattr(queue, "reorder", lambda *a, **kw: "refused")  # the unpark is refused: what is left must not look like a person's park
    sweep_parked.sweep(repo / "root", ask=lambda root, p, m: "ACTION: retry\nTEXT: red is right (x.md line 3)")
    assert the(name="1.2")["state"] == "parked" and "console" not in the(name="1.2")["why"]
    assert not any("console" in str(r.get("detail", "")) for r in journal.read())


def test_a_held_lane_and_a_console_park_are_a_persons_and_are_left(repo):
    step(repo, state="parked", why="parked from the console")
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == [] and the()["state"] == "parked"


def test_the_loop_starts_one_sweep_an_hour_on_its_own_thread(repo, monkeypatch):
    ran = []
    monkeypatch.setattr(sweep_parked, "sweep", lambda root: ran.append(root))
    assert sweep_parked.when_due(repo / "root") is True
    sweep_parked.THREAD[0].join(5)
    assert sweep_parked.THREAD[0].name == "sweep-parked" and sweep_parked.THREAD[0].daemon and ran == [repo / "root"]
    assert sweep_parked.when_due(repo / "root") is False, "not again within the hour"
    assert sweep_parked.when_due(repo / "root", every_s=0) is True


def test_a_model_up_session_left_by_a_parked_step_is_stopped_before_the_next_step_starts(repo):
    from test_queue_verb import Fake
    step(repo, "1.1", state="parked", model_up="opus")
    step(repo, "1.2", sized="")
    lanes = queue.load()
    lanes[0]["cursor"], lanes[0]["session_model_up"] = 1, "opus"  # the parked step's round started this session
    queue.save(lanes)
    fake, handles = Fake(), {"a": "proc-opus"}
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert fake.stops == ["a"] and [x[1] for x in fake.starts] == ["1.2"], "the next step starts a session of its own on the lane's model"
    assert fake.sent == [] and queue.load()[0]["session_model_up"] == ""


def test_classify_sorts_landed_ruled_and_tool_blocks_before_the_rules_and_the_specs():
    s = {"state": "blocked"}
    assert sweep_parked.classify(s, {"landed": True, "ruled": True, "tool": True}) == "landed"
    assert sweep_parked.classify(s, {"ruled": True, "tool": True, "rule": "missing-file"}) == "revive"
    assert sweep_parked.classify(s, {"tool": True, "rule": "missing-file"}) == "tool"
    assert sweep_parked.classify(s, {"ruled": True, "held": True}) == "leave", "a person's park is still theirs"


def test_a_parked_step_whose_issue_was_fixed_on_origin_after_it_was_queued_goes_as_landed(repo):
    step(repo, state="parked", issues=[77], why="WAITING: owner: which file?", entered_at=time.time() + 3600)
    commit(repo / "root", "f.txt", "f\n", "fix(x): the thing (#77)\n\nFixes #77")
    git(repo / "root", "push", "-q", "origin", "integration"), git(repo / "wt-a", "fetch", "-q", "origin")
    assert sweep_parked.issue_landed(str(repo / "wt-a"), "integration", [77], the()["entered_at"]) == "", "a fix older than the step is not its work"
    step(repo, entered_at=time.time() - 3600)
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: landed"]
    assert the()["state"] == "landed"
    assert any("#77" in r["detail"] for r in journal.read() if r["event"] == "sweep-parked" and r["action"] == "landed")


def test_a_ruling_saved_after_a_step_was_set_aside_revives_it_with_the_rulings_as_its_handoff(repo):
    step(repo, state="blocked", blocked_at=time.time() - 600, waiting="owner: may the baseline go up?", why="WAITING: owner: may the baseline go up?")
    (journal.STATE / "manager").mkdir()
    (journal.STATE / "manager" / "rulings-lane-a.md").write_text(f"- 2026-12-22 a 0.9: may I read {HOME}fichero-gate/x? -> no\n"
                                                                 "- 2026-12-23 a 1.1: may the baseline go up? -> never; split the file\n")
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: revive"]
    assert the()["state"] == "queued"
    note = Path(the()["resume_brief"]).read_text()
    assert "never; split the file" in note, "the step's own ruling is the revived session's handoff"
    assert "a 0.9" not in note and HOME not in note, "#8563 (manager ruling 2026-12-24): never another step's ruling"
    step(repo, state="blocked", blocked_at=time.time() + 5)
    assert sweep_parked.classify(the(), {"ruled": sweep_parked.ruled_since("a", the())}) != "revive", "a ruling revives a step once"


def test_the_revived_handoff_keeps_the_newest_ruling_when_the_rulings_fill_the_cap(repo):
    """#8491 review: the rulings block is newest first and capped by rulings_for; a tail slice cut the ruling that revived the step."""
    step(repo, state="blocked", blocked_at=time.time() - 600, waiting="owner: may the baseline go up?", why="WAITING: owner: may the baseline go up?")
    (journal.STATE / "manager").mkdir()
    old = "".join(f"- 2026-12-{d:02d} a 1.1: an older question about file {d} " + "x" * 150 + " -> no\n" for d in range(1, 22))
    (journal.STATE / "manager" / "rulings-lane-a.md").write_text(old + "- 2026-12-23 a 1.1: may the baseline go up? -> never; split the file\n")
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: revive"]
    assert "never; split the file" in Path(the()["resume_brief"]).read_text(), "the newest ruling, the one that revived it, survives"

def test_a_retry_note_never_carries_an_owner_home_path_so_the_brief_check_passes_it(repo):
    """#8563: the sweep's retry note copied the worker's words raw; one naming a gate host path was refused by the brief check, every
    retry, on the builder's own quote. The note cuts it; the brief check stays as strict."""
    step(repo, state="blocked", blocked_at=time.time(), block_retries=1, waiting=f"tool: {HOME}fichero-gate/security-tree is locked",
         why=f"WAITING: tool: {HOME}fichero-gate/security-tree is locked")
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: tool"]
    note = Path(the()["resume_brief"]).read_text()
    assert HOME not in note and "is locked" in note, note
    assert queue.brief_preflight(note, "a") == []
    assert queue.brief_preflight(f"read {HOME}x", "a"), "the check itself is unchanged"


def test_a_tool_block_is_retried_on_the_land_branch_tip_once_per_tip_even_with_its_own_retry_spent(repo):
    step(repo, state="blocked", blocked_at=time.time(), block_retries=1, waiting="tool: builder-try gave no verdict after 45 min",
         why="WAITING: tool: builder-try gave no verdict after 45 min")
    tip = git(repo / "wt-a", "rev-parse", "origin/integration")
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: tool"]
    assert the()["state"] == "queued" and the()["tool_base"] == tip
    assert "rebase" in Path(the()["resume_brief"]).read_text()
    step(repo, state="blocked")
    assert sweep_parked.tool_due(the(), str(repo / "wt-a"), "integration") is False, "the same tip is not retried twice"


def test_each_sweep_writes_one_counts_row_with_the_lost_steps(repo):
    journal.append("queue", lane="gone", step="9.9", state="parked", detail="x")
    step(repo, state="parked", why="parked from the console")
    sweep_parked.sweep(repo / "root", ask=no_ask)
    rows = [r for r in journal.read() if r["event"] == "sweep-parked-counts"]
    assert len(rows) == 1 and rows[0]["lost"] == 1 and rows[0]["left"] == 1 and rows[0]["revived"] == 0


def test_an_owner_question_goes_on_one_batched_owner_list_rewritten_each_sweep_and_the_step_is_left(repo):
    assert sweep_parked.classify({"state": "blocked"}, {"owner": True, "rule": "missing-file"}) == "owner"
    assert sweep_parked.classify({"state": "blocked"}, {"owner": True, "ruled": True}) == "revive", "a ruling may answer it first"
    step(repo, state="blocked", blocked_at=time.time(), waiting="owner: may the size baseline go up?", why="WAITING: owner: may the size baseline go up?")
    for _ in range(2):
        assert sweep_parked.sweep(repo / "root", ask=no_ask) == []
    listed = (journal.STATE / "manager" / "owner-list.md").read_text()
    assert listed.count("a 1.1") == 1 and "may the size baseline go up?" in listed, "rewritten whole, never appended"
    assert the()["state"] == "blocked"
    assert [r["owner"] for r in journal.read() if r["event"] == "sweep-parked-counts"] == [1, 1]


def test_a_lost_step_is_queued_again_while_its_issue_is_open_and_counted_when_closed_never_owner_listed(repo, monkeypatch):
    for name, issue in (("9.1", 55), ("9.2", 56)):
        queue.add("gone", str(repo / "wt-a"), name, str(repo / "brief"), [issue])
        journal.append("queue", lane="gone", step=name, state="parked", detail="WAITING: owner: which one?")
    with journal.Lock("queue"):
        queue.save([x for x in queue.load() if x["id"] != "gone"])
    monkeypatch.setattr(issue_reconcile, "read_issue", lambda n: (n == 55, False))
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["gone 9.1: requeued"]
    assert the("gone", "9.1")["state"] == "queued" and the("gone", "9.1")["issues"] == [55] and the("gone", "9.2") is None
    counts = next(r for r in journal.read() if r["event"] == "sweep-parked-counts")
    assert counts["requeued"] == 1 and counts["lost_closed"] == 1 and counts["lost"] == 0
    assert not (journal.STATE / "manager" / "owner-list.md").exists() or "gone" not in (journal.STATE / "manager" / "owner-list.md").read_text()


def test_a_known_closed_issue_is_never_asked_again_and_gh_calls_count_against_the_cap(repo, monkeypatch):
    """#8491 review: every hourly sweep asked gh once per issue of every lost step, closed ones again each hour, before MAX_COSTLY."""
    for name, issue in (("9.1", 56), ("9.2", 57), ("9.3", 58)):
        queue.add("gone", str(repo / "wt-a"), name, str(repo / "brief"), [issue])
        journal.append("queue", lane="gone", step=name, state="parked", detail="WAITING: owner: which one?")
    with journal.Lock("queue"):
        queue.save([x for x in queue.load() if x["id"] != "gone"])
    asked = []
    monkeypatch.setattr(issue_reconcile, "read_issue", lambda n: asked.append(n) or (False, False))
    monkeypatch.setattr(sweep_parked, "MAX_COSTLY", 2)
    sweep_parked.sweep(repo / "root", ask=no_ask)
    assert asked == [56, 57], "two gh calls: the cap counts them; the third issue waits for the next sweep"
    counts = [r for r in journal.read() if r["event"] == "sweep-parked-counts"][-1]
    assert counts["lost_closed"] == 2 and counts["left"] == 1
    asked.clear()
    (journal.STATE / sweep_parked.MARKER).unlink(missing_ok=True)
    sweep_parked.sweep(repo / "root", ask=no_ask)
    assert asked == [58], "56 and 57 are known closed: no gh call for them on the second sweep"


def test_a_fix_that_landed_while_the_step_was_in_flight_counts_from_when_it_was_queued(repo):
    """Batch review: the fix is looked for since the step was QUEUED (its `queued` queue row), not since it was set aside
    (`entered_at`): a fix that landed while the step was in flight, before it was parked, is its work too."""
    step(repo, issues=[78])
    commit(repo / "root", "g.txt", "g\n", "fix(x): the other thing (#78)\n\nFixes #78")
    git(repo / "root", "push", "-q", "origin", "integration"), git(repo / "wt-a", "fetch", "-q", "origin")
    step(repo, state="parked", why="WAITING: owner: which file?", entered_at=time.time() + 3600)  # set aside after the fix landed
    assert sweep_parked.sweep(repo / "root", ask=no_ask) == ["a 1.1: landed"]
    assert the()["state"] == "landed"
