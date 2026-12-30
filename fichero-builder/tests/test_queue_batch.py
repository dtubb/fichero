"""dev-workflows.queue.batch.* and queue.session.*: one-issue briefs join the lane's next unstarted step as parts; parts a worker
left are re-queued alone; the lane's live session carries over to the next step unless a stated reason ends it. Fakes, as in
test_queue_verb."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import console, journal, queue
from test_queue_verb import Fake


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "CFG", dict(queue.CFG))
    for n in ("a", "b", "c", "d", "e"):
        (tmp_path / f"b{n}").write_text(f"brief {n}")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n')
    return tmp_path


def add(state, step, n, issue, **k):
    queue.add("m1", "/w/m1", step, str(state / f"b{n}"), [issue], batch=True, **k)


def steps():
    return queue.load()[0]["steps"]


def test_a_one_issue_brief_joins_the_next_unstarted_step_as_a_part(state):
    add(state, "s1", "a", 7)
    add(state, "s2", "b", 9)
    (s,) = steps()
    assert s["step"] == "s1" and s["issues"] == [7, 9]
    text = Path(s["brief"]).read_text()
    assert text.index("## PART 1 (#7)") < text.index("brief a") < text.index("## PART 2 (#9)") < text.index("brief b")


def test_a_queued_brief_with_no_issues_is_never_joined_and_the_add_does_not_crash(state):
    queue.add("m1", "/w/m1", "s1", str(state / "ba"), [], batch=True)
    add(state, "s2", "b", 9)
    assert [s["step"] for s in steps()] == ["s1", "s2"]


def test_alone_and_a_full_batch_and_a_started_step_each_make_a_new_step(state):
    queue.CFG["batch_max"] = 2
    add(state, "s1", "a", 7)
    add(state, "s2", "b", 9)
    add(state, "s3", "c", 10)  # the batch has 2 of 2
    queue.add("m1", "/w/m1", "s4", str(state / "bd"), [11], batch=True, alone=True)
    assert [(s["step"], s["issues"]) for s in steps()] == [("s1", [7, 9]), ("s3", [10]), ("s4", [11])]
    lanes = queue.load()
    lanes[0]["steps"][0]["state"], lanes[0]["cursor"], lanes[0]["steps"][1]["state"] = "landed", 1, "sent"
    queue.save(lanes)
    add(state, "s5", "e", 12)
    assert [(s["step"], s["issues"]) for s in steps()][1:] == [("s3", [10]), ("s4", [11, 12])], "a sent step is never changed: the next unstarted one takes it"


def test_without_batch_the_old_one_step_per_add_stands_and_a_repeated_issue_is_not_a_part(state):
    queue.add("m1", "/w/m1", "s1", str(state / "ba"), [7])
    queue.add("m1", "/w/m1", "s2", str(state / "bb"), [9])
    assert len(steps()) == 2
    add(state, "s3", "c", 7)
    assert len(steps()) == 3, "issue 7 is already in s1: it is not appended to it again"


def test_queue_add_batches_by_default_and_alone_keeps_one_step(state, monkeypatch, capsys):
    from fichero_builder import work_store, work_tree
    monkeypatch.setattr(work_store, "open_store", lambda kind: None)
    monkeypatch.setattr(work_tree, "milestone_of", lambda store, issues: "")
    base = ["queue", "add", "--lane", "m1", "--worktree", "/w/m1", "--state", str(state / "s"), "--root", str(state)]
    assert cli.main(base + ["--step", "s1", "--brief", str(state / "ba"), "--issues", "7"]) == 0
    assert cli.main(base + ["--step", "s2", "--brief", str(state / "bb"), "--issues", "9"]) == 0
    assert "joined m1 s1 as part 2" in capsys.readouterr().out
    assert cli.main(base + ["--step", "s3", "--brief", str(state / "bc"), "--issues", "10", "--alone"]) == 0
    assert [(s["step"], s["issues"]) for s in steps()] == [("s1", [7, 9]), ("s3", [10])]


def test_batch_max_and_session_come_from_the_queue_table(state):
    (state / "harness.toml").write_text('[queue]\nbatch_max = 2\nsession = "step"\nsession_max_context = 0.5\nsession_max_steps = 3\n')
    queue.load_cfg(state)
    assert queue.CFG == {"batch_max": 2, "session": "step", "session_max_context": 0.5, "session_max_steps": 3, "small_builder": False}
    (state / "harness.toml").write_text('[queue]\nsession_max_step = 3\n')
    with pytest.raises(ValueError, match="session_max_step"):
        queue.load_cfg(state)
    (state / "harness.toml").write_text('[queue]\nsession = "everywhere"\n')
    with pytest.raises(ValueError, match="session"):
        queue.load_cfg(state)


def test_parts_the_worker_left_are_requeued_alone_as_the_lanes_next_step(state):
    add(state, "s1", "a", 7)
    add(state, "s2", "b", 9)
    add(state, "s3", "c", 10)
    queue.add("m1", "/w/m1", "s9", str(state / "bd"), [11], batch=True, alone=True)
    fake = Fake()
    row = fake.row
    fake.row = lambda lane: ({**r, "left": [{"part": 2, "why": "needs a design call"}]} if (r := row(lane)) and lane["cursor"] == 0 else r)
    fake.procs.row = fake.row
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    by = {s["step"]: s for s in steps()}
    assert by["s1"]["state"] == "landed" and by["s1"]["issues"] == [7, 10], "the landed step names only the parts that were done"
    left = by["s1-left"]
    assert left["issues"] == [9] and left["state"] in ("landed", "queued")
    assert left["part_base"] == by["s1"]["head"], "#9181: the left part's range starts at the head the part before it landed at"
    text = Path(left["brief"]).read_text()
    assert "brief b" in text and "brief a" not in text and "brief c" not in text
    assert "design call" not in text, "the worker's reason is not in the brief the inliner reads"
    assert any("needs a design call" in r.get("detail", "") for r in journal.read() if r.get("step") == "s1-left"), "it is in the journal row"
    assert [s["step"] for s in steps()][:2] == ["s1", "s1-left"]


def two_steps(state):
    queue.add("m1", "/w/m1", "s1", str(state / "ba"), [7])
    queue.add("m1", "/w/m1", "s2", str(state / "bb"), [8])


def run_two(state, row_extra=None, model=""):
    two_steps(state)
    fake = Fake()
    fake.procs.model_of = lambda lane: model
    if row_extra is not None:
        fake.row = lambda lane: {"moved": True, **row_extra} if lane["seq"] in fake.seqs else None
        fake.procs.row = fake.row
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    return fake


def session_rows():
    return [(r["step"], r["state"], r["detail"]) for r in journal.read() if r.get("event") == "queue" and r.get("state", "").startswith("session-")]


def test_the_next_brief_goes_into_the_same_session_and_one_row_says_why(state):
    fake = run_two(state)
    assert len(fake.starts) == 1 and fake.sent == ["brief b"]
    assert session_rows() == [("s1", "session-kept", "step 1 of at most 5 in this session; context unknown")]
    assert steps()[1]["session"] == "kept" and steps()[0]["session"] == "fresh"


@pytest.mark.parametrize("cfg,extra,why", [
    ({"session": "step"}, None, "session = step"),
    ({}, {"context": 150000, "window": 200000}, "context 75% is over 70%"),
    ({"session_max_steps": 1}, None, "5 steps"),
    ({}, {"model": "opus", "context": 10, "window": 200000}, "model changed"),
])
def test_a_fresh_session_starts_when_the_reason_holds(state, cfg, extra, why, monkeypatch):
    queue.CFG.update(cfg)
    if "session_max_steps" in cfg:
        why = "1 steps"
    fake = run_two(state, extra, model="sonnet" if extra and "model" in extra else "")
    assert len(fake.starts) == 2 and fake.sent == []
    ((step, kind, detail),) = session_rows()
    assert (step, kind) == ("s1", "session-fresh") and why in detail
    assert steps()[1]["session"] == "fresh"


def test_a_gone_session_is_a_fresh_one_with_its_own_row(state):
    two_steps(state)
    fake = Fake()
    fake.alive_now = True
    orig = fake.chain

    def chain(lane, step, stage):
        r = orig(lane, step, stage)
        fake.alive_now = False
        return r
    fake.procs.chain = chain
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert any(k == "session-fresh" and "gone" in d for _, k, d in session_rows())


def test_the_lanes_steps_on_the_console_carry_their_parts_and_session(state):
    add(state, "s1", "a", 7)
    add(state, "s2", "b", 9)
    lanes = queue.load()
    lanes[0]["steps"][0]["session"] = "kept"
    got = console.steps_on_origin(lanes[0], "f" * 40)
    assert got[0]["parts"] == [7, 9] and got[0]["session"] == "kept"


def test_a_part_number_the_brief_lacks_blocks_the_step_before_anything_is_checked_or_landed(state):
    add(state, "s1", "a", 7)
    fake = Fake()
    row = fake.row
    fake.row = lambda lane: ({**r, "left": [{"part": 1, "why": "x"}]} if (r := row(lane)) else r)
    fake.procs.row = fake.row
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert steps()[0]["state"] == "blocked" and "does not have" in steps()[0]["why"]
    assert fake.landed_calls == [], "nothing was landed or pushed"


def test_a_managed_lanes_worker_is_stopped_when_its_last_step_lands(state):
    add(state, "s1", "a", 7)
    lanes = queue.load()
    lanes[0]["fresh"] = True
    queue.save(lanes)
    fake = Fake()
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert steps()[0]["state"] == "landed"
    handles = {"m1": "h"}
    lane = queue.load()[0]
    lane["cursor"] = len(lane["steps"])
    queue.end_session(lane, lane["steps"][0], handles, fake.procs)
    assert handles == {} and fake.stops.count("m1") >= 1 and lane["feed"] == ""


def test_a_join_after_the_tick_marked_the_step_sent_becomes_a_new_step(state):
    add(state, "s1", "a", 7)
    held = queue.load()[0]  # the tick's copy
    assert queue.claim(held, held["steps"][0])
    add(state, "s2", "b", 9)
    assert [(s["step"], s["state"], s["issues"]) for s in steps()] == [("s1", "sent", [7]), ("s2", "queued", [9])]
    assert Path(steps()[0]["brief"]).read_text() == "brief a"



def test_a_landed_steps_session_whose_watcher_ended_is_a_fresh_start_with_no_watcher_and_no_alert(state):
    """2026-11-26 20:24, alert runner-soak-soak-5-2076: soak-4 landed past its DONE with its watcher ended. The session is gone for
    the loop (a new watcher would read the old DONE on screen), so the next step starts fresh; its start closes the landed step's
    window (test_lane_role), with no alert."""
    two_steps(state)
    fake = Fake()
    orig = fake.chain
    attached = []

    def chain(lane, step, stage):
        fake.alive_now = False
        return orig(lane, step, stage)
    fake.procs.chain = chain
    fake.procs.live_windows = lambda lane: ["@56"]
    fake.procs.attach = lambda lane, s, w: attached.append(w) or "watcher"
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert attached == [] and [s[1] for s in fake.starts] == ["s1", "s2"]
    assert any(k == "session-fresh" and "gone" in d for _st, k, d in session_rows())
    assert not [r for r in journal.read() if r.get("event") == "alert"]


def test_a_session_on_builder_code_the_land_branch_moved_past_ends_with_its_step_and_one_engine_landing_keeps_it(state):
    """Owner 2026-11-27: app-bugs ran its afternoon steps on pinned-eb47c8f's builder code, hours old. A step boundary with the
    builder's own code moved starts the next step fresh, on the current pin."""
    two_steps(state)
    fake = Fake()
    fake.procs.builder_moved = lambda lane: "the builder code moved: the session runs pinned-eb47c8f, the land branch is at cb39c90fb"
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    ((step, kind, detail),) = session_rows()
    assert (step, kind) == ("s1", "session-fresh") and "pinned-eb47c8f" in detail and len(fake.starts) == 2
    journal.STATE.joinpath("journal.jsonl").unlink()
    queue.save([])
    fake = run_two(state)  # builder_moved says "" (an engine-only landing): the session is kept
    assert [k for _, k, _ in session_rows()] == ["session-kept"]


