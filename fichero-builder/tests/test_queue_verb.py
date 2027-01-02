"""dev-workflows.tool.queue: one long-running worker per lane (a milestone), fed step by step: after DONE the queue checks,
reviews and lands that step, then sends the next brief into the SAME session; findings go back as a fix brief; a new session
only when the worker is gone. The processes are fakes; the transitions and rows are real."""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import console, journal, queue, watchdog


def pin_daily_window(monkeypatch) -> None:
    """#8592 (ruled 2026-12-29): the clock sits at 02:00 local, inside [loop].daily_hours; no train waits in these lanes."""
    monkeypatch.setattr(queue, "_now", lambda: time.mktime(time.localtime(time.time())[:3] + (2, 0, 0, 0, 0, -1)))


class Fake:
    """Each step's row appears once its brief is out; chain results are scripted per step, in order."""

    def __init__(self, chains=None, landed_rc=0, rebase="", moved=True, moves_integration=False):
        self.chains, self.landed_rc, self.rebase_why, self.moved, self.moves_integration = chains or {}, landed_rc, rebase, moved, moves_integration
        self.starts, self.sent, self.landed_calls, self.stops, self.seqs = [], [], [], [], set()
        self.alive_now, self.end = True, "gone"
        self.procs = queue.Procs(start=self.start, alive=lambda h: self.alive_now, send=self.send, rebase=lambda lane: self.rebase_why,
                                 row=self.row, chain=self.chain, landed=self.landed, end_of=lambda lane: self.end, stop=self.stop, sleep=lambda s: None)

    def start(self, lane, step):
        self.starts.append((lane["id"], step["step"], lane["seq"]))
        self.seqs.add(lane["seq"])
        self.alive_now = True
        return f"proc-{len(self.starts)}"

    def send(self, lane, text):
        self.sent.append(text)
        self.seqs.add(lane["seq"])

    def row(self, lane):
        return {"moved": self.moved} if lane["seq"] in self.seqs else None

    def chain(self, lane, step, stage):
        stage("checking"), stage("reviewing")
        script = self.chains.get(step["step"], [])
        r = script.pop(0) if script else {"ok": True}
        return {"ok": True, "head": "h" + step["step"], "why": "", "findings": "", **r}

    def landed(self, lane, head, push):
        self.landed_calls.append((head, push))
        if self.landed_rc == 0 and self.moves_integration:  # as a real landing, origin/integration moves to the snapshot landed (the split tests: no re-take)
            s = lane["steps"][lane["cursor"]] if lane.get("steps") and lane["cursor"] < len(lane["steps"]) else {}
            tree = s.get("land_tree", "")
            sha = subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() if tree else ""
            if sha:
                subprocess.run(["git", "-C", lane["worktree"], "update-ref", "refs/remotes/origin/integration", sha], capture_output=True)
        return self.landed_rc, "landed" if self.landed_rc == 0 else "REFUSED (verdict): no READY"

    def stop(self, lane):
        self.stops.append(lane["id"])


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    for n in ("1.1", "1.2"):
        (tmp_path / f"b{n}").write_text(f"brief {n}")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[queue]\nworkers = 2\n')
    return tmp_path


def lane(state):
    queue.add("m1", "/w/m1", "1.1", str(state / "b1.1"), [7])
    queue.add("m1", "/w/m1", "1.2", str(state / "b1.2"), [8], waits=["1.1"])


def steps():
    return {s["step"]: s for s in queue.load()[0]["steps"]}


def run(fake, **k):
    return queue.run(fake.procs, workers_n=1, push=k.pop("push", False), out=lambda s: None, **k)


def test_a_two_step_lane_lands_the_first_then_sends_the_second_into_the_same_session_and_stops_at_the_end(state):
    lane(state)
    fake = Fake()
    assert run(fake) == 0
    assert fake.starts == [("m1", "1.1", 1)], "one start: the second brief is not a second session"
    assert fake.sent == ["brief 1.2"]
    assert fake.landed_calls == [("h1.1", False), ("h1.2", False)]
    assert steps()["1.1"]["state"] == "landed" and steps()["1.2"]["state"] == "landed" and queue.load()[0]["cursor"] == 2
    assert fake.stops == ["m1"], "the lane is finished: the session ends"
    rows = [(r["step"], r["state"]) for r in journal.read() if r["event"] == "queue"]
    assert rows == [("1.1", "queued"), ("1.2", "queued"),
                    ("1.1", "sent"), ("1.1", "done"), ("1.1", "checking"), ("1.1", "reviewing"), ("1.1", "session-kept"), ("1.1", "landed"),
                    ("1.2", "sent"), ("1.2", "done"), ("1.2", "checking"), ("1.2", "reviewing"), ("1.2", "landed"),
                    ("-", "idle-window-closed")]


def test_a_red_check_goes_back_as_a_fix_brief_into_the_same_session_before_the_cursor_moves(state):
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "the check is red", "findings": "pytest: test_x failed"}]})
    assert run(fake) == 0
    assert len(fake.starts) == 1 and "pytest: test_x failed" in fake.sent[0] and "DONE <short sha" in fake.sent[0]
    assert fake.sent[1] == "brief 1.2", "the fix first, then the next step"
    assert fake.landed_calls[0] == ("h1.1", False) and steps()["1.1"]["rounds"] == 1


@pytest.mark.parametrize("kind", ["red", "not-ready", "refused"])
def test_two_fix_rounds_then_blocked_with_the_row_file_and_the_cursor_stays(state, kind):
    lane(state)
    bad = {"ok": False, "kind": kind, "why": "still wrong", "findings": "f"}
    fake = Fake(chains={"1.1": [dict(bad), dict(bad), dict(bad)]})
    assert run(fake) == 0
    assert len(fake.sent) == 2 and steps()["1.1"]["state"] == "blocked" and queue.load()[0]["cursor"] == 0 and not fake.landed_calls
    assert "still wrong" in (state / "s" / "question-m1-1.1.txt").read_text()
    assert steps()["1.2"]["state"] == "queued" and not fake.stops, "the worker waits idle for a person"


def test_an_error_in_the_chain_or_a_refused_landing_or_a_commitless_done_blocks_at_once(state):
    lane(state)  # #6893: a first error at a head is retried at once by the rule environment-red-retries; the second blocks
    assert run(Fake(chains={"1.1": [{"ok": False, "kind": "error", "why": "rules file broken"}] * 2})) == 0
    assert steps()["1.1"]["state"] == "blocked" and "rules file broken" in steps()["1.1"]["why"]
    queue.save([])
    lane(state)
    fake = Fake(landed_rc=1)
    assert run(fake, push=True) == 0
    assert steps()["1.1"]["state"] == "blocked" and "no READY" in steps()["1.1"]["why"] and fake.landed_calls == [("h1.1", True)]
    queue.save([])
    lane(state)
    assert run(Fake(moved=False)) == 0
    assert steps()["1.1"]["state"] == "blocked" and "no commit" in steps()["1.1"]["why"]


def test_an_issue_of_a_landed_step_that_stayed_open_is_a_row_and_on_the_step_never_a_close(state):
    """Owner ruling: a step's issues close through `builder landed` on a Fixes line; what did not is reported, and the lane goes on."""
    lane(state)
    fake = Fake()
    fake.procs.still_open = lambda the_lane, step: ["#8"] if step["step"] == "1.2" else []
    assert run(fake) == 0
    assert steps()["1.1"]["state"] == "landed" and "open" not in steps()["1.1"]["why"]
    assert steps()["1.2"]["state"] == "landed" and "still open: #8" in steps()["1.2"]["why"]
    assert [(r["step"], r["detail"]) for r in journal.read() if r["event"] == "queue" and r["state"] == "issue-open"] == [("1.2", "#8")]
    assert queue.load()[0]["cursor"] == 2


def test_a_landed_steps_issues_are_reconciled_the_row_names_each_result_and_an_open_one_stays_on_the_step(state):
    """dev-workflows.run.issues-close-when-done (a): the reconcile result replaces the plain issue-open row."""
    lane(state)
    fake = Fake()
    seen = []
    fake.procs.reconcile = lambda the_lane, step, head: (seen.append((step["step"], head)), [
        {"issue": 7, "cls": "CLOSE-A", "closed": True, "note": ""},
        {"issue": 8, "cls": "KEEP", "closed": False, "note": "a.gap [GAP] (s.md)"}] if step["step"] == "1.2" else [])[1]
    assert run(fake) == 0
    assert [s for s, _ in seen] == ["1.1", "1.2"] and seen[1][1] == "h1.2"
    assert "open" not in steps()["1.2"]["why"] and "open" not in steps()["1.1"]["why"], "the row carries it, the step line does not wait on it"
    rows = [(r["step"], r["state"], r["detail"]) for r in journal.read() if r["event"] == "queue" and r["state"] in ("issue-open", "issue-reconcile")]
    assert rows == [("1.2", "issue-reconcile", "#7 CLOSE-A closed; #8 KEEP: a.gap [GAP] (s.md)")]
    assert queue.load()[0]["cursor"] == 2


