"""dev-workflows.rollout.dry-run: the loop runs against fakes; a cap parks and stops the worker, a gone worker ends with a cost row."""
from __future__ import annotations

import time
import json
import os
import sys
import types

from pathlib import Path

import pytest

from fichero_builder import journal, run

TOML = '[spend]\nsession_usd = 1\nday_usd = 5\nwindow = 1000\nprices = { sonnet = [3, 15] }\n'
HEALTHY = {"started": True, "idle": False, "context": 100, "tokens": 1000, "cost_usd": 0.0, "turns": 1, "rate_limited": False, "error": "", "transient": False}


class Fake:
    def __init__(self, states, heads=("aaaa111", "bbbb222")):
        self.states, self.alive_now, self.stopped, self.t = list(states), True, [], 0.0
        self.heads = list(heads)  # the first is the base; the branch moves once a state has moved=True
        self.procs = run.Procs(start=self.start, alive=lambda p: self.alive_now, stop=self.stop, read=self.read,
                               sleep=lambda s: None, now=lambda: self.t, head=lambda: self.heads[0])

    def start(self, root, worktree, brief, name, model, tmux_session):
        self.started = (str(worktree), str(brief), name, model)
        self.alive_now = True  # a successor is alive again
        return "%9"

    def read(self):
        self.t += 30
        if not self.states:
            self.alive_now = False
            return None
        s = self.states.pop(0)
        if s != "gone" and s.get("moved") and len(self.heads) > 1:
            self.heads.pop(0)
        return None if s == "gone" else s

    def stop(self, pane):
        self.stopped.append(pane)
        self.alive_now = False


@pytest.fixture
def root(tmp_path, monkeypatch):
    (tmp_path / "harness.toml").write_text(TOML)
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setenv("FICHERO_HARNESS_REG", str(tmp_path / "reg"))
    return tmp_path


def test_run_registers_the_worker_for_the_in_session_hook_with_the_successor_left_to_the_watcher(root):
    import json

    fake = Fake([HEALTHY])
    run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None)
    reg = json.loads((root / "reg" / "w.json").read_text())
    assert reg == {"worktree": str(root / "wt"), "handoff": str(root / "wt" / "HANDOFF.md"), "model": "sonnet", "window": 1000, "handoff_tokens": 850,
                   "session": "harness", "successor": "watcher"}


def test_a_missing_price_refuses_before_anything_starts(root):
    fake = Fake([HEALTHY])
    said = []
    assert run.run(root, root / "wt", root / "b.txt", name="w", model="gpt-9", procs=fake.procs, out=said.append) == "refused"
    assert not hasattr(fake, "started") and "unknown price" in said[0] and journal.read() == []


