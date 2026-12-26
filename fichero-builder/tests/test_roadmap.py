"""local.roadmap.check and local.roadmap.questions, read from the one plan: milestones.txt (owner 2026-12-23, #8513/#8514)."""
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
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): milestones.txt is the order; a phase is a milestone.
    d = phases(["a", "b"], ["b", "z"])
    d["phases"].append({"id": "p0", "milestones": [], "planned": ["new-one"]})
    bad, notes = roadmap.check(d, in_order=["a", "b", "c"], parked=["z"], on_github={"a", "b"})
    assert "phase id 'p0' is used twice" in bad and "phase p0 has no exit" in bad
    assert "milestone 'b' is in 2 phases: p0, p1" in bad and "milestone 'c' (milestones.txt) is in no phase" in bad
    assert "phase p1: milestone 'z' is not on GitHub" in bad and not any("'z' is not in milestones.txt" in b for b in bad), "a parked one is listed"
    assert notes == ["phase p0 plans 'new-one', not yet a milestone in milestones.txt or on GitHub"]
    assert roadmap.check(phases(["a", "q"]), ["a"], [], None)[0] == ["phase p0: milestone 'q' is not in milestones.txt"]


def test_the_committed_roadmap_passes_against_the_committed_build_order():
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): milestones.txt is the order; a phase is a milestone.
    d = roadmap.load(REPO)
    ordered, parked = roadmap.build_order(REPO)
    bad, _ = roadmap.check(d, ordered, parked, on_github=None)
    assert bad == [] and roadmap.groups(d)["source-model"] == {"source-model"}
    assert [p["id"] for p in d["phases"]] == ordered and "Bugs - *" in parked
    from fichero_builder import target_milestones
    assert ordered == target_milestones.names(REPO), "one reader: the roadmap reads milestones.txt through target_milestones"


def test_build_order_and_load_read_the_milestones_file_with_its_parked_lines(tmp_path):
    """#8514: the same answers as the old build-order reader (ordered milestones, parked list), from milestones.txt."""
    (tmp_path / roadmap.ROADMAP).parent.mkdir(parents=True)
    (tmp_path / roadmap.ROADMAP).write_text("# header\n# parked: Bugs - *\n# parked: old\nfirst\nsecond\n")
    assert roadmap.build_order(tmp_path) == (["first", "second"], ["Bugs - *", "old"])
    assert roadmap.groups(roadmap.load(tmp_path)) == {"first": {"first"}, "second": {"second"}}
    assert roadmap.current(roadmap.load(tmp_path), {"first": 0, "second": 2}.get)["id"] == "second"
    with pytest.raises(roadmap.Missing):
        roadmap.load(tmp_path / "nowhere")


def test_the_current_phase_is_the_first_not_beside_with_open_issues():
    d = {"phases": [{"id": "b", "beside": True, "milestones": ["Builder"]}, {"id": "p1", "milestones": ["a"]}, {"id": "p2", "milestones": ["c"]}]}
    opened = {"Builder": 9, "a": 0, "c": 3}
    assert roadmap.current(d, opened.get)["id"] == "p2"
    opened["a"] = 1
    assert roadmap.current(d, opened.get)["id"] == "p1"


def test_questions_lists_the_unanswered_ones(tmp_path):
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): open questions live in each spec's `## Open questions`.
    (tmp_path / "docs/contributor_manual/specs/ui").mkdir(parents=True)
    (tmp_path / "docs/contributor_manual/specs/ui/a.md").write_text(
        "# A\n\n> Milestone: m1\n\n## Open questions\n\n1. **Answered** (owner): a\n2. b?\n- c?\n\n## Test matrix\n\n- not a question\n")
    qs = roadmap.questions(tmp_path)
    assert [q["question"] for q in qs] == ["b?", "c?"] and qs[0]["milestone"] == "m1" and qs[0]["id"] == "ui/a.md:2"
    assert len(roadmap.questions(tmp_path, False)) == 3


def test_with_no_pyyaml_the_verbs_refuse_with_a_row_not_a_traceback(tmp_path, monkeypatch, capsys):
    from fichero_builder import __main__ as cli
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda name, *a, **k: (_ for _ in ()).throw(ImportError(name)) if name == "yaml" else real(name, *a, **k))
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr("sys.argv", ["builder", "roadmap", "areas", "--root", str(REPO), "--state", str(tmp_path)])  # code-areas.yaml needs PyYAML
    assert cli.main() == 2 and "REFUSED: PyYAML is not installed" in capsys.readouterr().out
    assert [r["ok"] for r in journal.read() if r.get("event") == "roadmap"] == [False]