def test_the_landing_reconcile_runs_on_a_thread_when_the_loop_has_chains_and_a_crash_is_a_row(state):
    """The reconcile never holds the queue's loop: with chains it is a thread (joined like the other BUILDS), a crash a row."""
    import threading
    fake = Fake()
    gate, started = threading.Event(), threading.Event()

    def slow(the_lane, step, head):
        started.set()
        gate.wait(5)
        return [{"issue": 7, "cls": "CLOSE-A", "closed": True, "note": ""}]
    fake.procs.reconcile = slow
    queue.reconcile_landed(fake.procs, {"id": "m1"}, {"step": "1.1", "issues": [7]}, "h", {"pool": None})
    assert started.wait(5) and not [r for r in journal.read() if r["state"] == "issue-reconcile"], "returned while it still works"
    gate.set()
    queue.BUILDS[-1].join(5)
    assert [r["detail"] for r in journal.read() if r.get("state") == "issue-reconcile"] == ["#7 CLOSE-A closed"]
    fake.procs.reconcile = lambda *a: 1 / 0
    queue.reconcile_landed(fake.procs, {"id": "m1"}, {"step": "1.2", "issues": [8]}, "h", None)
    assert [r["detail"] for r in journal.read() if r.get("state") == "issue-reconcile"][-1].startswith("failed: ")


def test_a_reconcile_that_leaves_an_issue_unread_or_crashes_is_an_alert_naming_the_issue(state):
    """#6848: the landing reconcile failed on every landing and left the issues unread without a word."""
    fake = Fake()
    fake.procs.reconcile = lambda *a: [{"issue": 7, "cls": "UNREAD", "closed": False, "note": "reconcile failed: exit 128"},
                                       {"issue": 8, "cls": "CLOSE-A", "closed": True, "note": ""}]
    queue.reconcile_landed(fake.procs, {"id": "m1"}, {"step": "1.1", "issues": [7, 8]}, "h", None)
    fake.procs.reconcile = lambda *a: 1 / 0
    queue.reconcile_landed(fake.procs, {"id": "m1"}, {"step": "1.2", "issues": [9]}, "h", None)
    whats = [r["what"] for r in journal.read() if r["event"] == "alert"]
    assert len(whats) == 2 and "#7" in whats[0] and "#8" not in whats[0] and "#9" in whats[1]


def test_the_nightly_reconcile_runs_once_a_day_as_one_summary_row_and_a_failure_is_a_row(state):
    fake = Fake()
    queue.add("busy", "/w/y", "1.1", str(state / "b1.1"), [])
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert not (journal.STATE / queue.RECONCILE).exists(), "no reconcile declared: nothing runs"
    ran = []
    fake.procs.reconcile_nightly = lambda: (ran.append(1), (0, '{"open": 9, "CLOSE-A": 1, "closed": 1}'))[1]
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert ran == [1]
    assert [(r["state"], r["detail"]) for r in journal.read() if r["event"] == "issue-reconcile"] == [("ok", '{"open": 9, "CLOSE-A": 1, "closed": 1}')]
    (journal.STATE / queue.RECONCILE).write_text(f"{queue.time.time() - queue.DAILY_S - 1}\n")
    fake.procs.reconcile_nightly = lambda: (2, "gh is required")
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert [r["state"] for r in journal.read() if r["event"] == "issue-reconcile"] == ["ok", "failed"]


def test_the_open_check_reads_each_issue_from_gh_and_says_when_it_cannot(tmp_path):
    gh = tmp_path / "gh"
    gh.write_text('#!/bin/sh\ncase "$3" in 1) echo OPEN ;; 2) echo CLOSED ;; *) echo boom >&2; exit 1 ;; esac\n')
    gh.chmod(0o755)
    assert queue.open_of([1, 2, 3], str(gh)) == ["#1", "#3 (could not read)"]


def test_a_rebase_conflict_before_the_next_step_blocks_that_step(state):
    lane(state)
    assert run(Fake(rebase="rebase could not finish")) == 0
    assert steps()["1.1"]["state"] == "landed" and steps()["1.2"]["state"] == "blocked" and "could not finish" in steps()["1.2"]["why"]


def test_a_gone_worker_gets_a_new_session_on_the_same_step_and_a_parked_one_blocks(state, monkeypatch):
    monkeypatch.setattr(queue, "START_BACKOFF_S", 0)  # the backoff's own test: test_loop.py, start-backoff
    lane(state)
    fake = Fake()
    handles = {}
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "sent"
    fake.alive_now, fake.seqs = False, set()
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert [s[1:] for s in fake.starts] == [("1.1", 1), ("1.1", 2)], "a fresh sequence number: the old session's row cannot answer"
    fake.alive_now, fake.end = False, "parked"
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "blocked" and "parked" in steps()["1.1"]["why"]


def test_starts_that_die_on_the_same_error_class_are_one_alert_naming_it_and_a_row_for_each_other(state, monkeypatch):
    """#6589 gains-auto: a step whose session dies past RESTARTS blocks with the start error's class (tmux, session-gone, sign-in,
    other) in its alert; while that class's alert is open, another step dying on it blocks with a `recover` row
    (rule start-error-one-alert) naming that alert, not a second alert."""
    monkeypatch.setattr(queue, "START_BACKOFF_S", 0)
    queue.add("m1", "/w/m1", "1.1", str(state / "b1.1"), [7])
    queue.add("m2", "/w/m2", "2.1", str(state / "b1.2"), [8])
    fake = Fake()
    fake.procs.last_output = lambda ln: "error connecting to /private/tmp/tmux-503/default (No such file or directory)"
    handles = {}
    for _ in range(4):
        queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
        fake.alive_now, fake.seqs = False, set()
        queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
    assert [x["steps"][0]["state"] for x in queue.load()] == ["blocked", "blocked"]
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    assert "start error class: tmux" in a["what"]
    (row,) = [r for r in journal.read() if r.get("event") == "recover" and r.get("rule") == "start-error-one-alert"]
    assert row["alert"] == a["id"] and row["lane"] != a["lane"] and row["error_class"] == "tmux"
    assert queue.start_error_class("Please run /login: OAuth token revoked") == "sign-in"
    assert queue.start_error_class("the session is gone") == "session-gone" and queue.start_error_class("Killed: 9") == "other"


def test_an_old_alert_row_without_an_id_does_not_break_the_start_error_block(state):
    """#8211: the journal holds old alert rows with no id; a start error past RESTARTS still gives one recover row, no KeyError."""
    journal.path().parent.mkdir(parents=True, exist_ok=True)
    with journal.path().open("a") as f:
        f.write('{"event": "alert", "ts": "2026-11-15T00:00:00", "what": "perf (report-only) would be red"}\n')
    journal.append("alert", id="a-1", lane="x", step="1.1", what="boom (start error class: tmux)")
    with pytest.raises(ValueError, match="lacks id"):
        journal.append("alert", lane="x", what="no id")
    blocked = []
    block = lambda s, why, evidence="", quiet=False: blocked.append((why, quiet)) or True  # noqa: E731
    assert queue.start_error_block(block, {"id": "m2"}, {"step": "2.1"}, "died", "no server running on tmux")
    (row,) = [r for r in journal.read() if r.get("rule") == "start-error-one-alert"]
    assert row["alert"] == "a-1" and blocked[0][1] is True


def test_an_owner_restart_stops_the_old_session_before_starting_a_new_one(state, monkeypatch):
    """No handle for a sent step: the old session may still be up, and two workers must never share a worktree. Past the start-up
    grace (queue.START_GRACE_S): a session sent moments ago may still be starting."""
    lane(state)
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    fake.seqs = set()
    handles = {}
    later = queue._now() + queue.START_GRACE_S + 1
    monkeypatch.setattr(queue, "_now", lambda: later)
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert fake.stops == ["m1"] and len(fake.starts) == 1 and steps()["1.1"]["state"] == "queued"
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert len(fake.starts) == 2


def test_pause_leaves_the_worker_idle_with_nothing_sent_and_resume_sends_the_next_brief(state):
    lane(state)
    fake = Fake()
    handles = {}
    for _ in range(2):
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "landed"
    assert cli.main(["queue", "pause", "--lane", "m1", "--state", str(state / "s")]) == 0
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert fake.sent == [] and not fake.stops
    assert cli.main(["queue", "resume", "--lane", "m1", "--state", str(state / "s")]) == 0
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert fake.sent == ["brief 1.2"]


def test_the_worker_cap_holds_a_second_lane_back_until_the_first_is_finished(state):
    lane(state)
    queue.add("m2", "/w/m2", "1.1", str(state / "b1.1"), [9])
    fake = Fake()
    assert run(fake) == 0
    assert [s[0] for s in fake.starts] == ["m1", "m2"] and fake.stops == ["m1", "m2"]


def test_add_merges_steps_into_a_lane_and_keeps_their_state_and_the_verb_refuses_without_its_arguments(state, capsys, monkeypatch):
    lane(state)
    items = queue.load()
    items[0]["steps"][0]["state"] = "landed"
    queue.save(items)
    lane(state)
    assert [s["state"] for s in queue.load()[0]["steps"]] == ["landed", "queued"] and len(queue.load()) == 1
    assert cli.main(["queue", "add", "--lane", "m1", "--state", str(state / "s")]) == 1
    assert "needs" in capsys.readouterr().out
    loose = state / "loose-brief.txt"
    loose.write_text("the brief")
    monkeypatch.setattr("fichero_builder.work_store.open_store", lambda name, **kw: type("S", (), {"milestone_of": lambda self, n: ""})())
    assert cli.main(["queue", "add", "--lane", "m9", "--worktree", "/w", "--step", "1.1", "--brief", str(loose), "--issues", "3", "--state", str(state / "s")]) == 0
    assert queue.load()[1]["steps"][0]["issues"] == [3]