def test_a_step_sums_usd_seconds_and_turns_over_its_attempts_and_keeps_the_first_tokens_first(state):
    """local.report.cost-per-landing-by-step: a send-back's second DONE adds to the first one's cost; tokens_first stays the first attempt's."""
    queue.add("m1", "/w/m1", "s1", str(state / "ba"), [7])
    lanes = queue.load()
    lanes[0]["steps"][0].update(usd=1.0, seconds=60, turns=4, tokens_first=111)
    queue.save(lanes)
    run_two_row = {"usd": 0.5, "seconds": 30, "turns": 2, "tokens_first": 999}
    fake = Fake()
    fake.row = lambda lane: {"moved": True, **run_two_row} if lane["seq"] in fake.seqs else None
    fake.procs.row = fake.row
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    (s,) = steps()
    assert (s["usd"], s["seconds"], s["turns"], s["tokens_first"]) == (1.5, 90, 6, 111)


def _sized(state, first, second):
    two_steps(state)
    lanes = queue.load()
    lanes[0]["steps"][0]["sized"], lanes[0]["steps"][1]["sized"] = first, second
    queue.save(lanes)
    fake = Fake()
    fake.procs.model_of = lambda lane: ""
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    return fake


def test_a_sized_step_on_the_model_the_live_session_runs_keeps_that_session(state):
    """#9190: a sized step whose wanted model equals the running one no longer kills the lane's session."""
    fake = _sized(state, "sonnet", "sonnet")
    assert len(fake.starts) == 1 and fake.sent == ["brief b"], "the second step went into the live session"
    assert not any(k == "session-fresh" for _, k, _ in session_rows())


def test_a_sized_step_on_another_model_still_gets_a_session_of_its_own(state):
    fake = _sized(state, "sonnet", "haiku")
    assert len(fake.starts) == 2
    assert any(k == "session-fresh" and "haiku" in d for _, k, d in session_rows())