def test_from_roadmap_takes_the_current_phases_lanes_keeps_hand_named_ones_and_caps_the_workers(tmp_path, monkeypatch):
    """local.loop.from-roadmap: the current milestone's lane, [loop].only's hand-named lanes and owner-bugs; no phase lane cap."""
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): milestones.txt is the order; a phase is a milestone.
    from fichero_builder import queue
    monkeypatch.setattr(journal, "STATE", tmp_path)
    for k, v in (("PHASE", {}), ("LANES_CAP", [0]), ("ONLY", [()])):
        monkeypatch.setattr(queue, k, v)
    (tmp_path / roadmap.ROADMAP).parent.mkdir(parents=True)
    (tmp_path / roadmap.ROADMAP).write_text("a\nb\n")
    counts = {"a": 2, "b": 5}
    calls = []
    oc = lambda root: calls.append(1) or dict(counts)  # noqa: E731
    cfg = {"from_roadmap": True, "only": ["hand-lane"]}
    queue.from_roadmap(tmp_path, cfg, now=1000.0, open_counts=oc)
    assert queue.ONLY[0] == ("a", "hand-lane", "owner-bugs") and queue.LANES_CAP[0] == 0, "the first open milestone's own lane"
    counts["a"] = 0
    queue.from_roadmap(tmp_path, cfg, now=1000.0 + queue.ROADMAP_S - 1, open_counts=oc)
    assert len(calls) == 1 and queue.ONLY[0][0] == "a", "GitHub is asked at most every ROADMAP_S"
    queue.from_roadmap(tmp_path, cfg, now=1000.0 + queue.ROADMAP_S, open_counts=oc)
    assert queue.ONLY[0] == ("b", "hand-lane", "owner-bugs") and queue.LANES_CAP[0] == 0, "a has no open issues: b"
    assert [r["phase"] for r in journal.read() if r.get("state") == "phase"] == ["a", "b"]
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
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): milestones.txt is the order; a phase is a milestone.
    (tmp_path / roadmap.ROADMAP).parent.mkdir(parents=True)
    (tmp_path / roadmap.ROADMAP).write_text("a\n")
    monkeypatch.setattr(queue, "load", lambda: [_lane("kg", ["queued"])])
    queue.from_roadmap(tmp_path, {"from_roadmap": True, "rotate": ["kg"]}, now=1.0, open_counts=lambda root: {"a": 3})
    assert queue.ONLY[0] == ("a", "kg", "owner-bugs"), "the rotating lanes are [loop].rotate in harness.toml"
    (tmp_path / "harness.toml").write_text("")
    monkeypatch.setattr(triage, "build_order", lambda root: ([("b", "x.md"), ("a", "a.md")], []))
    asked = []
    monkeypatch.setattr(milestone, "list_issues", lambda title, **k: asked.append(title) or [])
    queue.next_in_order(tmp_path, set())
    assert asked == ["a"], "b has a spec and issues may wait, but it is not in the phase"


def test_the_check_refuses_a_phase_that_lists_its_milestones_out_of_build_order():
    """milestones.txt is the only milestone order: a phase names milestones, and never in another order."""
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): milestones.txt is the order; a phase is a milestone.
    bad, _ = roadmap.check(phases(["b", "z", "a"], ["c"]), in_order=["a", "b", "c"], parked=["z"], on_github=None)
    assert bad == ["phase p0 lists 'a' after 'b': milestones.txt puts it before"], "a parked milestone has no place in the order"
    assert roadmap.check(phases(["a", "c"], ["b"]), ["a", "b", "c"], [], None)[0] == [], "a phase is a release box: only each list's own order is judged"


def fake_repo(tmp_path):
    specs = tmp_path / "docs/contributor_manual/specs"
    (specs / "area").mkdir(parents=True)
    (specs / "milestones.txt").write_text("# parked: z\nm1\nm2\n")
    (specs / "area/a.md").write_text("> Milestone: m1\n\n- `a.one` **[GAP]** (#1) x\n- `a.two` [GAP] no issue\n- `a.three` [BROKEN] x\n- `a.four` [OK] x\n")
    (specs / "area/b.md").write_text("> Milestone: nowhere\n\n- `b.one` [OK] x\n")
    (specs / "area/c.md").write_text("> Milestone: m1\n\na second spec of m1\n")
    (specs / "area/d.md").write_text("no milestone line at all\n\n- `d.one` [OK] x\n")
    return tmp_path