def test_a_healthy_worker_that_ends_leaves_one_worker_row_and_one_cost_row(root):
    fake = Fake([HEALTHY, {**HEALTHY, "turns": 2, "tokens": 2000, "fresh": 2000}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "gone"
    assert fake.started == (str(root / "wt"), str(root / "b.txt"), "w", "sonnet") and fake.stopped == []
    events = [e["event"] for e in journal.read()]
    assert events == ["worker", "cost"]
    cost = journal.read()[-1]
    assert cost["usd"] == round(2000 * 3 / 1e6, 4) and cost["turns"] == 2 and cost["end"] == "gone"


def test_session_spend_alone_neither_hands_off_nor_stops_the_worker(root):
    """Owner ruling B2 (2026-11-21): the dollar session cap is gone; only the day cap and the context limit end a session."""
    fake = Fake([HEALTHY, {**HEALTHY, "cost_usd": 1.0}, HEALTHY])
    told = []
    fake.procs.tell = lambda pane, words: told.append(words)
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "gone"
    assert fake.stopped == [] and told == []
    assert [e["what"] for e in journal.read() if e["event"] == "watch"] == []


def test_yesterdays_spend_does_not_count_but_todays_does(root):
    journal.append("cost", task="old", usd=4.5)  # today, by its own ts
    fake = Fake([{**HEALTHY, "cost_usd": 0.6}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "parked"
    assert any("today's spend 5.10" in e.get("what", "") for e in journal.read())


def test_a_silent_worker_alerts_once_and_is_not_stopped(root):
    fake = Fake([HEALTHY] * 100)  # the same state 100 ticks of 30 s: silent for 3000 s
    said = []
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=said.append) == "gone"
    alerts = [e for e in journal.read() if e["event"] == "watch" and e["what"].startswith("alert")]
    assert len(alerts) == 1 and fake.stopped == []


def test_a_handoff_decision_is_recorded_not_acted_on(root):
    fake = Fake([{**HEALTHY, "context": 900}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "gone"
    assert [e["what"] for e in journal.read() if e["event"] == "watch"] == ["handoff: context 900 of 1000"]


def test_session_dir_is_the_claude_code_slug(tmp_path):
    assert run.session_dir("/Users/w", "/Users/Shared/x/wt-a").as_posix() == "/Users/w/.claude/projects/-Users-Shared-x-wt-a"


def test_an_idle_worker_whose_last_words_carry_the_done_line_is_ended(root):
    fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "All three landed.\nDONE bbbb222"}, HEALTHY])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    assert fake.stopped == ["%9"] and journal.read()[-1]["end"] == "done"


def test_a_done_line_with_no_commit_or_another_sha_is_a_false_done_not_an_end(root):
    said = []
    # the first live run: the worker wrote "No `DONE` line, since nothing was committed" and the old word match ended the run
    fake = Fake([{**HEALTHY, "idle": True, "last_text": "No `DONE` line, since nothing was committed."},
                 {**HEALTHY, "idle": True, "last_text": "DONE aaaa111"},            # the base sha: the branch never moved
                 {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE 0000fff"}])  # moved, but names another sha
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=said.append) == "gone"
    assert fake.stopped == []
    assert [e["what"][:10] for e in journal.read() if e["event"] == "watch"] == ["false done"]


def test_an_idle_worker_without_the_done_line_is_left_alone(root):
    fake = Fake([{**HEALTHY, "idle": True, "last_text": "hello"}, {**HEALTHY, "idle": True, "last_text": "hello"}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "gone"
    assert fake.stopped == []


def test_handoff_ready_ends_the_worker_and_starts_a_successor_with_the_handoff_brief(root):
    (root / "wt").mkdir()
    fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "context": 900, "tokens": 900, "fresh": 900, "last_text": "Committed.\nHANDOFF READY"},
                 HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}])
    starts = []
    real_start = fake.start
    fake.procs.start = lambda *a: starts.append(a) or real_start(*a)
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    assert fake.stopped == ["%9", "%9"] and len(starts) == 2
    brief = (root / "wt" / ".builder-brief-w-2.txt").read_text()
    assert "generation 2" in brief and str(root / "wt" / "HANDOFF.md") in brief and "HANDOFF READY" in brief
    rows = journal.read()
    assert [(e["event"], e.get("generation"), e.get("end")) for e in rows if e["event"] in ("worker", "cost")] == [
        ("worker", 1, None), ("cost", 1, "handoff"), ("worker", 2, None), ("cost", 2, "done")]


def test_the_generation_cap_parks_instead_of_starting_another(root):
    (root / "wt").mkdir()
    ready = {**HEALTHY, "idle": True, "last_text": "HANDOFF READY"}
    fake = Fake([ready, {**ready, "turns": 2, "tokens": 500}, ready])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, max_generations=2) == "parked"
    assert [e["what"] for e in journal.read() if e["event"] == "watch"][-1] == "park: 2 generations, the cap"


def test_the_cli_refuses_without_a_cap_and_points_the_journal_at_the_state_dir(tmp_path, monkeypatch, capsys):
    """`python -m fichero_builder run --state DIR` writes nothing to the default state dir; a missing cap refuses before any start."""
    from fichero_builder import __main__ as cli

    (tmp_path / "harness.toml").write_text("[check]\n")
    monkeypatch.setattr(run, "real_procs", lambda home, wt, root=None, pinned=None: run.Procs(start=lambda *a: "%1", alive=lambda p: True, stop=lambda p: None, read=lambda: None))
    rc = cli.main(["run", "--worktree", str(tmp_path / "wt"), "--brief", str(tmp_path / "b.txt"), "--root", str(tmp_path),
                   "--state", str(tmp_path / "state"), "--model", "sonnet"])  # no [models] here: the model is named
    assert rc == 1 and "no cap, no start" in capsys.readouterr().out
    assert journal.STATE == tmp_path / "state"


def test_the_check_verb_runs_the_ladder_and_exits_on_its_verdict(monkeypatch, capsys, tmp_path):
    from fichero_builder import __main__ as cli, check_tool

    calls = []
    monkeypatch.setattr(cli, "resolve", lambda repo, rev: rev)  # no git here: the head is taken as given
    monkeypatch.setattr(check_tool, "run_ladder", lambda *a, **k: calls.append(a) or {"ok": False, "rungs": []})
    assert cli.main(["check", "--repo", "/r", "abc", "def", "--pinned", "/p", "--id", "x.y", "--state", str(tmp_path / "state")]) == 1
    assert calls == [("/r", "abc", "def", "/p", ["x.y"])] and '"ok": false' in capsys.readouterr().out
    monkeypatch.setattr(check_tool, "run_ladder", lambda *a, **k: {"ok": True})
    assert cli.main(["check", "--repo", "/r", "abc", "def", "--pinned", "/p", "--state", str(tmp_path / "state")]) == 0


def test_the_land_verb_runs_the_gate_and_a_bad_rules_file_refuses_before_anything(tmp_path, capsys):
    from fichero_builder import __main__ as cli

    pinned = tmp_path / "pinned"
    pinned.mkdir()
    (pinned / "harness.toml").write_text("[breif]\nrules = 1\n")  # a misspelt table: rules_problems refuses
    rc = cli.main(["land", "--repo", str(tmp_path), "HEAD", "--pinned", str(pinned), "--verdicts", str(tmp_path / "v"), "--log", str(tmp_path / "log")])
    err = capsys.readouterr().err
    assert rc == 1 and "REFUSED (rules file)" in err and "breif" in err
    assert "rules" in (tmp_path / "log").read_text()


def test_the_check_row_records_whether_it_was_a_maintainer_batch_and_checked_is_unchanged(monkeypatch, tmp_path):
    from fichero_builder import __main__ as cli, check_tool, journal, land_tool

    monkeypatch.setattr(cli, "resolve", lambda repo, rev: rev)
    monkeypatch.setattr(check_tool, "run_ladder", lambda *a, **k: {"ok": True})
    argv = ["check", "--repo", "/r", "abc", "def", "--pinned", "/p", "--state", str(tmp_path / "state")]
    assert cli.main(argv) == 0 and cli.main([*argv, "--maintainer"]) == 0
    rows = [r for r in journal.read() if r["event"] == "check"]
    assert [r["maintainer"] for r in rows] == [False, True]
    assert land_tool.green_row(rows, "def", "abc")["maintainer"] is True


def test_an_idle_worker_whose_branch_moved_but_said_no_done_is_nudged_once_then_ended_done_unsaid(root):
    """Defect 2 (2026-11-01: two workers idled 30+ min with commits and no DONE line): idle with HEAD moved and no DONE
    line for two ticks -> one nudge naming the exact line; still idle two ticks later -> end `done-unsaid` (a cost row,
    exit 0 at the verb). A worker whose branch never moved is still left alone."""
    told = []
    idle_moved = {**HEALTHY, "idle": True, "moved": True, "last_text": "Committed, all green."}
    fake = Fake([HEALTHY, idle_moved, idle_moved, idle_moved, idle_moved, HEALTHY])
    fake.procs.tell = lambda pane, words: told.append((pane, words))
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done-unsaid"
    assert told == [("%9", "Your branch has commits and your turn ended without the DONE line: end your turn with the exact line DONE bbbb222")]
    assert fake.stopped == ["%9"]
    rows = journal.read()
    assert [r["what"].split(":")[0] for r in rows if r["event"] == "watch"] == ["nudge", "done-unsaid"] and rows[-1]["end"] == "done-unsaid"


def test_a_hand_brief_without_the_done_instruction_gets_it_added_in_the_copy_the_worker_is_started_on(root):
    (root / "wt").mkdir()
    (root / "b.txt").write_text("Fix #1 in this worktree.\n")
    fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    started = Path(fake.started[1])
    assert started == root / "wt" / ".builder-brief-w-1.txt" and started.read_text().startswith("Fix #1 in this worktree.\n")
    assert "end your turn with the exact line DONE <short sha of the branch head>" in started.read_text()
    (root / "b.txt").write_text("Fix #1. When done print on its own line: DONE <short sha of the branch head>.\n")
    fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    assert Path(fake.started[1]) == root / "b.txt", "a brief that carries the instruction is started as it is"


def test_the_real_procs_tell_types_the_words_then_enter_as_two_tmux_calls(tmp_path, monkeypatch):
    """Defect in the first nudge: the Claude kind's Procs had no tell, so the nudge reached nobody. A bare send-keys with the
    Enter in one call loses the Enter, so the words go literally (-l) and the Enter is its own call."""
    calls = []
    monkeypatch.setattr(run.subprocess, "run", lambda argv, **k: calls.append(argv))
    monkeypatch.setattr(run.time, "sleep", lambda s: None)
    run.real_procs(tmp_path, tmp_path / "wt").tell("%3", "end with DONE abc")
    sends = [c for c in calls if c[1] == "send-keys"]
    assert sends == [["tmux", "send-keys", "-t", "%3", "-l", "end with DONE abc"], ["tmux", "send-keys", "-t", "%3", "Enter"]]


def test_tell_presses_enter_again_while_the_words_still_sit_unsent_in_the_input_line(tmp_path, monkeypatch):
    """#6589 2026-11-19: a long message is taken as a paste and the first Enter is swallowed; briefs sat unsent for hours.
    While the words are still in the ❯ line the Enter is sent again; once the line is clear it stops."""
    calls, boxes = [], iter(["  ❯ Read /x/msg-9.txt and do what it says", "  ❯ "])

    def fake(argv, **k):
        calls.append(argv)
        return types.SimpleNamespace(stdout=next(boxes) if argv[1] == "capture-pane" else "")
    monkeypatch.setattr(run.subprocess, "run", fake)
    monkeypatch.setattr(run.time, "sleep", lambda s: None)
    run.real_procs(tmp_path, tmp_path / "wt").tell("%3", "Read /x/msg-9.txt and do what it says")
    assert [c[-1] for c in calls if c[1] == "send-keys"][1:] == ["Enter", "Enter"], "one Enter, then one more while unsent"


def test_a_done_line_naming_the_wrong_sha_on_a_moved_branch_is_nudged_and_ended_too(root):
    """The same idle-forever defect: the branch moved, the DONE line names another sha, nothing else would end the run."""
    told = []
    wrong = {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE 0000fff"}
    fake = Fake([HEALTHY, wrong, wrong, wrong, wrong, HEALTHY])
    fake.procs.tell = lambda pane, words: told.append(words)
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done-unsaid"
    assert len(told) == 1 and told[0].endswith("DONE bbbb222")


def test_feed_mode_keeps_the_session_and_types_the_next_brief_into_the_same_pane(root):
    """Owner ruling (the queue): after DONE the worker stays open; a `step` row says so; msg-<seq+1>.txt in the feed folder
    goes into the SAME pane, one start only; the old idle DONE text is not read as the next step's end; `stop` ends it."""
    feed = root / "inbox"
    feed.mkdir()
    done1 = {**HEALTHY, "idle": True, "moved": True, "turns": 2, "last_text": "DONE bbbb222"}
    stale = {**done1, "moved": False}
    done2 = {**HEALTHY, "idle": True, "moved": True, "turns": 3, "last_text": "DONE cccc333"}
    fake = Fake([HEALTHY, done1, stale, stale, done2, stale], heads=("aaaa111", "bbbb222", "cccc333"))
    told, starts, reads = [], [], []
    real_read, real_start = fake.read, fake.start
    fake.procs.tell = lambda pane, words: told.append((pane, words))
    fake.procs.start = lambda *a: starts.append(a) or real_start(*a)

    def read():
        reads.append(1)
        if len(reads) == 3:  # the owner has checked and landed the first step
            (feed / "msg-1.txt").write_text("the next step")
        if len(reads) == 6:
            (feed / "stop").write_text("")
        return real_read()
    fake.procs.read = read
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed) == "lane-done"
    assert len(starts) == 1 and fake.stopped == ["%9"], "one session from first brief to stop"
    assert told == [("%9", f"Read {feed / 'msg-1.txt'} and do what it says; end your turn with the DONE line it names.")]
    rows = [(r["seq"], r["sha"], r["moved"]) for r in journal.read() if r["event"] == "step"]
    assert rows == [(0, "bbbb222", True), (1, "cccc333", True)], "one row per step; the stale DONE gave none"
    assert not [r for r in journal.read() if r["event"] == "watch" and r["what"].startswith("false done")]


def test_feed_mode_a_done_with_no_new_commit_is_a_step_row_saying_so(root):
    """A fix brief answered with no commit must not hang the lane: the owner reads moved=False."""
    feed = root / "inbox"
    feed.mkdir()
    fake = Fake([{**HEALTHY, "idle": True, "turns": 2, "last_text": "DONE aaaa111"}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed, seq=4) == "gone"
    assert [(r["seq"], r["moved"]) for r in journal.read() if r["event"] == "step"] == [(4, False)]


def test_a_worker_that_answers_the_nudge_without_the_line_still_ends(root):
    """One nudge only: a reply with no DONE line between the idle ticks must not reset it into a nudge loop."""
    told = []
    idle = {**HEALTHY, "idle": True, "moved": True, "last_text": "Committed."}
    busy = {**HEALTHY, "moved": False}
    fake = Fake([idle, idle, busy, idle, idle, HEALTHY])
    fake.procs.tell = lambda pane, words: told.append(words)
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done-unsaid"
    assert len(told) == 1


def test_the_brief_copy_is_ignored_so_a_worker_cannot_commit_it():
    import os

    root = Path(run.__file__).resolve().parents[2]
    assert ".builder-brief-*" in (root / ".gitignore").read_text().splitlines(), os.fspath(root)


def test_a_run_records_what_it_read_before_its_first_commit(root):
    """The reading metric: turns and tokens at the first tick the worktree's HEAD has moved: a `reading` row once, and on the cost row."""
    fake = Fake([{**HEALTHY, "turns": 3, "tokens": 50}, {**HEALTHY, "turns": 9, "tokens": 400, "moved": True}, {**HEALTHY, "turns": 12, "tokens": 900},
                 {**HEALTHY, "turns": 12, "tokens": 900, "idle": True, "last_text": "DONE bbbb222"}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    rows = journal.read()
    reading = [r for r in rows if r["event"] == "reading"]
    assert [(r["task"], r["turns_before_first_commit"], r["tokens_before_first_commit"]) for r in reading] == [("w", 9, 400)]
    cost = rows[-1]
    assert cost["event"] == "cost" and cost["turns_before_first_commit"] == 9 and cost["tokens_before_first_commit"] == 400


def test_a_run_with_no_commit_has_no_reading_figure(root):
    fake = Fake([{**HEALTHY, "turns": 3, "tokens": 5000}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "gone"
    assert journal.read()[-1]["turns_before_first_commit"] is None and not [r for r in journal.read() if r["event"] == "reading"]


def _feed_run(root, states, heads, at_read, **extra):
    """A feed run where `at_read[n]` is called on the n-th read; returns (told, redelivered, step rows)."""
    feed = root / "inbox"
    feed.mkdir(exist_ok=True)
    fake = Fake(states, heads=heads)
    told, again, reads = [], [], []
    real_read = fake.read
    fake.procs.tell = lambda pane, words: told.append(words)
    fake.procs.redeliver = lambda pane, words: again.append(words)

    def read():
        reads.append(1)
        if (f := at_read.get(len(reads))):
            f(feed)
        return real_read()
    fake.procs.read = read
    run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed, **extra)
    return told, again, [(r["seq"], r["sha"], r["moved"]) for r in journal.read() if r["event"] == "step"]


def test_an_old_done_on_screen_never_marks_a_new_step_done_before_its_message_is_delivered(root):
    """#6589 2026-11-20: a DONE counts only if printed after this step's message was delivered. Step 2's message was sent but no
    prompt arrived (turns moved on by tool turns of the old work); the old `DONE bbbb222` text is still the last text."""
    done1 = {**HEALTHY, "idle": True, "moved": True, "turns": 2, "prompts": 1, "last_text": "DONE bbbb222"}
    other_turn = {**done1, "moved": False, "turns": 3}  # an assistant turn, no new prompt: the message sits in the input box
    states = [HEALTHY, done1, done1, other_turn, other_turn, other_turn, {**HEALTHY, "idle": True, "turns": 3, "prompts": 1, "last_text": "DONE bbbb222"}]
    told, again, rows = _feed_run(root, states, ("aaaa111", "bbbb222"),
                                  {3: lambda feed: (feed / "msg-1.txt").write_text("next"), 7: lambda feed: (feed / "stop").write_text("")})
    assert rows == [(0, "bbbb222", True)], "the old DONE gave no second step row"


def test_a_message_that_started_no_turn_within_sixty_seconds_is_delivered_again(root):
    done1 = {**HEALTHY, "idle": True, "moved": True, "turns": 2, "prompts": 1, "last_text": "DONE bbbb222"}
    quiet = {**done1, "moved": False}
    states = [HEALTHY, done1, quiet, quiet, quiet, quiet, quiet]
    told, again, rows = _feed_run(root, states, ("aaaa111", "bbbb222"),
                                  {3: lambda feed: (feed / "msg-1.txt").write_text("next"), 8: lambda feed: (feed / "stop").write_text("")})
    assert len(told) == 1 and len(again) >= 1 and again[0] == told[0], (told, again)
    assert [r for r in journal.read() if r["event"] == "watch" and r["what"].startswith("redeliver")]


def test_a_delivered_message_is_not_delivered_again(root, monkeypatch):
    done1 = {**HEALTHY, "idle": True, "moved": True, "turns": 2, "prompts": 1, "last_text": "DONE bbbb222"}
    working = {**HEALTHY, "idle": False, "turns": 3, "prompts": 2, "last_text": "working"}
    states = [HEALTHY, done1, done1, working, working, working, working, working]
    seen = []
    real_live = run._live

    def live(name, usd, progress=None):
        if usd is not None:
            seen.append(progress)
        return real_live(name, usd, progress)

    monkeypatch.setattr(run, "_live", live)
    told, again, rows = _feed_run(root, states, ("aaaa111", "bbbb222"),
                                  {3: lambda feed: (feed / "msg-1.txt").write_text("next"), 9: lambda feed: (feed / "stop").write_text("")})
    assert len(told) == 1 and again == []
    watch = [r for r in journal.read() if r["event"] == "watch"]
    sent = next(r for r in watch if r["what"].startswith("sent: message"))
    assert sent["message"] == "w:msg-1" and "submitted" in sent, "#8259: the message has an id and the delivery result is kept"
    assert [r["message"] for r in watch if r["what"].startswith("ack:")] == ["w:msg-1"], "one ack row, read from the session log's prompt count"
    assert any(seen), "the session log's growth is recorded for the watchdog"


def test_the_real_redeliver_presses_enter_when_the_words_sit_in_the_box_and_types_them_again_when_a_turn_never_started(tmp_path, monkeypatch):
    calls = []
    box = iter(["❯ Read /x/msg-9.txt and do what it says", "❯ ", "❯ ", "❯ ", "❯ "])

    def fake(argv, **k):
        calls.append(argv)
        return types.SimpleNamespace(stdout=next(box) if argv[1] == "capture-pane" else "")
    monkeypatch.setattr(run.subprocess, "run", fake)
    monkeypatch.setattr(run.time, "sleep", lambda s: None)
    words = "Read /x/msg-9.txt and do what it says"
    p = run.real_procs(tmp_path, tmp_path / "wt")
    p.redeliver("%3", words)
    assert [c[3:] for c in calls if c[1] == "send-keys"][:1] == [["Enter"]] or [c[-1] for c in calls if c[1] == "send-keys"][0] == "Enter"
    calls.clear()
    p.redeliver("%3", words)
    assert [c[-1] for c in calls if c[1] == "send-keys"][0] == words


def _rules(path, day_usd):
    import json
    path.write_text(json.dumps({"spend": {"day_usd": day_usd, "window": 1000, "prices": {"sonnet": [3, 15]}}, "models": {}}))


def test_a_raised_cap_in_the_published_rules_reaches_a_running_session_on_the_next_tick(root):
    """local.perf.caps-reread-each-tick (#6851): the run reads `--rules` every tick; a cap raised after the start counts."""
    rules = root / "rules.json"
    _rules(rules, 2)

    class Raised(Fake):
        def read(self):
            if self.t == 30:
                _rules(rules, 50)  # the owner raises the cap while the worker runs
            return super().read()
    fake = Raised([HEALTHY, {**HEALTHY, "cost_usd": 3.0}, {**HEALTHY, "cost_usd": 4.0}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, rules=rules) == "gone"
    assert fake.stopped == [] and not [e for e in journal.read() if e["event"] == "watch"]


def test_a_lowered_cap_in_the_root_rules_parks_on_the_next_tick(root):
    """Without `--rules` the run reads the root's rules file every tick."""
    class Lowered(Fake):
        def read(self):
            if self.t == 30:
                (root / "harness.toml").write_text(TOML.replace("day_usd = 5", "day_usd = 2"))
            return super().read()
    fake = Lowered([HEALTHY, {**HEALTHY, "cost_usd": 3.0}, HEALTHY])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "parked"
    assert any("reached the cap 2.00" in e.get("what", "") for e in journal.read())


def test_unreadable_rules_mid_run_alert_once_and_keep_the_last_figures(root):
    rules = root / "rules.json"
    _rules(rules, 2)

    class Broken(Fake):
        def read(self):
            if self.t == 30:
                rules.write_text("{not json")
            return super().read()
    fake = Broken([HEALTHY, HEALTHY, {**HEALTHY, "cost_usd": 3.0}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, rules=rules) == "parked"
    watch = [e["what"] for e in journal.read() if e["event"] == "watch"]
    assert len([w for w in watch if w.startswith("alert: rules unreadable")]) == 1
    assert watch[-1] == "park: today's spend 3.00 USD reached the cap 2.00", "the last figures still hold"


def _live(name, usd):
    import json
    import time
    d = journal.STATE / "live"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"usd": usd, "day": time.strftime("%Y-%m-%d")}))


def test_three_live_sessions_near_the_cap_keep_a_fourth_from_starting(root):
    """local.perf.day-cap-counts-live-sessions (#6871): the day cap counts the running cost of the sessions still going."""
    for n in ("a", "b", "c"):
        _live(n, 1.7)
    fake = Fake([HEALTHY])
    assert run.run(root, root / "wt", root / "b.txt", name="d", procs=fake.procs, out=lambda s: None) == "parked"
    assert not hasattr(fake, "started")
    assert [e["what"] for e in journal.read()] == ["park: today's spend 5.10 USD reached the cap 5.00 before the start"]
    assert [e["reason"] for e in journal.read()] == ["day-cap"] and journal.read()[0]["resume_at"] > time.time(), "the park row names its reason and earliest resume"


def test_a_tick_parks_when_the_others_live_cost_and_its_own_reach_the_cap_and_the_own_file_goes_at_the_end(root):
    import json
    _live("a", 3.0)
    seen = []

    class Watch(Fake):
        def read(self):
            f = journal.STATE / "live" / "w.json"
            seen.append(json.loads(f.read_text())["usd"] if f.exists() else None)
            return super().read()
    fake = Watch([HEALTHY, {**HEALTHY, "cost_usd": 1.0}, {**HEALTHY, "cost_usd": 2.5}])
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "parked"
    assert seen[1:3] == [0.015, 1.0], "each tick writes the run's running cost"
    assert any(e.get("what") == "park: today's spend 5.50 USD reached the cap 5.00" and e.get("reason") == "day-cap" and e.get("resume_at") for e in journal.read())
    assert not (journal.STATE / "live" / "w.json").exists() and (journal.STATE / "live" / "a.json").exists()


def test_a_stale_live_file_does_not_hold_back_a_start(root):
    import os
    _live("crashed", 9.0)
    os.utime(journal.STATE / "live" / "crashed.json", (1000.0, 1000.0))
    fake = Fake([HEALTHY])
    assert run.run(root, root / "wt", root / "b.txt", name="d", procs=fake.procs, out=lambda s: None) == "gone"
    assert hasattr(fake, "started")


def test_a_waiting_end_message_is_one_step_row_with_the_question_and_the_session_stays(root):
    """#6855: a turn that ends with a `WAITING:` line is not a DONE and not an unsaid commit: the step row carries the question."""
    feed = root / "inbox"
    feed.mkdir()
    ask = {**HEALTHY, "idle": True, "moved": False, "turns": 2, "last_text": "I need a ruling.\nWAITING: which of the two caps does the day cap replace?"}
    fake = Fake([HEALTHY, ask, ask, ask], heads=("aaaa111",))
    reads = []
    real_read = fake.read

    def read():
        reads.append(1)
        if len(reads) == 4:
            (feed / "stop").write_text("")
        return real_read()
    fake.procs.read = read
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed) == "lane-done"
    rows = [r for r in journal.read() if r["event"] == "step"]
    assert len(rows) == 1 and rows[0]["waiting"] == "which of the two caps does the day cap replace?" and rows[0]["moved"] is False


def test_a_done_step_row_carries_the_sessions_context_model_window_and_the_parts_left(root):
    """The queue decides to keep a session from the step row: the latest prompt size, the model and window, and `PART n left: why` lines."""
    feed = root / "inbox"
    feed.mkdir()
    text = "Parts 1 and 3 are in.\nPART 2 left: needs a design call\nDONE aaaa111"
    fake = Fake([{**HEALTHY, "idle": True, "turns": 2, "context": 12345, "last_text": text}], heads=("aaaa111",))
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed, model="sonnet") == "gone"
    (row,) = [r for r in journal.read() if r["event"] == "step"]
    assert row["context"] == 12345 and row["model"] == "sonnet" and row["window"] > 0
    assert row["left"] == [{"part": 2, "why": "needs a design call"}]


def test_a_metered_role_parks_before_the_start_when_the_weeks_rows_reach_its_cap(root):
    """local.spend.metered-provider-needs-a-cap: the cost rows name their provider, and the week's openrouter rows reach the figure."""
    (root / "harness.toml").write_text(TOML.replace("prices = { sonnet = [3, 15] }", 'prices = { sonnet = [3, 15], qwen = [0.2, 1] }\nmetered = ["openrouter"]')
                                       + '[spend.week_usd]\nopenrouter = 1\n[models]\nproviders = ["openrouter"]\nq = { provider = "openrouter", model = "qwen" }\n')
    assert run.run(root, root / "wt", root / "b.txt", name="w", model="qwen", role="q", procs=Fake([{**HEALTHY, "cost_usd": 0.6}]).procs, out=lambda s: None) == "gone"
    assert journal.read()[-1]["provider"] == "openrouter"
    assert run.run(root, root / "wt", root / "b.txt", name="w2", model="qwen", role="q", procs=Fake([{**HEALTHY, "cost_usd": 0.5}]).procs, out=lambda s: None) == "parked"
    assert any("this week's openrouter spend" in r.get("what", "") for r in journal.read())
    said = []
    assert run.run(root, root / "wt", root / "b.txt", name="w3", model="qwen", role="q", procs=Fake([HEALTHY]).procs, out=said.append) == "parked"
    assert "before the start" in said[0]


def test_an_attached_watcher_starts_nothing_and_reads_a_done_already_on_screen(root):
    """local.run.sessions-survive-watchers: 2026-11-25 13:46, seg-tools (hands-5161) had printed `DONE eab0a2072e` and sat at the
    prompt with no watcher; the loop never read it. `builder run --attach` watches that pane and reads the DONE at the first idle tick."""
    feed = root / "inbox"
    feed.mkdir()
    fake = Fake([{**HEALTHY, "idle": True, "turns": 9, "prompts": 4, "last_text": "work done\nDONE eab0a2072e"}], heads=("eab0a2072e",))
    fake.procs.start = lambda *a: pytest.fail("an attached watcher starts no session")
    end = run.run(root, root / "wt", root / "b.txt", name="seg-tools", procs=fake.procs, out=lambda s: None, feed=feed, seq=7,
                  attach="%4", base_sha="23462609bb")
    assert end == "gone"
    assert [(r["seq"], r["sha"], r["moved"]) for r in journal.read() if r["event"] == "step"] == [(7, "eab0a2072e", True)]
    assert [r.get("attached") for r in journal.read() if r["event"] == "worker"] == [True]


def test_an_attached_watcher_with_no_step_out_waits_for_the_next_message(root):
    feed = root / "inbox"
    feed.mkdir()
    fake = Fake([{**HEALTHY, "idle": True, "turns": 9, "prompts": 4, "last_text": "DONE eab0a2072e"}], heads=("eab0a2072e",))
    run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed, seq=7, attach="%4", outstanding=False)
    assert not [r for r in journal.read() if r["event"] == "step"], "the DONE on screen is the last step's, already recorded"


def _ended_run(root, states, hook=None, heads=("aaaa111",)):
    """A feed run with step 0 out and the branch never moved; `hook` = the Stop hook's file, written before the first read."""
    feed = root / "inbox"
    feed.mkdir(exist_ok=True)
    if hook is not None:
        import json
        (root / "reg").mkdir(exist_ok=True)
        (root / "reg" / "w.turn.json").write_text(json.dumps(hook))
    states = [*states, HEALTHY]  # the last read writes `stop`, after the tick that matters
    fake = Fake(states, heads=heads)
    told = []
    fake.procs.tell = lambda pane, words: told.append(words)
    real_read = fake.read
    reads = []

    def read():
        reads.append(1)
        if len(reads) == len(states):
            (feed / "stop").write_text("")
        return real_read()
    fake.procs.read = read
    run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed)
    steps = [r for r in journal.read() if r["event"] == "step"]
    return told, steps, [r["what"] for r in journal.read() if r["event"] == "watch" and r["what"].startswith("turn-ended-no-done")]


