"""Step 25.4 (#8653): the read-only wave planner, on fake data."""
from fichero_builder import waves


def iss(n, step=None, spec="a", blocked=(), files=(), extra=(), state="open"):
    labels = list(extra) + ([f"step:{step}"] if step else []) + ([f"spec:{spec}"] if spec else [])
    return {"number": n, "title": f"t{n}", "labels": labels, "blocked_by": list(blocked), "files": list(files), "state": state}


def test_a_written_spec_is_built_wave_by_wave():
    issues = [iss(1, "1.1"), iss(2, "1.2"), iss(3, "2.1"), iss(4, "3.1")]
    p = waves.plan(issues, workers=10)
    assert p["handout"] == [1, 2]
    assert {"number": 3, "reason": "wave 1 not done"} in p["waiting"]


def test_the_next_wave_is_fed_when_the_last_is_landed():
    issues = [iss(1, "1.1", state="closed"), iss(2, "1.2", state="closed"), iss(3, "2.1"), iss(4, "3.1")]
    assert waves.plan(issues, workers=10)["handout"] == [3]


def test_tracks_run_in_parallel():
    issues = [iss(1, "1.1", spec="a"), iss(2, "2.1", spec="a"), iss(3, "1.1", spec="b"), iss(4, "1.2", spec="b")]
    p = waves.plan(issues, workers=10)
    assert p["handout"] == [1, 3, 4]
    assert [t["spec"] for t in p["tracks"]] == ["a", "b"]


def test_step_issue_without_spec_label_joins_the_main_spec():
    issues = [iss(1, "1.1", spec="main"), iss(2, "1.2", spec=""), iss(3, "2.1", spec="main")]
    p = waves.plan(issues, workers=10)
    assert p["handout"] == [1, 2] and len(p["tracks"]) == 1


def test_blocked_by_waits():
    p = waves.plan([iss(1, "1.1"), iss(2, "1.2", blocked=[1])], workers=10)
    assert p["handout"] == [1]
    assert p["waiting"] == [{"number": 2, "reason": "blocked-by #1"}]


def test_overlapping_files_are_serialised():
    issues = [iss(1, "1.1", files=["x/a.py"]), iss(2, "1.2", files=["x/a.py", "x/b.py"]), iss(3, "1.3", files=["x/c.py"])]
    p = waves.plan(issues, workers=10)
    assert p["handout"] == [1, 3]
    assert p["waiting"][0]["reason"].startswith("file overlap with #1")


def test_a_file_held_by_a_running_step_blocks_overlap_and_held_is_not_handed_out_again():
    issues = [iss(1, "1.1", files=["x/a.py"]), iss(2, "1.2", files=["x/a.py"]), iss(3, "1.3")]
    p = waves.plan(issues, workers=10, held={1})
    assert p["handout"] == [3]
    assert p["waiting"][0]["reason"].startswith("file overlap with #1")


def test_standing_spec_parent_and_needs_spec_are_never_handed_out():
    issues = [iss(1, None, extra=["standing"]), iss(2, None, extra=["spec-parent"]), iss(3, None, extra=["needs-spec"]), iss(4, None)]
    p = waves.plan(issues, workers=10)
    assert p["handout"] == [4]
    assert p["waiting"] == [{"number": 3, "reason": "needs-spec"}]


def test_a_stepless_bug_runs_at_any_time():
    issues = [iss(9, None, spec=""), iss(1, "1.1"), iss(2, "2.1", blocked=[1])]
    p = waves.plan(issues, workers=10)
    assert p["handout"] == [9, 1]


def test_the_cap_is_respected_in_order():
    issues = [iss(5, "1.1", spec="b"), iss(4, "1.2", spec="a"), iss(3, "1.1", spec="a"), iss(9, None, spec="")]
    p = waves.plan(issues, workers=3)
    assert p["handout"] == [9, 3, 4]  # bugs, then track a by step, then b
    assert p["waiting"] == [{"number": 5, "reason": "no free worker"}]


def test_simulate_reaches_the_end_on_a_small_milestone():
    issues = [iss(1, "1.1"), iss(2, "1.2"), iss(3, "2.1", blocked=[1]), iss(4, "3.1", files=["f.py"]), iss(5, "3.2", files=["f.py"])]
    s = waves.simulate(issues, workers=2, minutes_per_step=30)
    assert [r["started"] for r in s["rounds"]] == [[1, 2], [3], [4], [5]]
    assert s["never"] == [] and s["minutes"] == 120
    assert s["rounds"][2]["waiting"] == [{"number": 5, "reason": "file overlap with #4 (f.py)"}]


def test_simulate_reports_a_cycle_and_a_blocker_that_never_lands_as_never_starts():
    issues = [iss(1, None, spec="", blocked=[2]), iss(2, None, spec="", blocked=[1]), iss(3, None, spec="", blocked=[5]),
              iss(4, None, spec=""), iss(5, None, spec="", extra=["needs-spec"])]
    s = waves.simulate(issues, workers=5)
    assert s["rounds"][0]["started"] == [4]
    never = {w["number"]: w["reason"] for w in s["never"]}
    assert never[1].startswith("cycle:") and never[2].startswith("cycle:") and never[3] == "blocked-by #5" and never[5] == "needs-spec"


