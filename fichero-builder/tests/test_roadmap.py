"""local.roadmap.check and local.roadmap.questions (master plan 2026-11-28, section 10 step 2)."""
from __future__ import annotations

import builtins
from pathlib import Path

import pytest

pytest.importorskip("yaml")

from fichero_builder import journal, roadmap  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def phases(*ps):
    return {"phases": [{"id": f"p{n}", "exit": "x", "milestones": ms} for n, ms in enumerate(ps)]}


def test_the_check_refuses_each_kind_of_bad_roadmap_and_notes_planned_milestones():
    d = phases(["a", "b"], ["b", "z"])
    d["phases"].append({"id": "p0", "milestones": [], "planned": ["new-one"]})
    bad, notes = roadmap.check(d, in_order=["a", "b", "c"], parked=["z"], on_github={"a", "b"})
    assert "phase id 'p0' is used twice" in bad and "phase p0 has no exit" in bad
    assert "milestone 'b' is in 2 phases: p0, p1" in bad and "milestone 'c' (build-order.md, In order) is in no phase" in bad
    assert "phase p1: milestone 'z' is not on GitHub" in bad and not any("'z' is not in build-order" in b for b in bad), "a Parked one is in build-order"
    assert notes == ["phase p0 plans 'new-one', not yet a milestone in build-order.md or on GitHub"]
    assert roadmap.check(phases(["a", "q"]), ["a"], [], None)[0] == ["phase p0: milestone 'q' is not in build-order.md"]


def test_the_committed_roadmap_passes_against_the_committed_build_order():
    d = roadmap.load(REPO)
    bad, _ = roadmap.check(d, *roadmap.build_order(REPO), on_github=None)
    assert bad == [] and roadmap.groups(d)["phase-1"] >= {"source-model", "activity"}


def test_the_current_phase_is_the_first_not_beside_with_open_issues():
    d = {"phases": [{"id": "b", "beside": True, "milestones": ["Builder"]}, {"id": "p1", "milestones": ["a"]}, {"id": "p2", "milestones": ["c"]}]}
    opened = {"Builder": 9, "a": 0, "c": 3}
    assert roadmap.current(d, opened.get)["id"] == "p2"
    opened["a"] = 1
    assert roadmap.current(d, opened.get)["id"] == "p1"


def test_questions_lists_the_unanswered_ones(tmp_path):
    (tmp_path / roadmap.QUESTIONS).parent.mkdir(parents=True)
    (tmp_path / roadmap.QUESTIONS).write_text("questions:\n  - {id: 1, question: a, answer: yes}\n  - {id: 2, question: b, answer: null}\n  - {id: 3, question: c}\n")
    assert [q["id"] for q in roadmap.questions(tmp_path)] == [2, 3] and len(roadmap.questions(tmp_path, False)) == 3


def test_with_no_pyyaml_the_verbs_refuse_with_a_row_not_a_traceback(tmp_path, monkeypatch, capsys):
    from fichero_builder import __main__ as cli
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda name, *a, **k: (_ for _ in ()).throw(ImportError(name)) if name == "yaml" else real(name, *a, **k))
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr("sys.argv", ["builder", "roadmap", "questions", "--root", str(REPO), "--state", str(tmp_path)])
    assert cli.main() == 2 and "REFUSED: PyYAML is not installed" in capsys.readouterr().out
    assert [r["ok"] for r in journal.read() if r.get("event") == "roadmap"] == [False]


def test_from_roadmap_takes_the_current_phases_lanes_keeps_hand_named_ones_and_caps_the_workers(tmp_path, monkeypatch):
    """local.loop.from-roadmap: the current phase's lane ids, [loop].only's hand-named lanes and owner-bugs; its lanes plus the spec lane."""
    from fichero_builder import queue
    monkeypatch.setattr(journal, "STATE", tmp_path)
    for k, v in (("PHASE", {}), ("LANES_CAP", [0]), ("ONLY", [()])):
        monkeypatch.setattr(queue, k, v)
    (tmp_path / roadmap.ROADMAP).parent.mkdir(parents=True)
    (tmp_path / roadmap.ROADMAP).write_text("phases:\n  - {id: p1, exit: x, lanes: 6, lane_ids: [seg-draw, activity], milestones: [a]}\n"
                                            "  - {id: p2, exit: y, lanes: 4, lane_ids: [recipes], milestones: [b]}\n")
    counts = {"a": 2, "b": 5}
    calls = []
    oc = lambda root: calls.append(1) or dict(counts)  # noqa: E731
    cfg = {"from_roadmap": True, "only": ["hand-lane"]}
    queue.from_roadmap(tmp_path, cfg, now=1000.0, open_counts=oc)
    assert queue.ONLY[0] == ("seg-draw", "activity", "a", "hand-lane", "owner-bugs") and queue.LANES_CAP[0] == 7, "the milestone's own lane too"
    counts["a"] = 0
    queue.from_roadmap(tmp_path, cfg, now=1000.0 + queue.ROADMAP_S - 1, open_counts=oc)
    assert len(calls) == 1 and queue.ONLY[0][0] == "seg-draw", "GitHub is asked at most every ROADMAP_S"
    queue.from_roadmap(tmp_path, cfg, now=1000.0 + queue.ROADMAP_S, open_counts=oc)
    assert queue.ONLY[0] == ("recipes", "b", "hand-lane", "owner-bugs") and queue.LANES_CAP[0] == 5, "phase 1 has no open issues: phase 2"
    assert [r["phase"] for r in journal.read() if r.get("state") == "phase"] == ["p1", "p2"]
    queue.from_roadmap(tmp_path, {"only": ["hand-lane"]}, now=99999.0, open_counts=oc)
    assert queue.LANES_CAP[0] == 0, "the flag off: no cap, [loop].only as written"