def test_an_idle_worker_with_an_unmoved_branch_and_a_last_line_ending_in_a_question_is_one_alert_in_one_tick(root):
    ask = {**HEALTHY, "idle": True, "turns": 2, "last_text": "I looked at both.\nShould the cap replace the day figure or sit beside it?"}
    told, steps, watch = _ended_run(root, [HEALTHY, ask])
    assert len(steps) == 1 and steps[0]["waiting"].endswith("sit beside it?") and steps[0]["moved"] is False and told == []
    assert len(watch) == 1 and watch[0].endswith("sit beside it?")


def test_an_idle_worker_with_no_question_is_nudged_with_the_exact_line_then_alerted_two_ticks_later(root):
    quiet = {**HEALTHY, "idle": True, "turns": 2, "last_text": "I have looked around and found nothing to change."}
    told, steps, watch = _ended_run(root, [HEALTHY, quiet, quiet, quiet, quiet])
    assert told == ["Your turn ended without the DONE line: end your turn with the exact line DONE aaaa111"]
    assert len(steps) == 1 and "no DONE" in steps[0]["waiting"] and len(watch) == 1
    assert len(watch[0]) <= len("turn-ended-no-done: ") + 300


def test_a_moved_branch_with_a_question_is_one_alert_in_one_tick(root):
    ask = {**HEALTHY, "moved": True, "idle": True, "turns": 2, "last_text": "Committed. Should the cap sit beside the day figure?"}
    told, steps, watch = _ended_run(root, [HEALTHY, ask], heads=("aaaa111", "bbbb222"))
    assert len(steps) == 1 and steps[0]["moved"] is True and steps[0]["waiting"].endswith("figure?") and told == [] and len(watch) == 1