def test_add_copies_the_brief_into_state_manager_briefs_and_stores_the_copys_path(state, capsys):
    """#6589 item 21: a lane never depends on a loose file; a missing brief is refused."""
    loose = state / "loose-brief.txt"
    loose.write_text("the brief")
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "1.1", "--brief", str(loose), "--state", str(state / "s")]) == 0
    stored = Path(queue.load()[-1]["steps"][0]["brief"])
    assert stored == state / "s" / "manager" / "briefs" / "m7-1.1.txt" and stored.read_text() == "the brief"
    loose.unlink()
    assert stored.read_text() == "the brief", "the lane still has its brief when the loose file is gone"
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "1.2", "--brief", str(loose), "--state", str(state / "s")]) == 1
    assert "is not a file" in capsys.readouterr().out


def test_the_bare_verb_shows_each_step(state, capsys):
    lane(state)
    assert cli.main(["queue", "--state", str(state / "s")]) == 0
    assert capsys.readouterr().out.startswith("m1\t1.1\tqueued\t#7\t")


def test_the_workers_cap_comes_from_the_rules_file_and_defaults_to_one(state, tmp_path):
    assert queue.workers(state) == 2 and queue.workers(tmp_path / "nowhere") == 1


def test_the_real_landing_reads_the_lanes_own_verdict_store(state):
    argv = queue.landed_argv(state, "m1", "abc1234def", True)
    assert argv[3:5] == ["landed", "abc1234def"] and argv[argv.index("--verdicts") + 1] == str(state / "s" / "verdicts-m1.json") and argv[-1] == "--push"
    assert "--keep-worktree" in argv, "the lane's session is still working in that worktree"
    assert argv[argv.index("--lane") + 1] == "m1", "the landing names its lane on its spec-ok-proposed rows (review -82)"


def test_the_real_start_makes_the_worktree_and_runs_the_worker_side_with_its_feed_as_the_jail_user(state, monkeypatch):
    """The owner cannot read the worker's session file, so `builder run --feed` runs as the jail user; the feed folder is the
    owner's (a worker cannot write its own next brief)."""
    (state / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[jail]\nuser = "wu"\nworkroot = "' + str(state / "wr") + '"\n'
                                        '[models]\nproviders = ["claude-code"]\nbuilder = { provider = "claude-code", model = "sonnet" }\nreviewer = { provider = "claude-code", model = "opus" }\n')
    (state / "wr").mkdir()
    scripts, popens = [], []
    monkeypatch.setattr(queue.work, "as_worker", lambda a, s: (scripts.append(s), type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())[1])
    monkeypatch.setattr(queue.subprocess, "Popen", lambda argv, **k: popens.append(argv) or object())
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: "")  # no window of the lane's name is up (#6496)
    monkeypatch.setattr(queue, "run_alive", lambda j, feed: True)
    monkeypatch.setattr(queue.work, "ensure_pinned", lambda root, brief, base: str(state))
    monkeypatch.setattr(queue.land_tool, "resolve_branch", lambda repo, branch: "d" * 40)  # the pinned copy the worker imports from (#6466)
    procs = queue.real_procs(state)
    the_lane = {"id": "m1", "worktree": str(state / "wr" / "wt-m1"), "seq": 3}
    procs.start(the_lane, {"step": "1.1", "brief": str(state / "b1.1"), "issues": [7]})
    assert "worktree add" in scripts[0] and "lane-m1" in scripts[0] and "origin/integration" in scripts[0] and str(state / "wr" / "root") in scripts[0]
    feed = Path(the_lane["feed"])
    assert feed.parent == state / "wr" and feed.name.startswith("inbox-m1-3-") and feed.is_dir() and not feed.is_symlink()
    assert popens[0][:5] == ["/usr/bin/sudo", "-n", "-H", "-u", "wu"] or popens[0][1:5] == ["-n", "-H", "-u", "wu"]
    cmd = popens[0][-1]
    assert f"--feed {feed}" in cmd and "--seq 3" in cmd and "--name m1" in cmd
    assert f"--brief {feed}/brief.txt" in cmd and (feed / "brief.txt").read_text() == "brief 1.1" and (feed / "brief.txt").stat().st_mode & 0o777 == 0o644, \
        "#6466: the brief under the owner's state dir is unreadable by the jail user; its copy in the inbox is what the worker reads"
    procs.send({**the_lane, "seq": 4}, "next")
    assert (feed / "msg-4.txt").read_text() == "next"
    procs.stop(the_lane)
    assert (feed / "stop").exists()


def test_a_planted_inbox_cannot_turn_the_owners_chmod_or_writes_on_another_folder(state, monkeypatch):
    """The workroot is world-writable, so a predictable inbox name could be a worker's symlink to the owner's home: mkdir accepted it,
    chmod followed it, and send and stop wrote through it as the owner. The owner's folder is made exclusively under a name it picks."""
    wr, private = state / "wr", state / "private"
    wr.mkdir(), private.mkdir()
    private.chmod(0o700)
    (state / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[jail]\nuser = "wu"\nworkroot = "' + str(wr) + '"\n'
                                        '[models]\nproviders = ["claude-code"]\nbuilder = { provider = "claude-code", model = "sonnet" }\nreviewer = { provider = "claude-code", model = "opus" }\n')
    (wr / "inbox-m1-3").symlink_to(private)
    monkeypatch.setattr(queue.work, "as_worker", lambda a, s: type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    monkeypatch.setattr(queue.work, "ensure_pinned", lambda root, brief, base: str(state))
    monkeypatch.setattr(queue.land_tool, "resolve_branch", lambda repo, branch: "d" * 40)
    monkeypatch.setattr(queue.subprocess, "Popen", lambda argv, **k: object())
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: "")
    monkeypatch.setattr(queue, "run_alive", lambda j, feed: True)
    the_lane = {"id": "m1", "worktree": str(wr / "wt-m1"), "seq": 3}
    procs = queue.real_procs(state)
    procs.start(the_lane, {"step": "1.1", "brief": str(state / "b1.1"), "issues": [7]})
    procs.send({**the_lane, "seq": 4}, "next")
    procs.stop(the_lane)
    assert private.stat().st_mode & 0o777 == 0o700 and list(private.iterdir()) == [], "nothing reached the folder the link points at"
    assert (Path(the_lane["feed"]) / "msg-4.txt").read_text() == "next"


def test_a_relative_worktree_is_stored_absolute(state, monkeypatch):
    """The worker's side resolves from the workroot and the owner's from its cwd: a relative path would mean two places."""
    monkeypatch.chdir(state)
    queue.add("m3", "rel/wt", "1.1", "/b", [1])
    assert queue.load()[-1]["worktree"] == str(Path.cwd() / "rel" / "wt")


def test_a_gh_that_times_out_or_is_missing_counts_as_unread_and_the_lane_goes_on(state, tmp_path, monkeypatch):
    """Review of range 5: after the push, a traceback here killed the loop before the cursor moved, and a restart then blocked a step that had landed."""
    assert queue.open_of([1], str(tmp_path / "no-such-gh")) == ["#1 (could not read)"]

    def slow(argv, **k):
        raise queue.subprocess.TimeoutExpired(argv, 60)
    monkeypatch.setattr(queue.subprocess, "run", slow)
    assert queue.open_of([2]) == ["#2 (could not read)"]


def test_the_open_check_runs_from_the_repo_so_gh_knows_which_one(state, monkeypatch):
    seen = {}

    def run(argv, **k):
        seen.update(k)
        return type("R", (), {"returncode": 0, "stdout": "CLOSED", "stderr": ""})()
    monkeypatch.setattr(queue.subprocess, "run", run)
    assert queue.open_of([1], cwd="/repo") == [] and seen["cwd"] == "/repo"


def _feeding(fake, state, names):
    """The build order as a fake: each milestone one step `<name>.1`; next_milestone hands out the first one no lane holds."""
    for n in names:
        (state / f"b{n}").write_text(f"brief {n}")
    taken_log = []

    def next_milestone(taken):
        n = next((x for x in names if x not in taken), None)
        if n is None:
            return None
        taken_log.append(n)
        return n, f"/w/{n}", [{"step": f"{n}.1", "brief": str(state / f"b{n}"), "issues": [1], "waits": []}]
    fake.procs.next_milestone = next_milestone
    return taken_log


def test_the_queue_rolls_on_to_the_next_build_order_milestone_when_a_lanes_steps_have_landed(state):
    """Owner 2026-11-02: one command runs a spec to the end, then the next build-order milestone, until the order is done."""
    fake = Fake()
    taken = _feeding(fake, state, ["ma", "mb", "mc"])
    assert queue.run(fake.procs, workers_n=1, push=True, lanes_n=1, out=lambda s: None) == 0
    assert taken == ["ma", "mb", "mc"] and [s[0] for s in fake.starts] == ["ma", "mb", "mc"], "one milestone at a time, in order"
    assert fake.landed_calls == [("hma.1", True), ("hmb.1", True), ("hmc.1", True)]
    assert all(x["cursor"] == len(x["steps"]) for x in queue.load())


def test_a_landed_milestone_builds_no_dev_dmg(state):
    """run.nightly-build (#6665): the per-landing dev build is gone; the roll-on goes on and no `built` row is written."""
    fake = Fake()
    taken = _feeding(fake, state, ["ma", "mb"])
    assert not hasattr(fake.procs, "build"), "the Procs table has no build"
    assert queue.run(fake.procs, workers_n=1, push=True, lanes_n=1, out=lambda s: None) == 0
    assert taken == ["ma", "mb"]
    assert not [r for r in journal.read() if r["event"] == "queue" and r["state"] in ("built", "build-failed", "build-skipped")]
    assert not any(t.name.startswith("build-") for t in queue.BUILDS)