def test_gaps_counts_each_break_of_the_chain(tmp_path):
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): milestones.txt is the order; a phase is a milestone.
    root = fake_repo(tmp_path)
    d = {"phases": [{"id": "p1", "exit": "x", "milestones": ["m1", "gone"], "planned": ["soon"], "lane_ids": ["lane-x"]}]}
    issues = [{"number": 1, "milestone": "m1", "title": "t", "body": "", "labels": []}, {"number": 2, "milestone": "m1", "title": "t", "body": "", "labels": []},
              {"number": 3, "milestone": "", "title": "t", "body": "", "labels": []}, {"number": 4, "milestone": "Bugs - app", "title": "t", "body": "", "labels": []}]
    g = roadmap.gaps(root, d, ["m1", "m2"], ["z"], {"m1", "m2"}, issues, [{"id": "other", "steps": []}])
    c = roadmap.report(g, [])["counts"]
    assert set(c) == set(roadmap.KINDS)
    assert g["spec-no-milestone"] == ["area/b.md: milestone 'nowhere' is not in milestones.txt", "area/d.md: no milestone header or TBD"]
    assert g["milestone-no-phase"] == ["m2 (milestones.txt)"]
    assert g["milestone-not-on-github"] == ["gone (phase p1)"] and c["milestone-planned-only"] == 1
    assert g["issue-no-milestone"] == ["#3"] and g["issue-no-behaviour"] == ["#2 (m1)"], "an ops bucket owes no behaviour"
    assert g["behaviour-no-issue"] == ["area/a.md: a.two [GAP] names no open issue", "area/a.md: a.three [BROKEN] names no open issue"]
    assert g["phase-milestone-no-lane"] == ["m1 (phase p1)", "gone (phase p1)"]


def test_a_milestone_with_a_lane_is_not_a_gap_and_unreadable_sources_are_unjudged(tmp_path):
    root = fake_repo(tmp_path)
    d = {"phases": [{"id": "p1", "exit": "x", "milestones": ["m1"]}]}
    issues = [{"number": 1, "milestone": "m1", "title": "t", "body": "", "labels": []}]
    assert roadmap.gaps(root, d, ["m1"], [], None, issues, [{"id": "m1", "steps": []}])["phase-milestone-no-lane"] == []
    g = roadmap.gaps(root, d, ["m1"], [], None, None, None)
    assert g["milestone-not-on-github"] == g["issue-no-milestone"] == g["phase-milestone-no-lane"] == []


def test_code_with_no_spec_is_a_gap_and_names_the_issue_title(tmp_path):
    (tmp_path / "docs/contributor_manual/specs").mkdir(parents=True)
    (tmp_path / "docs/contributor_manual/specs/a.md").write_text("# a\n")
    (tmp_path / "pkg/one").mkdir(parents=True), (tmp_path / "pkg/two").mkdir(), (tmp_path / "pkg/__pycache__").mkdir()
    (tmp_path / roadmap.CODE_AREAS).write_text("roots: [pkg]\nareas:\n  - {id: one, path: pkg/one, specs: [a.md]}\n  - {id: mcp, path: m, specs: []}\n  - {id: old, path: o, specs: [gone.md]}\n")
    g = roadmap.code_area_gaps(tmp_path)
    assert g["code-area-no-spec"] == ["mcp (m)", "old (o) names a missing spec"] and g["code-area-unmapped"] == ["pkg/two"]
    assert roadmap.area_issue_titles(tmp_path) == ["Spec: mcp", "Spec: old"]
    (tmp_path / roadmap.CODE_AREAS).unlink()
    assert roadmap.code_area_gaps(tmp_path)["code-area-unmapped"] == [f"{roadmap.CODE_AREAS} is missing"]


def test_the_committed_code_areas_name_real_paths_and_cover_every_directory():
    g = roadmap.code_area_gaps(REPO)
    assert g["code-area-unmapped"] == []
    assert all((REPO / a["path"]).exists() for a in roadmap._yaml(REPO / roadmap.CODE_AREAS)["areas"])
    assert "Spec: mcp-server" in roadmap.area_issue_titles(REPO)