def test_a_moved_branch_with_no_question_is_nudged_once_then_alerted(root):
    moved = {**HEALTHY, "moved": True}
    quiet = {**moved, "idle": True, "turns": 2, "last_text": "Committed the change."}
    told, steps, watch = _ended_run(root, [HEALTHY, quiet, quiet, quiet, quiet], heads=("aaaa111", "bbbb222"))
    assert told == ["Your turn ended without the DONE line: end your turn with the exact line DONE bbbb222"], "one nudge, not a second from done-unsaid"
    assert len(watch) == 1 and len(steps) == 1 and steps[0]["moved"] is True and "no DONE" in steps[0]["waiting"]


def test_a_turn_that_goes_on_after_the_nudge_starts_the_ended_count_again(root):
    quiet = {**HEALTHY, "idle": True, "turns": 2, "last_text": "Looked around, nothing yet."}
    again = {**HEALTHY, "idle": True, "turns": 3, "last_text": "Still looking."}
    told, steps, watch = _ended_run(root, [HEALTHY, quiet, HEALTHY, again, again])
    assert len(told) == 2 and steps == [], "the second end is a first end (nudged again), not the third tick"


def test_the_stop_hooks_file_is_read_while_the_session_file_still_says_working(root):
    hook = {"at": 10 ** 9, "text": "x" * 400 + "\nWhich branch do you want?"}
    told, steps, watch = _ended_run(root, [HEALTHY, HEALTHY], hook=hook)
    assert len(steps) == 1 and steps[0]["waiting"].endswith("Which branch do you want?") and len(watch[0]) <= len("turn-ended-no-done: ") + 300