def test_a_question_stops_the_roll_on_and_the_next_milestone_is_not_taken(state):
    fake = Fake(chains={"mb.1": [{"ok": False, "kind": "error", "why": "the ladder could not start"}] * 2})  # the first is retried at once (#6893)
    taken = _feeding(fake, state, ["ma", "mb", "mc"])
    assert queue.run(fake.procs, workers_n=1, push=True, lanes_n=1, out=lambda s: None) == 0
    assert taken == ["ma", "mb"], "mb is blocked on a QUESTION: it holds the one lane"
    assert (journal.STATE / "question-mb-mb.1.txt").is_file()


def test_n_lanes_hold_n_milestones_and_their_chains_overlap_but_the_ladder_is_one_at_a_time(state):
    """`--lanes 2`: two milestones at once; a lane's check waits only for the ladder lock, never for the other lane's work."""
    import threading
    import time

    fake = Fake()
    taken = _feeding(fake, state, ["ma", "mb", "mc"])
    started = {n: threading.Event() for n in ("ma", "mb", "mc")}
    held, peak, log = [0], [0], []
    base_chain = fake.chain

    def chain(lane, step, stage):
        started[lane["id"]].set()
        if lane["id"] == "ma" and not started["mb"].wait(10):  # ma's chain is still running when mb's starts
            return {"ok": False, "kind": "error", "why": "mb's chain waited for ma's"}
        with journal.Lock("ladder"):
            held[0] += 1
            peak[0] = max(peak[0], held[0])
            time.sleep(0.05)
            held[0] -= 1
        log.append(lane["id"])
        return base_chain(lane, step, stage)
    fake.procs.chain = chain
    active_peak = [0]
    orig_start = fake.procs.start

    def start(lane, step):
        active_peak[0] = max(active_peak[0], sum(1 for x in queue.load() if x["cursor"] < len(x["steps"])))
        return orig_start(lane, step)
    fake.procs.start = start
    assert queue.run(fake.procs, workers_n=2, push=True, lanes_n=2, out=lambda s: None) == 0
    assert taken == ["ma", "mb", "mc"] and set(log) == {"ma", "mb", "mc"}, "ma landed: mb's chain started while ma's ran"
    assert peak[0] == 1, "one ladder at a time"
    assert active_peak[0] == 2, "never more than two milestones held"
    assert sorted(h for h, _ in fake.landed_calls) == ["hma.1", "hmb.1", "hmc.1"]


def test_a_blocked_step_labels_its_issues_needs_your_decision_and_comments_the_question(state, tmp_path):
    """#6343: a QUESTION was only a file and a row; the owner could not see it from GitHub (issues-and-labels: a question labels
    needs-your-decision and comments). A gh that fails is a row, never a traceback; resume takes the label off."""
    calls = tmp_path / "calls"
    gh = tmp_path / "gh"
    gh.write_text(f'#!/bin/sh\necho "$*" >> {__import__("shlex").quote(str(calls))}\n')
    gh.chmod(0o755)
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "error", "why": "rules file broken"}] * 2})  # the first is retried at once (#6893)
    assert run(fake) == 0 and steps()["1.1"]["state"] == "blocked"
    assert not calls.exists(), "since the loop's alerts (2026-11-02) a block goes to the manager first: ask-owner puts it on GitHub"
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    assert cli.main(["alert", a["id"], "ask-owner", "--state", str(state / "s"), "--gh", str(gh), "--root", str(state)]) == 0
    seen = calls.read_text().splitlines()
    assert "issue edit 7 --add-label needs-your-decision" in seen
    assert any(x.startswith("issue comment 7 --body QUESTION (queue m1 1.1): rules file broken") for x in seen), seen
    queue.ask([7], "m1 1.1", "x", gh=str(tmp_path / "no-such-gh"))  # never raises
    assert [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "ask-failed"]
    assert cli.main(["queue", "resume", "--lane", "m1", "--state", str(state / "s"), "--gh", str(gh)]) == 0
    assert "issue edit 7 --remove-label needs-your-decision" in calls.read_text().splitlines()


def test_ticked_issues_become_one_lane_with_one_cluster_brief(state, monkeypatch):
    """Owner 2026-11-02: tick issues in the console and Start as one lane: `builder lane <name> --issues N...`."""
    from fichero_builder import brief_tool, land_tool
    (state / "harness.toml").write_text(state.joinpath("harness.toml").read_text() + f'[jail]\nworkroot = "{state / "wr"}"\n')
    monkeypatch.setattr(brief_tool, "fetch_issue", lambda n, gh="gh": {"number": n, "title": f"issue {n}", "body": "b", "labels": []})
    monkeypatch.setattr(brief_tool, "cluster", lambda issues, **k: "BRIEF " + " ".join(f"#{i['number']}" for i in issues))
    monkeypatch.setattr(land_tool, "resolve_branch", lambda repo, b: "abc")
    rc, out = queue.lane_from_issues(state, "ux-fixes", [11, 12])
    assert rc == 0, out
    (ln,) = [x for x in queue.load() if x["id"] == "ux-fixes"]
    assert ln["kind"] == "worker" and ln["worktree"] == str(state / "wr" / "wt-ux-fixes") and ln["steps"][0]["issues"] == [11, 12]
    assert open(ln["steps"][0]["brief"]).read() == "BRIEF #11 #12"
    assert queue.lane_from_issues(state, "ux-fixes", [13])[0] == 1, "a working lane is not given a second cluster"


def test_the_watchdog_restarts_a_silent_loop_once_per_silence_and_names_the_new_pid(state, monkeypatch):
    """2026-11-02: the loop sat 17 min in one tick and nobody restarted it. `builder heartbeat --restart ROOT`: a new stale alert
    kills the loop in loop.pid (and its children), starts a new one, writes its pid; the same silence does nothing twice."""
    import subprocess as sp
    import time
    old = sp.Popen(["bash", "-c", "sleep 60 & sleep 60; wait"])  # a child and its own children, like a build's scripts
    time.sleep(0.3)
    journal.STATE.mkdir(parents=True, exist_ok=True)
    (journal.STATE / "loop.pid").write_text(f"{old.pid}\n")
    spawned = []
    shim = type("S", (), {"run": staticmethod(sp.run), "DEVNULL": sp.DEVNULL,
                          "Popen": staticmethod(lambda argv, **kw: spawned.append(argv) or type("P", (), {"pid": 424242})())})
    monkeypatch.setattr(queue, "subprocess", shim)  # only the new loop's start is faked; pkill runs for real
    journal.append("loop", state="tick", lanes=[], busy=False)
    rows = journal.read()
    far = time.mktime(time.strptime(rows[-1]["ts"], "%Y-%m-%dT%H:%M:%S")) + 400
    aid = queue.heartbeat_check(30.0, 3, now=far)
    assert aid and queue.restart_loop("/root", 30.0) == 424242
    old.wait(5)
    assert old.returncode is not None, "the stale loop was killed"
    assert sp.run(["pgrep", "-P", str(old.pid)], capture_output=True).returncode == 1, "and its children"
    assert (journal.STATE / "loop.pid").read_text().strip() == "424242" and "loop" in spawned[0] and "/root" in spawned[0]
    assert queue.heartbeat_check(30.0, 3, now=far + 60) is None, "once per silence"
    assert any(r.get("event") == "loop" and r.get("state") == "restarted" and r.get("pid") == 424242 for r in journal.read())


def test_the_watchdog_refuses_with_no_loop_pid_and_starts_no_second_loop(state, monkeypatch):
    """Review 2026-11-02: with no loop.pid the restart killed nothing and started a second loop beside the stuck one."""
    spawned = []
    monkeypatch.setattr(queue.subprocess, "Popen", lambda *a, **k: spawned.append(a) or None)
    assert queue.restart_loop("/root", 30.0) == 0 and not spawned
    assert any(r.get("event") == "loop" and r.get("state") == "restart-refused" for r in journal.read())


def test_a_ladder_cancelled_by_a_newer_head_ends_without_an_alert_a_tell_or_a_finding(state):
    """Manager 2026-11-03 (sharing 31c10f84a cancelled by the resubmit still raised alert -118 and a findings tell): resubmit mid-ladder."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    fake = Fake()
    told = []
    fake.procs.tell = lambda lane, text: told.append(text) or ""
    inside, release = threading.Event(), threading.Event()

    def chain(lane, step, stage):
        stage("checking"), inside.set(), release.wait(10)
        return {"ok": False, "kind": "red", "why": "cancelled: superseded by a newer head", "findings": "guards: cancelled", "head": "old000000"}
    fake.procs.chain = chain
    queue.add("ext", "/w/ext", "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head="old000000")
    queue.save(lanes)
    with ThreadPoolExecutor(1) as pool:
        chains = {"pool": pool}
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert inside.wait(5)
        lanes = queue.load()  # `builder done` at the newer head, mid-guards
        lanes[0]["steps"][0].update(state="done", head="new000000")
        queue.save(lanes)
        release.set()
        chains["ext"].result(5)
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
    assert not [r for r in journal.read() if r["event"] == "alert"], "no alert row for the cancelled ladder"
    assert told == [], "and nothing is told to the lane"
    assert any(r.get("state") == "stale-result" for r in journal.read() if r["event"] == "queue")
    s = queue.load()[0]["steps"][0]
    assert s["head"] == "new000000" and s["state"] == "done", "the newer head is untouched"


def test_a_product_landing_earns_one_verify_all_once_every_lane_is_idle_and_a_harness_only_landing_earns_none(state):
    """dev-workflows.run.verify-all (manager 2026-11-03): one verify-all after a product landing, never pushing, red = an alert."""
    for product, want in ((True, ["run"]), (False, [])):
        fake = Fake()
        ran = []
        fake.procs.touches_product = lambda lane, head, p=product: p
        fake.procs.verify_all = lambda: (ran.append("run"), (1, "NOT VERIFIED abc") if product else (0, ""))[1]
        queue.add(f"l{product}", "/w/x", "1.1", str(state / "b1.1"), [])
        assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
        assert ran == want, f"product={product}"
    assert [r["state"] for r in journal.read() if r["event"] == "queue" and r["state"] in ("verified", "verify-failed")] == ["verify-failed"]
    assert [r["step"] for r in journal.read() if r["event"] == "alert"] == ["verify"], "a red verify-all is an alert"
    assert not (journal.STATE / queue.VERIFY_PENDING).exists(), "the marker is consumed: once per landing"


def test_verify_all_runs_when_the_milestone_is_complete_not_after_every_product_landing(state):
    """owner 2026-11-03: a worker lane's first of two steps landing earns nothing; its last earns one. External lanes: the manual verb."""
    fake = Fake()
    ran = []
    fake.procs.touches_product = lambda lane, head: True
    fake.procs.verify_all = lambda: (ran.append(1), (0, "VERIFIED"))[1]
    queue.add("l", "/w/x", "1.1", str(state / "b1.1"), [])
    queue.add("l", "/w/x", "1.2", str(state / "b1.2"), [], waits=["1.1"])
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert ran == [] and [x["state"] for x in queue.load()[0]["steps"]].count("landed") <= 1
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert ran == [1] and [x["state"] for x in queue.load()[0]["steps"]] == ["landed", "landed"]


