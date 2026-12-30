"""#8654 (Step 25.5): the builder grooms one milestone ahead and matches its issues to the spec's steps."""
from fichero_builder import groom, journal

SPEC = """# S
> **Status: APPROVED**
> Milestone: ms-b

## Build order

### Stage 1 — x

#### Step 1.1 — First
- Behaviours: `a.b`

#### Step 1.2 — Second
- Behaviours: `a.c`

#### Step 1.3 — Third
- Behaviours: `a.d`
"""


def issue(n, title, *labels, state="open"):
    return {"number": n, "title": title, "labels": ["spec:s", *labels], "blocked_by": [], "files": [], "state": state}


STEPS = [{"id": f"1.{k}", "title": t, "stage": "1", "fields": {"Behaviours": b}, "depends": []} for k, t, b in
         ((1, "First", "`a.b`"), (2, "Second", "`a.c`"), (3, "Third", "`a.d`"))]


def test_groom_runs_one_milestone_ahead():
    titles = ["m1", "m2", "m3"]
    assert groom.ahead_of(titles, {"m1": 2, "m2": 5, "m3": 1}) == "m2"
    assert groom.ahead_of(titles, {"m1": 0, "m2": 5, "m3": 1}) == "m3"  # the front is the first with an open issue
    assert groom.ahead_of(titles, {"m3": 1}) is None  # the front is the last
    assert groom.ahead_of(titles, {"m1": 1, "m2": 0}) is None and groom.ahead_of(titles, {}) is None
    assert groom.kind("m2") == "groom-m2"


def test_groom_matches_issues_to_steps():
    issues = [issue(1, "s Step 1.1: First", "step:1.1"), issue(2, "s Step 1.2: Second"), issue(3, "A loose bug"),
              issue(4, "s Step 9.9: gone", "step:9.9"), issue(5, "s Step 1.1: First", "step:1.1"), issue(6, "Parent", "spec-parent")]
    m = groom.match(issues, STEPS)
    assert m["labelled"] == {1: "1.1", 5: "1.1"} and m["hinted"] == {2: "1.2"} and m["ask"] == [3]
    assert m["spec_edit"] == [{"number": 4, "step": "9.9"}] and m["no_issue"] == ["1.3"]
    assert m["duplicates"] == [[1, 5]]


def test_a_step_the_spec_marks_done_is_a_done_check_with_its_evidence_and_never_a_missing_issue():
    m = groom.match([issue(1, "s Step 1.1: First", "step:1.1")], STEPS, {"1.1": "a.b [OK] test_x", "1.3": "a.d [OK]"})
    assert m["done_check"] == [{"number": 1, "step": "1.1", "evidence": "a.b [OK] test_x"}] and m["no_issue"] == ["1.2"]


def test_the_models_answers_are_read_and_a_wrong_one_is_a_fault():
    text = groom.brief("m2", "s", STEPS, [issue(3, "A loose bug"), issue(7, "Other")])
    assert "- 1.2 Second" in text and "- #3 A loose bug" in text
    labels, none, faults = groom.read_answers("#3 -> 1.2\n#7 -> none\n#8 -> 1.1\n#3 -> 4.4", STEPS, [3, 7, 9])
    assert labels == {3: "1.2"} and none == [7]
    assert faults == ["#8 was not asked", "#3 -> 4.4: no such step"] + ["#9 has no answer"]


def test_a_round_grooms_the_milestone_ahead_and_journals_one_row(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    spec = tmp_path / "s.md"
    spec.write_text(SPEC)
    from fichero_builder import waves

    by = {"m1": [issue(1, "front", "step:1.1")], "m2": [issue(2, "s Step 1.2: Second"), issue(3, "A loose bug")]}
    monkeypatch.setattr(waves, "open_milestone_titles", lambda c: ["m1", "m2"])
    monkeypatch.setattr(waves, "read_milestone", lambda t, c=None: by[t])
    row = groom.run_groom(tmp_path, object(), spec_path_of=lambda root, slug: spec)
    assert row["milestone"] == "m2" and row["hinted"] == {2: "1.2"} and row["ask"] == [3] and row["no_issue"] == ["1.1", "1.3"]
    assert "- #3 A loose bug" in (tmp_path / "groom" / "groom-m2.txt").read_text()
    assert [r["state"] for r in journal.read() if r["event"] == "groom"] == ["round"]


def test_groom_runs_one_milestone_ahead_and_matches_issues_to_steps(tmp_path, monkeypatch):
    """The step's Done-when: the ahead milestone is chosen, then its issues are matched against the spec."""
    test_a_round_grooms_the_milestone_ahead_and_journals_one_row(tmp_path, monkeypatch)
    test_groom_runs_one_milestone_ahead()
    test_groom_matches_issues_to_steps()


def test_a_groom_step_writes_the_sweep_tsv_and_the_gaps_file_from_an_issues_json_and_changes_no_issue(tmp_path):
    import json
    issues = [issue(1, "s Step 1.1: First", "step:1.1"), issue(2, "First again", "step:1.1"),
              issue(3, "Third", "step:1.3"), issue(4, "A loose bug"), issue(5, "Gone", "step:9.9")]
    src = tmp_path / "issues.json"
    src.write_text(json.dumps(issues))
    out = groom.write_sweep("m2", groom.read_issues(src), STEPS, tmp_path / "o", {"1.3": "a.d [OK] test_x"})
    rows = {r[0]: r for r in (ln.split("\t") for ln in out["sweep"].read_text().splitlines()[1:])}
    assert rows["2"][2] == "FOLD" and rows["2"][4] == "into #1"
    assert rows["3"][2] == "DONE" and "test_x" in rows["3"][4]
    assert rows["4"][2] == "KEEP" and rows["5"][2] == "KEEP"
    gaps = out["gaps"].read_text()
    assert "#5: step 9.9 is not in the spec" in gaps and "step 1.2: no issue" in gaps and "#4: no step names it" in gaps
    assert out["sweep"].name == "groom-m2.tsv" and out["gaps"].name == "groom-m2.gaps.txt"