def test_a_hook_file_older_than_the_message_and_a_done_line_raise_nothing(root):
    old = {"at": -1, "text": "Which branch do you want?"}
    told, steps, watch = _ended_run(root, [HEALTHY, HEALTHY], hook=old)
    assert steps == [] and watch == [] and told == []


def test_a_feed_run_registers_its_feed_for_the_stop_hook(root):
    import json

    (root / "inbox").mkdir()
    fake = Fake([HEALTHY])
    run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=root / "inbox")
    reg = json.loads((root / "reg" / "w.json").read_text())
    assert reg["feed"] == str(root / "inbox") and reg["turn_file"] == str(root / "reg" / "w.turn.json"), "the hook writes where the worker can: the registry folder, not the owner's feed"


def _effort_rules(root, effort, provider="claude-code"):
    row = {"provider": provider, "model": "sonnet", **({"effort": effort} if effort else {})}
    f = root / "effort-rules.json"
    f.write_text(json.dumps({"spend": {"session_usd": 1, "day_usd": 5, "window": 1000, "prices": {"sonnet": [3, 15]}},
                             "models": {"providers": ["claude-code", "pi"], "builder": row}}))
    return f


def test_a_role_rows_effort_reaches_every_start_and_the_worker_row_and_no_effort_adds_nothing(root):
    (root / "wt").mkdir()
    ready = {**HEALTHY, "idle": True, "context": 900, "tokens": 900, "fresh": 900, "last_text": "HANDOFF READY"}
    for effort in ("low", None):
        journal.read()
        fake = Fake([HEALTHY, ready, HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}])
        calls = []
        real_start = fake.start
        fake.procs.start = lambda *a, **k: calls.append(k) or real_start(*a)
        run.run(root, root / "wt", root / "b.txt", name=f"w-{effort}", procs=fake.procs, out=lambda s: None, role="builder", rules=_effort_rules(root, effort))
        assert calls == ([{"effort": "low"}] * 2 if effort else [{}, {}])  # the first start and the handoff successor
        workers = [e for e in journal.read() if e["event"] == "worker" and e["task"] == f"w-{effort}"]
        assert [e.get("effort") for e in workers] == ([effort] * 2 if effort else [None, None])


def test_a_non_claude_session_with_an_effort_row_refuses_the_start(root):
    fake = Fake([HEALTHY])
    said = []
    assert run.run(root, root / "wt", root / "b.txt", name="w", kind="pi", procs=fake.procs, out=said.append, role="builder", provider="pi",
                   rules=_effort_rules(root, "low", "pi")) == "refused"
    assert any("effort 'low'" in s for s in said) and not hasattr(fake, "started")