def test_a_blocker_outside_the_open_set_is_satisfied():
    p = waves.plan([iss(1, "1.1", blocked=[6589])], workers=5)
    assert p["handout"] == [1]


def test_simulate_keeps_going_while_steps_are_in_flight():
    # one worker: round 2 can start nothing until #1 lands, yet the run must go on to the end
    s = waves.simulate([iss(1, "1.1"), iss(2, "1.2"), iss(3, "2.1")], workers=1, minutes_per_step=30)
    assert [r["started"] for r in s["rounds"]] == [[1], [2], [3]] and s["minutes"] == 90 and s["never"] == []


def test_simulate_waits_for_a_held_step_to_land_before_its_dependents():
    s = waves.simulate([iss(1, "1.1"), iss(2, "2.1")], workers=3, minutes_per_step=30, held={1})
    assert [r["started"] for r in s["rounds"]] == [[2]] and s["rounds"][0]["minute"] == 30


def test_track_is_the_label_then_the_parents_spec_then_the_main_spec():
    parent = {"number": 50, "title": "Spec track: b", "labels": ["spec-parent", "spec:b"], "blocked_by": [], "files": [], "state": "open"}
    child = {**iss(1, "1.1", spec=""), "parent": 50}
    issues = [parent, child, iss(2, "1.1", spec="a"), iss(3, "1.1", spec="a"), iss(4, "1.1", spec="")]
    assert waves.track_map(issues) == {50: "b", 1: "b", 2: "a", 3: "a", 4: "a"}
    p = waves.plan(issues, workers=10)
    assert 50 not in p["handout"] and 50 not in [w["number"] for w in p["waiting"]]


class Fake:
    def __init__(self):
        self.calls = []

    def get(self, path, paginate=False):
        self.calls.append(path)
        if path.startswith("milestones"):
            return [{"number": 7, "title": "Builder"}]
        if path.startswith("issues?milestone=7"):
            return [{"number": 1, "title": "x", "labels": [{"name": "step:1.1"}], "body": "Files: `a/b.py`, `c.py` (new)"},
                    {"number": 2, "title": "pr", "labels": [], "pull_request": {}},
                    {"number": 3, "title": "y", "labels": [{"name": "step:1.2"}], "body": "Files: `old.py`"}]
        if "/sub_issues" in path:
            return []
        if path.endswith("blocked_by"):
            return [{"number": 1, "state": "open"}, {"number": 8, "state": "closed"}] if "/3/" in path else []
        if "/comments" in path:
            return [{"body": "Remaining: do it\nFiles: `new.py`"}] if "/3/" in path else []
        raise AssertionError(path)


def test_the_reader_builds_plain_data_from_rest_only():
    got = waves.read_milestone("Builder", Fake())
    assert [g["number"] for g in got] == [1, 3]
    assert got[0]["files"] == ["a/b.py", "c.py"]
    assert got[1]["blocked_by"] == [1] and got[1]["files"] == ["new.py"]


def test_the_cli_verb_prints_the_plan_and_changes_nothing(monkeypatch, capsys):
    from fichero_builder import __main__ as m

    monkeypatch.setattr(waves, "GhClient", lambda *a, **k: Fake())
    assert m.main(["waves", "plan", "--milestone", "Builder", "--workers", "2", "--simulate"]) == 0
    out = capsys.readouterr().out
    assert "hand out now" in out and "round 1" in out


def test_a_needs_spec_or_standing_issue_does_not_hold_its_wave():
    issues = [iss(1, "1.1"), iss(2, "1.2", extra=["needs-spec"]), iss(3, "1.3", extra=["standing"]), iss(4, "2.1")]
    assert waves.plan(issues, workers=10)["handout"] == [1]
    issues[0]["state"] = "closed"
    p = waves.plan(issues, workers=10)
    assert p["handout"] == [4] and {"number": 2, "reason": "needs-spec"} in p["waiting"]
    s = waves.simulate(issues, workers=10)
    assert s["never"] == [{"number": 2, "reason": "needs-spec"}]


class _Milestones:
    def __init__(self, ms):
        self.ms = ms

    def get(self, path, paginate=False):
        return self.ms


def test_build_order_comes_from_the_milestone_description_not_its_number():
    from fichero_builder import waves
    ms = [{"number": 264, "title": "transport", "description": "Build order: 6."},
          {"number": 282, "title": "Builder", "description": "Spec x. Build order: 1"},
          {"number": 10, "title": "unordered", "description": ""},
          {"number": 324, "title": "remote", "description": "Build order: 2; after Builder"}]
    assert waves.open_milestone_titles(_Milestones(ms)) == ["Builder", "remote", "transport", "unordered"]