def test_verify_all_waits_while_a_lane_is_busy_and_never_runs_for_an_unpushed_landing(state):
    fake = Fake()
    ran = []
    fake.procs.verify_all = lambda: (ran.append(1), (0, "VERIFIED"))[1]
    queue.add("l", "/w/x", "1.1", str(state / "b1.1"), [])
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert ran == [] and not (journal.STATE / queue.VERIFY_PENDING).exists(), "push=False: nothing landed for real"
    (journal.STATE / queue.VERIFY_PENDING).write_text("abc")
    queue.add("busy", "/w/y", "1.1", str(state / "b1.1"), [])
    assert queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None) is True and ran == [], "a lane with work left: not yet"



def test_the_daily_builds_run_once_a_day_in_the_night_window_and_a_red_one_is_an_alert(state, monkeypatch):
    """#6390 (owner 2026-11-07): the iOS app and the Swift test target, built once a day; no [check.daily_builds] = never.
    #8592 (ruled 2026-12-29): they start only inside [loop].daily_hours (default 01:00-05:00) and only when no train waits, so the
    clock is pinned to 02:00 local; every assert below is unchanged."""
    fake = Fake()
    pin_daily_window(monkeypatch)
    queue.add("busy", "/w/y", "1.1", str(state / "b1.1"), [])
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert not (journal.STATE / queue.DAILY).exists(), "no daily builds declared: nothing runs"
    ran = []
    fake.procs.daily_builds = lambda: (ran.append(1), (1, "ios-sim: GREEN\ntests: RED T.swift:26:9: error: cannot find 'X' (log l)"))[1]
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert ran == [1], "once a day, though a lane is busy"
    assert [r["state"] for r in journal.read() if r["event"] == "daily-builds"] == ["red"]
    alerts = [r for r in journal.read() if r["event"] == "alert"]
    assert len(alerts) == 1 and alerts[0]["step"] == "daily-builds" and "tests: RED T.swift:26:9" in alerts[0]["what"]
    (journal.STATE / queue.DAILY).write_text(f"{queue.time.time() - queue.DAILY_S - 1}\n")
    fake.procs.daily_builds = lambda: (ran.append(2), (0, "ios-sim: GREEN\ntests: GREEN"))[1]
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert ran == [1, 2] and len([r for r in journal.read() if r["event"] == "alert"]) == 1, "a day later: again; green = no alert"

def test_a_red_daily_build_alert_names_its_log_files_as_evidence(state, monkeypatch):
    """2026-12-08: the alert's evidence was the build-logs folder and the log was "-"; now it is the file each red line names."""
    pin_daily_window(monkeypatch)  # #8592: the daily builds start only inside [loop].daily_hours
    fake = Fake()
    queue.add("busy", "/w/y", "1.1", str(state / "b1.1"), [])
    fake.procs.daily_builds = lambda: (1, "ios-sim: RED T.swift:1:1: error: x (log /s/build-logs/daily-ios-sim-1-air.log)\nscan-tests: GREEN")
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    alerts = [r for r in journal.read() if r["event"] == "alert"]
    assert alerts and alerts[0]["evidence"] == "/s/build-logs/daily-ios-sim-1-air.log"

def test_a_daily_build_with_no_log_kept_alerts_the_builder_bug_line_not_the_last_line(state, monkeypatch):
    """The exit-2 alert quotes the BUILDER BUG / COULD NOT RUN line, never a trailing `scan-tests: GREEN`."""
    pin_daily_window(monkeypatch)  # #8592: the daily builds start only inside [loop].daily_hours
    fake = Fake()
    queue.add("busy", "/w/y", "1.1", str(state / "b1.1"), [])
    fake.procs.daily_builds = lambda: (2, "ios-sim: BUILDER BUG no log kept\nscan-tests: GREEN")
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    alerts = [r for r in journal.read() if r["event"] == "alert"]
    assert alerts and "BUILDER BUG no log kept" in alerts[0]["what"] and "scan-tests: GREEN" not in alerts[0]["what"]

def test_a_lane_named_in_opus_lanes_gets_the_full_reviewer_and_others_the_fast_one(state, monkeypatch):
    """Owner 2026-11-06 (t28): [models].opus_lanes; a named lane's batches always get the full reviewer, any other the fast one."""
    (state / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n'
                                        '[models]\nproviders = ["claude-code"]\nbuilder = { provider = "claude-code", model = "sonnet" }\n'
                                        'reviewer = { provider = "claude-code", model = "opus" }\nreviewer_fast = { provider = "claude-code", model = "sonnet" }\n'
                                        'opus_lanes = ["lane-sharing"]\n')
    seen = {}
    monkeypatch.setattr(queue, "carry_in_lane", lambda *a, **k: False)
    monkeypatch.setattr(queue.work, "ensure_pinned", lambda *a, **k: "/p")
    monkeypatch.setattr(queue.land_tool, "resolve_branch", lambda repo, branch: "b" * 40)
    monkeypatch.setattr(queue.work, "after_run", lambda a, repo, branch, reviewer, stage=None: seen.setdefault(a.name, a.reviewer_fast) and {"ok": True})
    procs = queue.real_procs(state)
    for lane in ("lane-sharing", "lane-ie"):
        procs.chain({"id": lane, "worktree": "/w", "kind": "external"}, {"step": "b1", "brief": "/b", "issues": []}, lambda s: None)
    assert seen == {"lane-sharing": "opus", "lane-ie": "sonnet"}


def test_queue_move_park_and_unpark_reorder_the_steps_behind_the_cursor_under_the_lock_and_refuse_the_rest(state, capsys):
    """#6467 (run.loop-plan): the owner orders a lane's queue from the console; the verbs behind it. `move --to N` puts a queued or
    parked step at position N among the steps from the cursor on; the cursor's own step and a landed one never move; `park` sends a
    queued or blocked step to the end as parked; `unpark` makes a parked step queued. Each is one `queue` row."""
    for n in ("1.1", "1.2", "1.3", "1.4"):
        queue.add("m1", "/w/m1", n, str(state / "b1.1"), [])
    lanes = queue.load()
    lanes[0]["steps"][0]["state"], lanes[0]["cursor"] = "landed", 1
    queue.save(lanes)
    st = ["--state", str(journal.STATE)]
    assert cli.main(["queue", "move", "--lane", "m1", "--step", "1.4", "--to", "1", *st]) == 0
    assert [s["step"] for s in queue.load()[0]["steps"]] == ["1.1", "1.4", "1.2", "1.3"], "1.4 is now the cursor's step"
    assert cli.main(["queue", "move", "--lane", "m1", "--step", "1.1", "--to", "3", *st]) == 1 and "REFUSED" in capsys.readouterr().out, "a landed step"
    assert cli.main(["queue", "park", "--lane", "m1", "--step", "1.4", *st]) == 0
    assert [(s["step"], s["state"]) for s in queue.load()[0]["steps"]][1:] == [("1.2", "queued"), ("1.3", "queued"), ("1.4", "parked")]
    assert cli.main(["queue", "unpark", "--lane", "m1", "--step", "1.4", *st]) == 0
    assert queue.load()[0]["steps"][-1]["state"] == "queued"
    assert cli.main(["queue", "move", "--lane", "m1", "--step", "1.4", "--to", "9", *st]) == 0, "past the end: the end"
    assert cli.main(["queue", "move", "--lane", "m1", "--step", "1.4", "--to", "0", *st]) == 0 and [s["step"] for s in queue.load()[0]["steps"]] == ["1.1", "1.4", "1.2", "1.3"], "before the cursor: at the cursor"
    assert cli.main(["queue", "park", "--lane", "m1", "--step", "1.1", *st]) == 1, "a landed step is never parked"
    assert cli.main(["queue", "move", "--lane", "zz", "--step", "1.1", "--to", "1", *st]) == 1
    assert [r["state"] for r in journal.read() if r.get("event") == "queue" and r.get("lane") == "m1" and r.get("state") in ("moved", "parked", "unparked")] == ["moved", "parked", "unparked", "moved", "moved"]