def test_a_feed_stopped_before_the_session_starts_opens_no_session(root):
    """2026-11-27 spec-retag: the loop had stopped the feed while its run was still getting ready (~2 min); the run then opened a
    window and ended it at the first tick as lane-done, six times. A stopped feed now ends the run before any start."""
    feed = root / "inbox"
    feed.mkdir()
    (feed / "stop").write_text("")
    fake = Fake([HEALTHY])
    starts = []
    fake.procs.start = lambda *a, **k: starts.append(a) or "%9"
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed) == "lane-done"
    assert starts == []


def test_a_worktrees_own_harness_toml_never_sets_the_runs_caps(root):
    """Manager 2026-11-27: a worker could raise its own cap by editing its tree. The run's [spend] is the pinned --root's, or the
    owner's published rules.json, never `<worktree>/harness.toml`: a tree saying day_usd = 999999 still parks at the pinned 5."""
    import json
    wt = root / "wt"
    wt.mkdir()
    (wt / "harness.toml").write_text('[spend]\nsession_usd = 999999\nday_usd = 999999\nwindow = 1000\nprices = { sonnet = [0, 0] }\n')
    journal.append("cost", task="other", usd=10.0)  # today's spend is over the pinned cap of 5
    for rules in (None, root / "rules.json"):
        if rules:
            rules.write_text(json.dumps({"spend": {"session_usd": 1, "day_usd": 5, "window": 1000, "prices": {"sonnet": [3, 15]}}, "models": {}}))
        fake = Fake([HEALTHY])
        starts = []
        fake.procs.start = lambda *a, **k: starts.append(a) or "%9"
        assert run.run(root, wt, root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, rules=rules) == "parked"
        assert starts == [], "parked before any session, at the pinned cap"


def test_each_run_start_journals_the_rules_it_started_on(root):
    """Owner 2026-11-27: perf-optimize's [1m]-price refusals could not be traced; the feed's rules.json is rewritten every tick."""
    import json
    rules = root / "rules.json"
    rules.write_text(json.dumps({"spend": {"session_usd": 1, "day_usd": 5, "window": 1000, "prices": {"sonnet": [3, 15]}}, "models": {}}))
    run.run(root, root / "wt", root / "b.txt", name="w", procs=Fake([HEALTHY]).procs, out=lambda s: None, rules=rules)
    (row,) = [r for r in journal.read() if r["event"] == "worker"]
    assert row["rules"] == str(rules) and row["day_usd"] == 5 and len(row["prices"]) == 12
    said = []
    assert run.run(root, root / "wt", root / "b.txt", name="w", model="gpt-9", procs=Fake([HEALTHY]).procs, out=said.append, rules=rules) == "refused"
    assert f"rules {rules}, day_usd 5" in said[0] and "['sonnet']" in said[0], "a refusal names the rules and the priced keys it read"


def test_a_done_that_the_cheap_rungs_find_red_goes_back_to_the_session_twice_then_the_ladder_judges(root):
    """local.speed.worker-predicts-red-before-done: a red prediction is told to the worker and the run goes on; after two it ends as today."""
    done = {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}
    fake = Fake([HEALTHY, done, {**done, "turns": 2, "last_text": "fixed\nDONE bbbb222"}, {**done, "turns": 3, "last_text": "again\nDONE bbbb222"},
                 {**done, "turns": 4, "last_text": "still\nDONE bbbb222"}, HEALTHY])
    told, asked = [], []
    fake.procs.tell = lambda pane, words: told.append(words)
    fake.procs.predict = lambda head: asked.append(head) or "FAIL: scripts/check_x.py"
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    assert len(asked) == 2 and len(told) == 2 and "FAIL: scripts/check_x.py" in told[0] and "red" in told[0]


def test_a_done_red_only_for_a_pinned_diff_is_told_once_and_the_same_done_again_goes_to_the_check(root):
    """#7762 (240 WAITING questions in 5 days, workers stopping to ask about pinned files): a prediction red only for pinned-checks tells
    the worker once that the manager approves a pinned diff at the check; its next DONE with only that red stands, with no second round."""
    done = {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}
    fake = Fake([HEALTHY, done, {**done, "turns": 2, "last_text": "the step needs it\nDONE bbbb222"}, HEALTHY])
    told, asked = [], []
    fake.procs.tell = lambda pane, words: told.append(words)
    fake.procs.predict = lambda head: asked.append(head) or "pinned-checks:\nscripts/check_x.py: a pinned check changed (needs a maintainer)"
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    assert len(asked) == 2 and len(told) == 1, "told once; the second DONE is not sent back"
    assert "the manager approves it at the check" in told[0] and "do not ask" in told[0] and "scripts/check_x.py" in told[0]


def test_a_blocked_end_message_is_one_step_row_that_says_blocked(root):
    """#7762: a turn that ends with `BLOCKED: <step>: <what>` is a step row whose `waiting` starts BLOCKED:, which the queue parks."""
    feed = root / "inbox"
    feed.mkdir()
    ask = {**HEALTHY, "idle": True, "moved": False, "turns": 2, "last_text": "It needs the route.\nBLOCKED: kg/8.2: the page-check route has not landed"}
    fake = Fake([HEALTHY, ask, ask, ask], heads=("aaaa111",))
    reads, real_read = [], fake.read

    def read():
        reads.append(1)
        if len(reads) == 4:
            (feed / "stop").write_text("")
        return real_read()
    fake.procs.read = read
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed) == "lane-done"
    rows = [r for r in journal.read() if r["event"] == "step"]
    assert len(rows) == 1 and rows[0]["waiting"] == "BLOCKED: kg/8.2: the page-check route has not landed"


def test_a_green_prediction_ends_the_run_at_the_first_done(root):
    fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}, HEALTHY])
    told = []
    fake.procs.tell = lambda pane, words: told.append(words)
    fake.procs.predict = lambda head: ""
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done" and told == []


def test_a_prediction_that_raises_does_not_kill_the_watcher_the_ladder_judges(root):
    fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}, HEALTHY])
    def boom(head):
        raise FileNotFoundError("ruff")
    fake.procs.predict = boom
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"


def test_a_prediction_that_hits_a_runtime_error_does_not_kill_the_watcher(root):
    fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}, HEALTHY])
    def boom(head):
        raise RuntimeError("git worktree add failed")
    fake.procs.predict = boom
    assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"


def test_the_prediction_judges_with_the_runs_pinned_copy_and_never_makes_one(root, monkeypatch):
    from fichero_builder import check_tool, queue
    seen = {}
    monkeypatch.setattr(run, "merge_refusal", lambda w, p, h: "")
    monkeypatch.setattr(run, "_on_current_base", lambda *a: "")  # tested in test_done_gate
    monkeypatch.setattr(queue, "precheck", lambda r, w, h, pinned="": seen.update(pinned=pinned) or (0, "ok"))
    monkeypatch.setattr(check_tool, "load", lambda p: object())
    monkeypatch.setattr(queue, "changed_files", lambda w, h, cfg: ("a", "b", []))
    monkeypatch.setattr(check_tool, "pinned_checks", lambda *a, **k: ([], "", ()))
    monkeypatch.setattr(check_tool, "diff_bound", lambda *a, **k: {"ok": True})
    assert run.predict_red(root, root / "wt", "abc", root / "pin") == "" and seen["pinned"] == str(root / "pin")


def test_the_prediction_gives_up_on_a_held_guards_lock_with_a_row_and_the_ladder_judges(root, monkeypatch):
    """Bug review rank 7 (#7272): the DONE prediction sat up to 9,312 s on the guards lock another lane held; `run` did nothing meanwhile."""
    from fichero_builder import check_tool, queue

    def precheck(r, w, h, pinned=""):
        with journal.Lock("guards", what="the guards rung"):
            return 0, "ok"
    monkeypatch.setattr(run, "merge_refusal", lambda w, p, h: "")
    monkeypatch.setattr(queue, "precheck", precheck)
    monkeypatch.setattr(check_tool, "load", lambda p: object())
    monkeypatch.setattr(queue, "changed_files", lambda w, h, cfg: (None, None, []))
    monkeypatch.setattr(run, "PREDICT_LOCK_S", 0.3)
    with journal.Lock("guards", what="lane x: the guards rung"):
        with pytest.raises(TimeoutError):
            run.predict_red(root, root / "wt", "abc", root / "pin")
    (row,) = [r for r in journal.read() if r["event"] == "lock"]
    assert row["state"] == "gave-up" and row["name"] == "guards" and "lane x" in row["holder"]
    with journal.Lock("guards"):  # the limit is the prediction's only: an ordinary wait outside it still waits
        pass
    assert journal.WAIT_LIMIT.get() is None