def test_from_roadmap_with_no_answer_keeps_loop_only_with_one_row(tmp_path, monkeypatch):
    from fichero_builder import queue
    monkeypatch.setattr(journal, "STATE", tmp_path)
    for k, v in (("PHASE", {}), ("LANES_CAP", [0]), ("ONLY", [("hand-lane",)])):
        monkeypatch.setattr(queue, k, v)
    for n in range(3):
        queue.from_roadmap(tmp_path, {"from_roadmap": True, "only": ["hand-lane"]}, now=n * queue.ROADMAP_S, open_counts=lambda root: None)
    assert queue.ONLY[0] == ("hand-lane",) and queue.LANES_CAP[0] == 0
    assert len([r for r in journal.read() if r.get("state") == "roadmap-unread"]) == 1


def _lane(lid, states, cursor=None):
    steps = [{"step": str(n), "state": s} for n, s in enumerate(states)]
    return {"id": lid, "steps": steps, "cursor": cursor if cursor is not None else next((n for n, s in enumerate(states) if s != "landed"), len(states))}


def test_the_rotating_slot_passes_on_when_its_lane_lands_a_step_runs_out_or_blocks(tmp_path, monkeypatch):
    """Owner 2026-11-28: one slot rotates through KG, canvas-organize and read-any-hand, so none is forgotten."""
    from fichero_builder import queue
    monkeypatch.setattr(journal, "STATE", tmp_path)
    order = ("kg", "canvas", "rah")
    lanes = [_lane("kg", ["sent", "queued"]), _lane("canvas", ["queued"]), _lane("rah", ["landed", "queued"])]
    assert queue.rotation(order, lanes) == "kg"
    assert queue.rotation(order, lanes) == "kg", "kg keeps it while its step is out"
    lanes[0] = _lane("kg", ["landed", "queued"])
    assert queue.rotation(order, lanes) == "canvas", "kg landed a step: the next one's turn"
    lanes[1] = _lane("canvas", ["blocked"])
    assert queue.rotation(order, lanes) == "rah", "a blocked lane passes the slot on"
    lanes[2] = _lane("rah", ["landed", "landed"])
    assert queue.rotation(order, lanes) == "kg", "rah ran out of steps: round to kg, which has work"
    assert queue.rotation((), lanes) == "" and queue.rotation(order, [_lane("kg", ["landed"])]) == ""
    assert [r["lane"] for r in journal.read() if r.get("state") == "rotation"] == ["kg", "canvas", "rah", "kg"]


def test_the_rotating_lane_is_ticked_and_the_feed_takes_only_the_phases_milestones(tmp_path, monkeypatch):
    from fichero_builder import milestone, queue, triage
    monkeypatch.setattr(journal, "STATE", tmp_path)
    for k, v in (("PHASE", {}), ("LANES_CAP", [0]), ("ONLY", [()]), ("_SKIPPED", set())):
        monkeypatch.setattr(queue, k, v)
    (tmp_path / roadmap.ROADMAP).parent.mkdir(parents=True)
    (tmp_path / roadmap.ROADMAP).write_text("rotate: [kg]\nphases:\n  - {id: p1, exit: x, lanes: 6, lane_ids: [seg], milestones: [a]}\n")
    monkeypatch.setattr(queue, "load", lambda: [_lane("kg", ["queued"])])
    queue.from_roadmap(tmp_path, {"from_roadmap": True}, now=1.0, open_counts=lambda root: {"a": 3})
    assert queue.ONLY[0] == ("seg", "a", "kg", "owner-bugs")
    (tmp_path / "harness.toml").write_text("")
    monkeypatch.setattr(triage, "build_order", lambda root: ([("b", "x.md"), ("a", "a.md")], []))
    asked = []
    monkeypatch.setattr(milestone, "list_issues", lambda title, **k: asked.append(title) or [])
    queue.next_in_order(tmp_path, set())
    assert asked == ["a"], "b has a spec and issues may wait, but it is not in the phase"


def test_the_check_refuses_a_phase_that_lists_its_milestones_out_of_build_order():
    """build-order.md is the only milestone order: a phase names milestones, and never in another order."""
    bad, _ = roadmap.check(phases(["b", "z", "a"], ["c"]), in_order=["a", "b", "c"], parked=["z"], on_github=None)
    assert bad == ["phase p0 lists 'a' after 'b': build-order.md puts it before"], "a Parked milestone has no place in the order"
    assert roadmap.check(phases(["a", "c"], ["b"]), ["a", "b", "c"], [], None)[0] == [], "a phase is a release box: only each list's own order is judged"