def test_queue_drop_takes_a_parked_step_out_of_its_lane_with_a_reason_and_refuses_anything_else(state, capsys):
    """#6589: a superseded parked step stayed on the console for a week; `drop --text why` removes a PARKED step, one `dropped` row."""
    for n in ("1.1", "1.2"):
        queue.add("m1", "/w/m1", n, str(state / "b1.1"), [])
    st = ["--state", str(journal.STATE)]
    lanes = queue.load()
    lanes[0]["steps"][1]["rounds"] = 1  # it has started: a queued step with a round is in flight (local.queue.drop-takes-a-queued-step)
    queue.save(lanes)
    assert cli.main(["queue", "drop", "--lane", "m1", "--step", "1.2", "--text", "x", *st]) == 1, "a queued step that started is not dropped"
    assert cli.main(["queue", "park", "--lane", "m1", "--step", "1.2", *st]) == 0
    assert cli.main(["queue", "drop", "--lane", "m1", "--step", "1.2", *st]) == 1 and "--text" in capsys.readouterr().out, "a reason is owed"
    assert cli.main(["queue", "drop", "--lane", "m1", "--step", "1.2", "--text", "superseded by 1aebb9d0e", *st]) == 0
    assert [s["step"] for s in queue.load()[0]["steps"]] == ["1.1"]
    assert [r["detail"][:24] for r in journal.read() if r.get("state") == "dropped"] == ["superseded by 1aebb9d0e "]


def test_stop_kills_the_lanes_windows_by_id_once_its_run_is_gone_and_start_closes_a_same_named_window_by_id(state, monkeypatch):
    """#6496: a lost `builder run` left its Claude session alive in a window the loop could not reach, and a second start made a
    second window of the same name. stop ends every window named the lane (by id, as the jail user) when no run watches the feed;
    start closes a leftover one by id (the leftover-session rule) and goes on."""
    (state / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[jail]\nuser = "wu"\nworkroot = "' + str(state / "wr") + '"\n'
                                        '[models]\nproviders = ["claude-code"]\nbuilder = { provider = "claude-code", model = "sonnet" }\nreviewer = { provider = "claude-code", model = "opus" }\n')
    (state / "wr").mkdir(), (state / "feed").mkdir()
    calls, alive = [], [True]
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: calls.append(a) or ("@0\tm1\tclaude\n@1\tm1\tclaude\n@2\tother\tzsh\n" if a[0] == "list-windows" else ""))
    monkeypatch.setattr(queue, "run_alive", lambda j, feed: alive[0])
    monkeypatch.setattr(queue.work, "ensure_pinned", lambda root, brief, base: str(state))
    monkeypatch.setattr(queue.land_tool, "resolve_branch", lambda repo, branch: "d" * 40)
    procs = queue.real_procs(state)
    the_lane = {"id": "m1", "worktree": str(state / "wr" / "wt-m1"), "seq": 3, "feed": str(state / "feed")}
    procs.stop(the_lane)
    assert (state / "feed" / "stop").exists() and not [a for a in calls if a[0] == "kill-window"], "a live run ends its own pane on the marker"
    alive[0] = False
    procs.stop(the_lane)
    assert [a for a in calls if a[0] == "kill-window"] == [("kill-window", "-t", "@0"), ("kill-window", "-t", "@1")], "by id, never by the ambiguous name"
    calls.clear()
    monkeypatch.setattr(queue.work, "as_worker", lambda a, s: type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    monkeypatch.setattr(queue.subprocess, "Popen", lambda argv, **k: object())
    procs.start(the_lane, {"step": "1.1", "brief": str(state / "b1.1"), "issues": [7]})
    assert [a for a in calls if a[0] == "kill-window"] == [("kill-window", "-t", "@0"), ("kill-window", "-t", "@1")], "a leftover same-named window is closed by the rule, by id"
    assert [r["rule"] for r in journal.read() if r.get("state") == "window-closed"] == ["leftover-session"] * 2


def test_start_closes_a_window_of_its_own_name_itself_and_goes_on(state, monkeypatch):
    """Alert 540 (2026-11-11): a step could not start because an idle tmux window of its lane's name was still up, and a person had to
    run `queue stop` and retry. An idle window (its pane runs a shell) is closed by start itself, then the start goes on; a window whose
    pane runs a live session is closed too, by the leftover-session rule."""
    (state / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[jail]\nuser = "wu"\nworkroot = "' + str(state / "wr") + '"\n'
                                        '[models]\nproviders = ["claude-code"]\nbuilder = { provider = "claude-code", model = "sonnet" }\nreviewer = { provider = "claude-code", model = "opus" }\n')
    (state / "wr").mkdir()
    calls, windows = [], ["@0\tm1\tzsh\n@2\tother\tclaude\n"]
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: calls.append(a) or (windows[0] if a[0] == "list-windows" else ""))
    monkeypatch.setattr(queue, "run_alive", lambda j, feed: False)
    monkeypatch.setattr(queue.work, "ensure_pinned", lambda root, brief, base: str(state))
    monkeypatch.setattr(queue.land_tool, "resolve_branch", lambda repo, branch: "d" * 40)
    monkeypatch.setattr(queue.work, "as_worker", lambda a, s: type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    monkeypatch.setattr(queue.subprocess, "Popen", lambda argv, **k: object())
    procs = queue.real_procs(state)
    the_lane = {"id": "m1", "worktree": str(state / "wr" / "wt-m1"), "seq": 3}
    procs.start(the_lane, {"step": "1.1", "brief": str(state / "b1.1"), "issues": [7]})
    assert [a for a in calls if a[0] == "kill-window"] == [("kill-window", "-t", "@0")], "the idle window was closed; the start went on"
    assert [r["detail"] for r in journal.read() if r.get("state") == "window-closed"] == ["an idle tmux window named m1 (@0, zsh) was closed before the start"]
    windows[0] = "@1\tm1\tclaude\n"
    calls.clear()
    procs.start(the_lane, {"step": "1.1", "brief": str(state / "b1.1"), "issues": [7]})
    assert [a for a in calls if a[0] == "kill-window"] == [("kill-window", "-t", "@1")], "a window with a live session is closed by the leftover-session rule"
    assert [r["rule"] for r in journal.read() if r.get("state") == "window-closed" and r.get("rule")] == ["leftover-session"]


def test_a_crashed_daily_builds_verb_is_a_not_run_row_and_a_legible_alert_and_retry_reruns_it_now(state, monkeypatch):
    """#6502: alert 470 read the last 200 chars of a traceback. A verb that crashes (rc 2) is a `daily-builds` row `not-run` holding the
    traceback and an alert naming its last line; a red's alert carries the `: RED` lines only; both offer retry, which runs the builds
    at the next tick instead of tomorrow; a no-action alert may be parked from the page."""
    pin_daily_window(monkeypatch)  # #8592: the daily builds start only inside [loop].daily_hours
    fake = Fake()
    tb = "Traceback (most recent call last):\n  File \"check_tool.py\", line 1048, in x\n    raise RuntimeError(f\"{' '.join(args[-3:])} failed: {r['stderr_tail']}\")\nRuntimeError: xcodebuild failed: boom"
    fake.procs.daily_builds = lambda: (2, tb)
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    rows = [r for r in journal.read() if r["event"] == "daily-builds"]
    assert rows[-1]["state"] == "not-run" and "Traceback" in rows[-1]["detail"]
    a = [r for r in journal.read() if r["event"] == "alert"][-1]
    assert a["what"] == "the daily-builds verb failed: RuntimeError: xcodebuild failed: boom" and a["actions"] == ["retry"]
    ran = []
    fake.procs.daily_builds = lambda: (ran.append(1), (1, "ios-sim: RED LLVM Profile Error: Failed to write file default.profraw\ntests: GREEN\nsome noise"))[1]
    assert queue.answer(a["id"], "retry")[0] == 0 and not (journal.STATE / queue.DAILY).exists(), "retry: the day's marker is gone"
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert ran == [1]
    a = [r for r in journal.read() if r["event"] == "alert"][-1]
    assert a["what"] == "a daily build is red: ios-sim: RED LLVM Profile Error: Failed to write file default.profraw" and a["actions"] == ["retry"]
    page = (Path(console.__file__).parent / "console.html").read_text()
    assert 'action: "park"' in page.split("function Alerts")[1].split("function Resolved")[0], "a no-action alert can be parked from the page"


def test_a_retry_on_a_daily_builds_alert_runs_the_builds_outside_the_window_and_past_a_waiting_train(state, monkeypatch):
    """#6502 under #8592: retry bypasses [loop].daily_hours and the waiting-train check for one run; the one-shot file is spent by it."""
    monkeypatch.setattr(queue, "_now", lambda: time.mktime(time.localtime(time.time())[:3] + (15, 0, 0, 0, 0, -1)))
    fake = Fake()
    ran = []
    fake.procs.daily_builds = lambda: (ran.append(1), (1, "ios-sim: RED boom"))[1]
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert ran == [], "15:00 is outside the window: the builds do not start by themselves"
    alert_id = queue.alert("-", "daily-builds", "a daily build is red: ios-sim: RED boom", "x", ["retry"])
    queue.add("m1", "/w/m1", "1.1", str(state / "b1.1"), [])
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "train"
    queue.save(lanes)
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert ran == [], "a waiting train holds them without a retry"
    assert queue.answer(alert_id, "retry")[0] == 0
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert ran == [1], "retry: the builds run at the next tick, outside the window, past the train"
    assert not queue.daily_window.retry_file(journal.STATE / queue.DAILY).exists()


def test_a_queued_step_that_never_started_is_dropped_with_its_reason_and_a_sent_one_is_refused(state, capsys):
    """local.queue.drop-takes-a-queued-step (Step 2.12): a step queued by mistake no longer has to be parked first."""
    for n in ("1.1", "1.2"):
        queue.add("m1", "/w/m1", n, str(state / f"b{n}"), [])
    st = ["--state", str(journal.STATE)]
    assert cli.main(["queue", "drop", "--lane", "m1", "--step", "1.2", "--text", "queued by mistake", *st]) == 0
    assert [s["step"] for s in queue.load()[0]["steps"]] == ["1.1"]
    assert [r["detail"][:17] for r in journal.read() if r.get("state") == "dropped"] == ["queued by mistake"]
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "sent"
    queue.save(lanes)
    assert cli.main(["queue", "drop", "--lane", "m1", "--step", "1.1", "--text", "x", *st]) == 1 and "in flight" in capsys.readouterr().out


def test_add_refuses_a_repeated_brief_by_name_and_a_continuation_appends_the_landed_and_the_left(state, capsys):
    """local.queue.add-refuses-a-repeated-brief (Step 2.12): on 2026-11-21 five continuation steps of one lane were queued on one
    file and the worker, shown nothing new, said DONE with no commit."""
    st = ["--state", str(state / "s")]
    brief = state / "loose.txt"
    brief.write_text("Do the thing.\n")
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "a", "--brief", str(brief), *st]) == 0
    brief.write_text("Do the thing.")  # the same text, a newline less
    capsys.readouterr()
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "b", "--brief", str(brief), *st]) == 1
    out = capsys.readouterr().out
    assert "m7 a already has this brief" in out and "--continues a" in out
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "b", "--brief", str(brief), "--continues", "a", *st]) == 1
    assert "needs --left" in capsys.readouterr().out
    journal.append("queue", lane="m7", step="a", state="sent", detail="")
    journal.append("queue", lane="m7", step="a", state="landed", detail="landed abcdef123 (pushed)")
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "b", "--brief", str(brief), "--continues", "a",
                     "--left", "the second half: the tests", *st]) == 0
    kept = Path(next(s for s in queue.load()[-1]["steps"] if s["step"] == "b")["brief"]).read_text()
    assert kept.startswith("Do the thing.") and "## Continues a" in kept and "- a: abcdef123" in kept and kept.rstrip().endswith("the second half: the tests")
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "c", "--brief", str(state / "b1.2"), *st]) == 0, "another text is taken"