def test_a_refused_precheck_is_not_a_red_to_fix(root, monkeypatch):
    from fichero_builder import queue
    monkeypatch.setattr(run, "merge_refusal", lambda w, p, h: "")
    monkeypatch.setattr(queue, "precheck", lambda *a, **k: (2, "REFUSED: no merge base"))
    assert run.predict_red(root, root / "wt", "abc", root / "pin") == ""


def _predict_with(monkeypatch, root, names, pytest_result):
    from fichero_builder import check_tool, queue
    ran = []
    monkeypatch.setattr(run, "merge_refusal", lambda w, p, h: "")
    monkeypatch.setattr(run, "_on_current_base", lambda *a: "")  # tested in test_done_gate
    monkeypatch.setenv("PATH", str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])  # the venv's ruff
    for n in names:  # ruff lints what the diff names, so the files exist and are clean
        (root / "wt" / n).parent.mkdir(parents=True, exist_ok=True)
        (root / "wt" / n).write_text("X = 1\n" if n.endswith(".py") else "")
    monkeypatch.setattr(queue, "precheck", lambda *a, **k: (0, "ok"))
    monkeypatch.setattr(check_tool, "load", lambda p: check_tool.Config())
    monkeypatch.setattr(queue, "changed_files", lambda w, h, cfg: ("a", "b", names))
    monkeypatch.setattr(check_tool, "pytest_rung", lambda r, files, cfg=None, timeout_s=0: ran.append(list(files)) or pytest_result)
    monkeypatch.setattr(check_tool, "pinned_checks", lambda *a, **k: ([], "", ()))
    monkeypatch.setattr(check_tool, "diff_bound", lambda *a, **k: {"ok": True, "stderr_tail": ""})
    return ran


def test_a_red_diff_bound_at_done_is_told_before_the_precheck_and_the_tests_run(root, monkeypatch):
    """local.perf.cheap-rungs-at-done (#6874): diff-bound joins the prediction, told in the worker's own turn."""
    from fichero_builder import check_tool, queue
    _predict_with(monkeypatch, root, ["pkg/tests/test_mod.py"], {"ok": True})
    monkeypatch.setattr(check_tool, "diff_bound", lambda *a, **k: {"ok": False, "stderr_tail": "diff bound: 40 files, over 25"})
    monkeypatch.setattr(queue, "precheck", lambda *a, **k: pytest.fail("the precheck ran after a red diff bound"))
    monkeypatch.setattr(check_tool, "pytest_rung", lambda *a, **k: pytest.fail("the tests ran after a red diff bound"))
    assert "diff bound: 40 files, over 25" in run.predict_red(root, root / "wt", "abc", root / "pin")


def test_a_pinned_checks_refusal_at_done_is_told_before_the_precheck_and_the_tests_run(root, monkeypatch):
    """local.perf.cheap-rungs-at-done (#6874): pinned-checks joins the prediction, with the base the ladder judges from."""
    from fichero_builder import check_tool, queue
    _predict_with(monkeypatch, root, ["pkg/tests/test_mod.py"], {"ok": True})
    seen = []
    monkeypatch.setattr(check_tool, "pinned_checks", lambda r, since, head, cfg, pinned, *a, **k: seen.append((since, head, pinned, k.get("rows"))) or (["scripts/g.py: a pinned check file was changed"], "", ()))
    monkeypatch.setattr(queue, "precheck", lambda *a, **k: pytest.fail("the precheck ran after a pinned-checks refusal"))
    monkeypatch.setattr(check_tool, "pytest_rung", lambda *a, **k: pytest.fail("the tests ran after a pinned-checks refusal"))
    said = run.predict_red(root, root / "wt", "abc", root / "pin")
    assert "pinned-checks" in said and "scripts/g.py: a pinned check file was changed" in said and seen == [("b", "a", root / "pin", False)]


def test_the_prediction_runs_the_changed_test_files_and_a_red_one_is_told(root, monkeypatch):
    """local.speed.worker-predicts-red-before-done: the step's own changed tests are a cheap rung the worker can fix."""
    ran = _predict_with(monkeypatch, root, ["pkg/mod.py", "pkg/tests/test_mod.py", "README.md"], {"ok": False, "timed_out": False, "stdout_tail": "1 failed: test_x", "stderr_tail": ""})
    said = run.predict_red(root, root / "wt", "abc", root / "pin")
    assert ran == [["pkg/tests/test_mod.py"]] and "1 failed: test_x" in said and "pkg/tests/test_mod.py" in said


def test_a_green_or_timed_out_test_run_is_not_a_red_to_fix(root, monkeypatch):
    _predict_with(monkeypatch, root, ["pkg/tests/test_mod.py"], {"ok": True, "timed_out": False, "stdout_tail": "1 passed", "stderr_tail": ""})
    assert run.predict_red(root, root / "wt", "abc", root / "pin") == ""
    _predict_with(monkeypatch, root, ["pkg/tests/test_mod.py"], {"ok": False, "timed_out": True, "stdout_tail": "", "stderr_tail": ""})
    assert run.predict_red(root, root / "wt", "abc", root / "pin") == "", "the ladder judges a run that did not finish"


def test_a_step_is_recorded_at_the_head_the_prediction_left(root, tmp_path):
    """#7313: a green prediction that rewrote the head (trailers): the step row carries the new head, not the sha the DONE named."""
    feed = tmp_path / "feed"
    feed.mkdir()
    done = {**HEALTHY, "idle": True, "moved": True, "turns": 2, "last_text": "DONE bbbb222"}
    fake = Fake([HEALTHY, done, HEALTHY, HEALTHY])
    fake.procs.predict = lambda head: fake.heads.__setitem__(0, "cccc333") or ""
    real_read, reads = fake.read, []

    def read():
        reads.append(1)
        if len(reads) == 1:
            (feed / "msg-1.txt").write_text("the step")
        if len(reads) == 4:
            (feed / "stop").write_text("")
        return real_read()
    fake.procs.read = read
    run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed)
    assert [r["sha"] for r in journal.read() if r["event"] == "step"] == ["cccc333"]


def _handoff_run(root, states):
    (root / "wt").mkdir(exist_ok=True)
    fake = Fake(states)
    end = run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None)
    return end, [e for e in journal.read() if e["event"] in ("cost", "watch")]


def test_the_ended_session_s_figures_are_not_recorded_again_for_its_successor(root):
    ready = {**HEALTHY, "idle": True, "turns": 160, "tokens": 900, "last_text": "HANDOFF READY"}
    end, rows = _handoff_run(root, [ready, ready, ready, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}])
    assert end == "done"
    costs = [(e["generation"], e["end"], e["turns"]) for e in rows if e["event"] == "cost"]
    assert costs == [(1, "handoff", 160), (2, "done", 1)], "one cost row per real session: the old file read again is skipped"


def test_a_successor_never_reads_its_predecessor_s_session_file_as_its_own(root):
    """#8415, the 2026-12-19 sequence: the ended session's file read again with figures that moved a little was taken as the successor's: it handed off again about 30 s later and wrote the same cost row."""
    ready = {**HEALTHY, "file": "a.jsonl", "idle": True, "turns": 160, "tokens": 9000, "last_text": "HANDOFF READY"}
    end, rows = _handoff_run(root, [ready, {**ready, "tokens": 9030}, {**ready, "tokens": 9100}, {**HEALTHY, "file": "b.jsonl", "idle": True, "moved": True, "last_text": "DONE bbbb222"}])
    assert end == "done"
    assert [(e["generation"], e["end"], e["turns"]) for e in rows if e["event"] == "cost"] == [(1, "handoff", 160), (2, "done", 1)], "one cost row per session file, none repeated"