def test_add_refuses_a_step_id_that_exists_with_another_brief_and_keeps_its_kept_brief(state, capsys):
    """#8754: a second add of a step id the lane already has, with another brief, is refused; the kept brief is not overwritten."""
    st = ["--state", str(state / "s")]
    brief = state / "loose.txt"
    brief.write_text("Do the thing.\n")
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "a", "--brief", str(brief), *st]) == 0
    kept = Path(queue.load()[0]["steps"][0]["brief"])
    brief.write_text("Do another thing.\n")
    capsys.readouterr()
    assert cli.main(["queue", "add", "--lane", "m7", "--worktree", "/w", "--step", "a", "--brief", str(brief), *st]) == 1
    assert "REFUSED" in capsys.readouterr().out
    assert kept.read_text() == "Do the thing.\n" and [s["step"] for s in queue.load()[0]["steps"]] == ["a"]


def test_a_day_cap_park_the_raised_cap_clears_blocks_nothing_and_any_other_park_still_does():
    """2026-11-28 08:29: canvas-organize's session parked at the 300 cap at 07:53 while its step was in a train; the cap went to 800
    at 08:20, and the train's send-back then blocked it "parked (a cap or a provider refusal)"."""
    day = "2026-11-28"
    park = {"event": "watch", "task": "c", "ts": f"{day}T07:53:03", "what": "park: today's spend 300.79 USD reached the cap 300.00"}
    cost = [{"event": "cost", "task": "x", "ts": f"{day}T07:00:00", "usd": 300.79}]
    assert queue.day_cap_park_cleared(cost + [park], "c", 800.0, day), "the cap is 800 now: cleared"
    assert not queue.day_cap_park_cleared(cost + [park], "c", 300.0, day), "the cap still holds"
    assert queue.day_cap_park_cleared(cost + [park], "c", 300.0, "2026-11-29"), "a new day"
    refused = {**park, "what": "park: the provider refused for quota or credit"}
    assert not queue.day_cap_park_cleared(cost + [refused], "c", 800.0, day), "a provider refusal is still a person's call"
    assert not queue.day_cap_park_cleared(cost, "c", 800.0, day), "no park at all"


def test_workers_zero_starts_nothing_while_other_counts_keep_one_per_lane(tmp_path):
    """dev-workflows.queue.workers-zero-stops-starts: `[queue].workers = 0` is no start; any other count still gives every lane a slot."""
    for n, lanes, want in ((0, 3, 0), (1, 3, 3), (4, 2, 4)):
        (tmp_path / "harness.toml").write_text(f"[queue]\nworkers = {n}\n")
        assert queue.worker_slots(tmp_path, lanes) == want


def test_a_step_start_refused_by_newer_rules_stays_queued_never_blocked_with_one_follow_and_one_alert(state, monkeypatch):
    """2026-12-02: a start refused "unknown rules" blocked the step; it now waits queued, however many ticks the old code lives."""
    lane(state)
    fake = Fake()
    tries, follows = [], []
    fake.procs.start = lambda lane_, step: (tries.append(step["step"]), (_ for _ in ()).throw(ValueError("harness.toml [check].auto: unknown rules ['x'] (known: [])")))[1]
    monkeypatch.setattr(queue, "_follow_now", lambda root: follows.append(1) or "")
    monkeypatch.setattr(queue, "DRAIN", [False])
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)  # no follow helped: tried again, no row
    monkeypatch.setattr(queue, "DRAIN", [True])  # a follow moved the code: the re-exec is coming
    for _ in range(3):
        queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert len(tries) == 2 and steps()["1.1"]["state"] == "queued", "with DRAIN set, later ticks never call start"
    assert len(follows) == 1 and len([r for r in journal.read() if r["event"] == "alert"]) == 1
    assert len([r for r in journal.read() if r["event"] == "queue" and r.get("step") == "1.1" and r.get("state") == "queued" and "rules newer" in r.get("detail", "")]) == 1



def test_a_landed_burn_steps_issues_never_reach_the_old_reconcile_closer(state):
    """dev-workflows.tool.burn: the verdicts settle a burn batch; the CLOSE/KEEP reconcile would close or comment on an owner issue."""
    queue.add("burn-m1", "/w/m1", "burn-1", str(state / "b1.1"), [7, 8])
    fake = Fake()
    seen = []
    fake.procs.reconcile = lambda the_lane, step, head: (seen.append(step["step"]), [])[1]
    assert run(fake) == 0
    assert steps()["burn-1"]["state"] == "landed" and seen == []
    queue.add("m2", "/w/m2", "1.1", str(state / "b1.1"), [7])
    assert run(fake) == 0 and seen == ["1.1"], "a non-burn lane still reconciles"


def test_a_lane_whose_feed_folder_is_gone_is_stopped_and_its_queued_step_starts_a_fresh_session(state, monkeypatch):
    """2026-12-06: a lane kept the feed path of an old session whose folder was gone; stop raised FileNotFoundError every tick."""
    (state / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n'
                                        '[models]\nproviders = ["claude-code"]\nbuilder = { provider = "claude-code", model = "sonnet" }\nreviewer = { provider = "claude-code", model = "opus" }\n')
    monkeypatch.setattr(queue, "run_alive", lambda j, feed: False)
    real_stop = queue.real_procs(state).stop
    gone = state / "inbox-old"
    lane(state)
    queue.save([{**x, "feed": str(gone)} for x in queue.load()])  # the old session's feed path, its folder never made
    fake = Fake()
    fake.procs.stop = lambda lane_: (fake.stops.append(lane_["id"]), real_stop(lane_))[1]
    handles = {}
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert fake.stops == ["m1"] and not gone.exists() and queue.load()[0]["feed"] == ""
    assert [r["detail"] for r in journal.read() if r.get("state") == "stop"] == [f"the feed folder {gone} is gone: the session is treated as stopped"]
    assert not [r for r in journal.read() if r["event"] == "lane-error"]
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert fake.starts == [("m1", "1.1", 1)], "a fresh session starts for the queued step"


def test_a_redelivered_brief_is_named_by_a_path_in_the_lanes_inbox_that_the_worker_can_read(tmp_path):
    """#8105: the send-back text lived only in the builder's state dir; the jailed worker got permission denied and parked the step."""
    from fichero_builder import jail
    state, inbox = tmp_path / "state", tmp_path / "inbox"
    state.mkdir(), inbox.mkdir()
    fix = state / "sendback-9.txt"
    fix.write_text("brief\n\nSent back by the manager: fix it\n")
    fix.chmod(0o600)
    got = Path(jail.readable_copy(str(inbox), str(fix)))
    assert got.parent == inbox and not str(got).startswith(str(state)), "only the inbox is named"
    assert got.read_text() == fix.read_text() and got.stat().st_mode & 0o044 == 0o044, "world-readable, like brief.txt and msg-N.txt"
    assert jail.readable_copy("", str(fix)) == str(fix), "a lane with no inbox is not jailed: its own path"


def test_redeliver_text_names_the_inbox_copy_of_a_sendback_never_the_state_path(tmp_path):
    """#8105: the message redeliver sends names the lane inbox's ref- copy of the send-back, not the builder-state file."""
    state, feed = tmp_path / "state", tmp_path / "feed"
    state.mkdir(), feed.mkdir()
    brief, fix = state / "brief.txt", state / "sendback-3.txt"
    brief.write_text("brief\n")
    fix.write_text("brief\n\nSent back: fix it\n")
    from fichero_builder import jail
    text = jail.redelivery_text(str(feed), queue.brief_of({"brief": str(brief), "resume_brief": str(fix)}))
    assert str(feed / "ref-sendback-3.txt") in text and str(state) not in text
    assert (feed / "ref-sendback-3.txt").read_text() == fix.read_text()


def test_close_alerts_and_dismiss_all_skip_an_alert_row_without_an_id(state):
    """#8147: an old id-less alert row must not raise KeyError in the readers that collect alert ids."""
    journal.path().parent.mkdir(parents=True, exist_ok=True)
    with journal.path().open("a") as f:
        f.write('{"event": "alert", "ts": "2026-11-15T00:00:00", "lane": "x", "step": "1.1", "what": "old"}\n')
    journal.append("alert", id="a-1", lane="x", step="1.1", what="boom")
    assert queue.close_alerts("x", "1.1", "new head") == ["a-1"]
    journal.append("alert", id="a-2", lane="y", step="1.1", what="other")
    assert queue.answer("all", "dismiss")[0] == 0


def test_manager_withdraws_waiting_head_atomically(state, capsys, monkeypatch):
    """local.queue.waiting-step-can-go-back: a train step that has not boarded is sent back or parked from the CLI with its reason; the
    change and its row are one locked save; a boarded step is refused."""
    for n in ("1.1", "1.2", "1.3"):
        queue.add("m1", "/w/m1", n, str(state / f"b{n}"), [])
    lanes = queue.load()
    for s in lanes[0]["steps"]:
        s.update(state="train", head="abc123", train_since=1.0, train_wait_land="t0")
    lanes[0]["steps"][2]["train_id"] = "train-1"  # boarded
    monkeypatch.setattr(queue, "RESUME", {"train-1": {}})  # #8607: a train that is running (an ended one decides nothing)
    queue.save(lanes)
    st = ["--state", str(journal.STATE)]
    assert cli.main(["queue", "send-back", "--lane", "m1", "--step", "1.1", *st]) == 1 and "needs --text" in capsys.readouterr().out
    assert cli.main(["queue", "send-back", "--lane", "m1", "--step", "1.1", "--text", "the test target does not compile", *st]) == 0
    s1 = queue.load()[0]["steps"][0]
    assert s1["state"] == "train" and s1["train_back"]["kind"] == "red" and "does not compile" in s1["train_back"]["findings"]
    assert "train_wait_land" not in s1 and "train_since" not in s1
    assert cli.main(["queue", "park", "--lane", "m1", "--step", "1.2", "--text", "waits for the runner", *st]) == 0
    s2 = next(s for s in queue.load()[0]["steps"] if s["step"] == "1.2")
    assert s2["state"] == "parked" and "waits for the runner" in s2["why"] and not any(k.startswith("train_") for k in s2)
    for action in ("send-back", "park"):
        assert cli.main(["queue", action, "--lane", "m1", "--step", "1.3", "--text", "x", *st]) == 1 and "boarded" in capsys.readouterr().out
    rows = [r for r in journal.read() if r.get("state") in ("train-withdrawn", "parked") and r.get("step") in ("1.1", "1.2")]
    assert len(rows) == 2
    # a save that fails leaves no row and no change
    queue.save([{**queue.load()[0], "steps": [{**s, "state": "train", "train_id": None, "head": "h"} if s["step"] == "1.1" else s
                                              for s in queue.load()[0]["steps"]]}])
    before, n_rows = queue.load(), len(journal.read())
    with monkeypatch.context() as m, pytest.raises(OSError):
        m.setattr(queue, "save", lambda *_a, **_k: (_ for _ in ()).throw(OSError("disk")))
        queue.reorder("m1", "1.1", "send-back", why="again")
    assert queue.load() == before and len(journal.read()) == n_rows


def test_a_ticked_cluster_with_a_long_thread_keeps_the_older_comments_in_a_file_beside_the_brief_and_cites_it_relative_to_the_worktree(state, monkeypatch):
    """#8216: the brief never names a path in the builder's home: the jailed worker reads `.builder-brief-comments/…` in its worktree."""
    from fichero_builder import brief_tool, land_tool
    (state / "harness.toml").write_text(state.joinpath("harness.toml").read_text() + f'[jail]\nworkroot = "{state / "wr"}"\n')
    comments = [{"body": f"note {i}", "createdAt": f"2026-12-0{i}", "authorAssociation": "OWNER", "author": {"login": "m"}} for i in range(1, 6)]
    monkeypatch.setattr(brief_tool, "fetch_issue", lambda n, gh="gh": {"number": n, "title": "t", "body": "Test: fichero-builder/tests/test_a.py::test_b", "authorAssociation": "OWNER", "comments": comments})
    monkeypatch.setattr(land_tool, "resolve_branch", lambda repo, b: "abc")
    rc, out = queue.lane_from_issues(state, "ux", [11])
    assert rc == 0, out
    (ln,) = [x for x in queue.load() if x["id"] == "ux"]
    brief = Path(ln["steps"][0]["brief"])
    text = brief.read_text()
    assert f"{brief_tool.REFS_DIR}/issue-11-comments.md in the worktree" in text and str(journal.STATE) not in text
    assert "note 1" in (brief.parent / brief_tool.REFS_DIR / "issue-11-comments.md").read_text() and "note 5\n" in text


def _wd_world(state, monkeypatch, tick_ago, restarts_ago=(), started_ago=5000, live=True):
    import json
    import types

    def row(ago, st):
        journal.append("loop", state=st)
        rows = journal.read()
        rows[-1]["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(1_000_000 - ago))
        journal.path().write_text("".join(json.dumps(r) + "\n" for r in rows))
    journal.STATE.mkdir(parents=True, exist_ok=True)
    for a in restarts_ago:
        row(a, "restarted-by-watchdog")
    if tick_ago is not None:
        row(tick_ago, "tick")
    (journal.STATE / "loop.pid").write_text("999999\n")
    os.utime(journal.STATE / "loop.pid", (1_000_000 - started_ago,) * 2)
    monkeypatch.setattr(queue, "other_loop", lambda: 999999 if live else 0)
    ev = types.SimpleNamespace(starts=[], pushes=[], dumps=[])
    monkeypatch.setattr(queue, "restart_loop", lambda root, t: ev.starts.append(root) or 777)
    return ev, dict(now=1_000_000.0, push=ev.pushes.append, dump=lambda pid, to: ev.dumps.append(pid))


def test_the_watchdog_restarts_a_loop_with_no_tick_for_10_min_once_with_one_row_and_one_push_and_9_min_does_nothing(state, monkeypatch):
    ev, kw = _wd_world(state, monkeypatch, 660)
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "restarted"
    assert ev.starts == ["/r"] and len(ev.pushes) == 1 and ev.dumps == [999999]
    assert [r["state"] for r in journal.read()].count("restarted-by-watchdog") == 1
    ev2, kw2 = _wd_world(state, monkeypatch, 540)
    assert watchdog.watchdog_restart("/r", 30.0, **kw2) == "ok" and not ev2.starts and not ev2.pushes


def test_a_fourth_watchdog_restart_in_the_hour_pages_once_and_restarts_nothing(state, monkeypatch):
    ev, kw = _wd_world(state, monkeypatch, 700, restarts_ago=(3000, 2000, 1000))
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "gave-up" and not ev.starts and len(ev.pushes) == 1
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "gave-up-quiet" and len(ev.pushes) == 1


def test_a_page_that_cannot_be_sent_is_not_marked_sent_and_is_tried_again(state, monkeypatch):
    ev, kw = _wd_world(state, monkeypatch, 700, restarts_ago=(3000, 2000, 1000))

    def broken(msg):
        raise RuntimeError("FICHERO_NIGHTLY_TEXT_TO names nobody to text")
    assert watchdog.watchdog_restart("/r", 30.0, **{**kw, "push": broken}) == "page-failed"
    assert not any(r.get("state") == "watchdog-gave-up" for r in journal.read())
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "gave-up" and len(ev.pushes) == 1


def test_the_heartbeat_agent_restarts_a_silent_loop_and_runs_at_load(state):
    import plistlib
    paths = queue.launch_agents(state, state / "la", state=state / "s", tick_s=30, branch="main")
    hb = plistlib.loads(paths[1].read_bytes())
    assert hb["RunAtLoad"] is True and hb["ProgramArguments"][hb["ProgramArguments"].index("--restart") + 1] == str(state)


def test_a_pid_a_reboot_left_behind_is_no_loop_and_is_never_dumped_killed_or_paged(state, monkeypatch):
    ev, kw = _wd_world(state, monkeypatch, 5000, live=False)
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "no-loop" and not ev.starts and not ev.dumps and not ev.pushes


def test_a_loop_that_started_a_minute_ago_is_not_restarted_for_the_tick_of_before_the_reboot(state, monkeypatch):
    ev, kw = _wd_world(state, monkeypatch, 5000, started_ago=60)
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "ok" and not ev.starts and not ev.pushes


def test_only_the_newest_ten_stack_dumps_are_kept(state, monkeypatch):
    ev, kw = _wd_world(state, monkeypatch, 700)
    for i in range(12):
        f = journal.STATE / f"loop-stacks-{i}-1.txt"
        f.write_text("x")
        os.utime(f, (1000 + i, 1000 + i))
    kw["dump"] = lambda pid, to: to.write_text("stacks")
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "restarted"
    assert len(list(journal.STATE.glob("loop-stacks-*.txt"))) == 10