def test_a_successor_does_not_hand_off_before_it_has_done_a_turn(root):
    ready = {**HEALTHY, "file": "a.jsonl", "idle": True, "turns": 160, "last_text": "HANDOFF READY"}
    end, rows = _handoff_run(root, [ready, {**HEALTHY, "file": "b.jsonl", "idle": True, "turns": 0, "last_text": "HANDOFF READY"}, {**HEALTHY, "file": "b.jsonl", "idle": True, "moved": True, "last_text": "DONE bbbb222"}])
    assert end == "done" and [e["generation"] for e in rows if e["event"] == "cost"] == [1, 2], "no second handoff off a session that did no turn"


def test_a_lane_that_hands_off_three_times_in_ten_minutes_parks_with_one_alert(root):
    (root / "wt").mkdir(exist_ok=True)
    states = [{**HEALTHY, "file": f"{n}.jsonl", "idle": True, "moved": True, "turns": 5, "tokens": 1000 + n, "last_text": "HANDOFF READY"} for n in range(6)]
    fake = Fake(states, heads=("h0", "h1", "h2", "h3", "h4", "h5", "h6"))
    end = run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None)
    rows = journal.read()
    assert end == "parked"
    assert len([e for e in rows if e["event"] == "cost" and e["end"] == "handoff"]) == 2, "the third handoff in the window is the one refused"
    assert len([e for e in rows if e["event"] == "watch" and e["what"].startswith("alert: ") and "handoffs in" in e["what"]]) == 1


def test_two_handoffs_in_a_row_with_no_new_commit_park_the_lane_in_plain_words(root):
    end, rows = _handoff_run(root, [{**HEALTHY, "idle": True, "turns": 5, "last_text": "HANDOFF READY"},
                                    {**HEALTHY, "idle": True, "turns": 3, "tokens": 500, "last_text": "HANDOFF READY"}, HEALTHY])
    assert end == "parked"
    assert [(e["generation"], e["end"]) for e in rows if e["event"] == "cost"] == [(1, "handoff"), (2, "parked")], "the parked session is recorded once"
    assert "2 handoffs in a row with no new commit" in [e["what"] for e in rows if e["event"] == "watch"][-1]


def test_a_step_up_keeps_the_role_s_context_window():
    from fichero_builder import models
    assert models.up_model("opus[1m]", "opus") == "opus[1m]"
    assert models.up_model("claude-fable-5-2[1m]", "claude-opus-5-5") == "claude-opus-5-5[1m]"
    assert models.up_model("sonnet", "opus") == "opus" and models.up_model("sonnet", "") == "sonnet"
    assert models.up_model("opus[1m]", "opus[200k]") == "opus[200k]"  # a window the step names itself is its own


def test_the_older_comments_folder_beside_a_brief_is_copied_into_the_worktree_before_the_session_starts(root):
    from fichero_builder import brief_tool
    (root / "wt").mkdir()
    (root / "briefs" / brief_tool.REFS_DIR).mkdir(parents=True)
    (root / "briefs" / brief_tool.REFS_DIR / "issue-7-comments.md").write_text("old comment")
    (root / "briefs" / "b.txt").write_text("Fix #7. When done print on its own line: DONE <short sha of the branch head>.\n")
    fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}])
    assert run.run(root, root / "wt", root / "briefs" / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    assert (root / "wt" / brief_tool.REFS_DIR / "issue-7-comments.md").read_text() == "old comment"


def test_a_step_with_a_handoff_keeps_what_the_first_generation_spent(root):
    """local.report.cost-per-landing-by-step: the step row's usd and turns hold every generation's, not only the last one's."""
    (root / "wt").mkdir()
    feed = root / "inbox"
    feed.mkdir()
    first = {**HEALTHY, "idle": True, "context": 900, "tokens": 900, "cost_usd": 1.0, "turns": 4, "last_text": "Committed.\nHANDOFF READY"}
    done = {**HEALTHY, "idle": True, "moved": True, "cost_usd": 0.25, "turns": 2, "last_text": "DONE bbbb222"}
    fake = Fake([HEALTHY, first, {**HEALTHY, "cost_usd": 0.1, "turns": 1}, done, done, done, done], heads=("aaaa111", "bbbb222"))
    reads = []
    real_read = fake.read

    def read():
        reads.append(1)
        if len(reads) == 7:
            (feed / "stop").write_text("")
        return real_read()
    fake.procs.read = read
    run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed, model="sonnet")
    (row,) = [r for r in journal.read() if r["event"] == "step"]
    assert (row["usd"], row["turns"]) == (1.25, 6)
    assert row["tokens_first"] == 1900, "no commit in the first generation: its 900 tokens count toward the first commit with the successor's 1000"


def test_a_step_whose_first_generation_committed_before_its_handoff_keeps_that_generations_tokens_first(root):
    """local.report.cost-per-landing-by-step: first_commit resets per generation; the step row keeps the first generation's count."""
    (root / "wt").mkdir()
    feed = root / "inbox"
    feed.mkdir()
    committed = {**HEALTHY, "moved": True, "tokens": 900, "cost_usd": 1.0, "turns": 4}
    first = {**committed, "idle": True, "context": 900, "last_text": "Committed.\nHANDOFF READY"}
    done = {**HEALTHY, "idle": True, "moved": True, "tokens": 5000, "cost_usd": 0.25, "turns": 2, "last_text": "DONE cccc333"}
    fake = Fake([HEALTHY, committed, first, {**HEALTHY, "cost_usd": 0.1, "turns": 1}, done, done, done, done], heads=("aaaa111", "bbbb222", "cccc333"))
    reads = []
    real_read = fake.read

    def read():
        reads.append(1)
        if len(reads) == 8:
            (feed / "stop").write_text("")
        return real_read()
    fake.procs.read = read
    run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None, feed=feed, model="sonnet")
    (row,) = [r for r in journal.read() if r["event"] == "step"]
    assert row["tokens_first"] == 900, "the first generation committed at 900 tokens: the successor's count must not replace it"


def test_a_writer_that_commits_and_then_polls_gets_one_nudge_and_then_one_check_of_the_head(root):
    """#8484: time since the last commit is tracked apart from log activity: a polling writer is not idle, yet its head is stale."""
    polling = [{**HEALTHY, "turns": 2 + i} for i in range(60)]
    told, steps, _ = _ended_run(root, [HEALTHY, {**HEALTHY, "moved": True}, *polling], heads=("aaaa111", "bbbb222"))
    assert len(told) == 1 and "bbbb222"[:7] in told[0] and "DONE" in told[0], "one nudge, naming the head"
    assert len(steps) == 1 and steps[0]["moved"] is True and steps[0]["sha"].startswith("bbbb222"), "then the head is checked as it stands, once"


def test_a_writer_whose_edits_keep_growing_after_its_first_commit_is_never_declared_done(root):
    """#8484: no new commit but new Edit calls is work, not polling: no nudge, no forced check."""
    working = [{**HEALTHY, "turns": 2 + i, "tool_calls": {"Edit": i + 1}} for i in range(40)]
    told, steps, _ = _ended_run(root, [HEALTHY, {**HEALTHY, "moved": True}, *working], heads=("aaaa111", "bbbb222"))
    assert told == [] and steps == [], "a working writer gets no stall nudge and its step is not ended"


def test_a_prediction_that_cannot_run_for_a_missing_tool_alerts_once_a_day_naming_it(root):
    """#8727: ruff off the PATH used to write only a `watch` row each time; now one alert a day per tool names it."""
    def boom(head):
        raise FileNotFoundError(2, "No such file or directory", "ruff")
    for _ in range(2):
        fake = Fake([HEALTHY, {**HEALTHY, "idle": True, "moved": True, "last_text": "DONE bbbb222"}, HEALTHY])
        fake.procs.predict = boom
        assert run.run(root, root / "wt", root / "b.txt", name="w", procs=fake.procs, out=lambda s: None) == "done"
    got = [r for r in journal.read() if r["event"] == "alert"]
    assert len(got) == 1 and got[0]["step"] == "missing-tool-ruff" and "ruff" in got[0]["what"], got
    assert "the ladder judges" in got[0]["what"]
