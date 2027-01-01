"""Step 25.4 wb-8653: the builder feeds its wave lanes from the plan, in build order (the outside script's job, moved in).

Fake plan, fake queue and fake GitHub: no network. The rules are in waves.feed; the round is waves.run_feed."""

from pathlib import Path

from fichero_builder import journal, waves


def lane(lane_id, steps=(), cursor=0):
    return {"id": lane_id, "worktree": f"/wt/{lane_id}", "cursor": cursor, "steps": list(steps)}


def step(issues, state="landed"):
    return {"step": f"wb-{issues[0]}", "issues": list(issues), "state": state}


def test_a_hungry_lane_takes_the_first_handout_issue_and_the_rest_are_held():
    r = waves.feed([5, 6], [lane("wave-builder-1")], {}, {})
    assert r["assigned"] == [("wave-builder-1", 5)]
    assert r["held"] == [(6, "no hungry wave lane")]


def test_a_lane_with_a_live_step_at_or_after_its_cursor_is_not_hungry():
    busy = lane("wave-builder-1", [step([4], "landed"), step([9], "queued")], cursor=1)
    assert waves.feed([5], [busy], {}, {})["assigned"] == []


def test_a_parked_step_still_takes_its_issue():
    parked = lane("wave-builder-2", [step([5], "parked")])
    r = waves.feed([5, 6], [parked], {}, {})
    assert all(n != 5 for _, n in r["assigned"])
    assert (5, "taken by wave-builder-2") in r["held"]


def test_a_landed_or_dropped_step_does_not_take_its_issue():
    done = lane("wave-builder-2", [step([5], "landed"), step([6], "dropped")])
    r = waves.feed([5, 6], [done, lane("wave-builder-1")], {}, {})
    assert r["assigned"] == [("wave-builder-2", 5), ("wave-builder-1", 6)]
    assert not any(why.startswith("taken") for _, why in r["held"])


def test_a_file_held_by_another_lanes_live_step_is_not_handed_out_and_overlap_is_serialised():
    holder = lane("wave-builder-2", [step([7], "train")])
    files = {5: {"x.py"}, 6: {"x.py"}, 7: {"x.py"}}
    r = waves.feed([5, 6], [holder, lane("wave-builder-1")], files, {})
    assert r["assigned"] == []
    assert {n for n, _ in r["held"]} == {5, 6}


def test_within_one_round_two_lanes_never_take_overlapping_files():
    files = {5: {"x.py"}, 6: {"x.py"}}
    r = waves.feed([5, 6], [lane("wave-builder-1"), lane("wave-builder-2")], files, {})
    assert r["assigned"] == [("wave-builder-1", 5)]


def test_a_lane_prefers_the_issue_naming_its_own_files():
    own = lane("wave-builder-1", [step([4], "landed")])
    r = waves.feed([5, 6], [own], {4: {"y.py"}, 5: {"x.py"}, 6: {"y.py"}}, {})
    assert r["assigned"] == [("wave-builder-1", 6)]


def test_then_the_issue_in_the_lanes_spec():
    own = lane("wave-builder-1", [step([4], "landed")])
    r = waves.feed([5, 6], [own], {}, {4: "b", 5: "a", 6: "b"})
    assert r["assigned"] == [("wave-builder-1", 6)]


def test_then_the_next_in_order():
    r = waves.feed([5, 6], [lane("wave-builder-1")], {}, {5: "a", 6: "b"})
    assert r["assigned"] == [("wave-builder-1", 5)]


class FakeClient:
    def __init__(self, bodies):
        self.bodies = bodies

    def get(self, path, paginate=False):
        return {"body": self.bodies.get(int(path.rsplit("/", 1)[1]), "")}


class FakeQueue:
    def __init__(self, lanes):
        self._lanes = lanes
        self.added = []

    def load(self):
        return self._lanes

    def add(self, lane_id, worktree, step, brief, issues, **kw):
        self.added.append((lane_id, worktree, step, brief, issues))
        return step


def _fetch(n):
    return {"number": n, "title": f"t{n}", "body": {5: "Body five."}.get(n, ""), "comments": []}


def _cluster(issues, *, repo, branch, base, rules="", where=(), context=(), refs=None):
    return "\n".join([rules, *[f"#{i['number']} {i['body']}" for i in issues]])


def _issue(n, title, files=(), state="open"):
    return {"number": n, "title": title, "labels": [], "blocked_by": [], "files": list(files), "state": state, "spec": "a"}


def test_a_round_feeds_the_current_milestone_in_build_order_and_journals_each_row(tmp_path, monkeypatch):
    (tmp_path / "harness.toml").write_text('[brief]\nrules = """\nStanding rule for #N.\n"""\n')
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    rows = []
    monkeypatch.setattr(journal, "append", lambda *a, **k: rows.append(k))
    monkeypatch.setattr(waves, "open_milestone_titles", lambda client: ["M1", "M2"])
    monkeypatch.setattr(waves, "read_milestone", lambda title, client=None: {
        "M1": [_issue(5, "five", ["x.py"]), _issue(6, "six", ["y.py"]), _issue(7, "seven", ["z.py"], state="closed")],
        "M2": [_issue(9, "nine")],
    }[title])
    q = FakeQueue([lane("wave-builder-1", [step([3], "landed")], cursor=1), lane("wave-builder-2", [step([4], "train")]), lane("builder-x")])
    out = waves.run_feed(tmp_path, FakeClient({}), q, fetch=_fetch, cluster=_cluster)
    assert out["milestone"] == "M1"
    assert q.added == [("wave-builder-1", "/wt/wave-builder-1", "wb-5", q.added[0][3], [5])]
    brief = Path(q.added[0][3])  # queue.add takes the path of a brief file, never the text
    assert brief.is_file()
    text = brief.read_text()
    assert "Body five." in text and "Standing rule for #N." in text and "TEST TO SPEC" in text
    assert "S t a n" not in text, "the rules are one string, never joined character by character"
    assert any(r.get("state") == "handout" and r.get("issue") == 5 for r in rows)
    assert any(r.get("state") == "held" and r.get("issue") == 6 for r in rows)
    assert not any(r.get("issue") == 7 for r in rows)  # the closed issue is not handed out


def test_a_milestone_with_nothing_open_falls_through_to_the_next(tmp_path, monkeypatch):
    (tmp_path / "harness.toml").write_text("[brief]\nrules = \"\"\n")
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(journal, "append", lambda *a, **k: None)
    monkeypatch.setattr(waves, "open_milestone_titles", lambda client: ["M1", "M2"])
    monkeypatch.setattr(waves, "read_milestone", lambda title, client=None: {
        "M1": [_issue(7, "seven", state="closed")], "M2": [_issue(9, "nine")]}[title])
    q = FakeQueue([lane("wave-builder-1")])
    assert waves.run_feed(tmp_path, FakeClient({}), q, fetch=_fetch, cluster=_cluster)["milestone"] == "M2"
    assert [a[4] for a in q.added] == [[9]]


def test_current_fixes_is_fed_first_to_at_most_two_lanes_and_the_rest_of_the_lanes_go_on_in_build_order(tmp_path, monkeypatch):
    """`plan.waves.builder-runs-waves` (#9393): the open `current-fixes` milestone is fed before the build order, whatever its place in the
    milestone list, and takes at most two lanes a round; the third lane takes the build order."""
    (tmp_path / "harness.toml").write_text("[brief]\nrules = \"\"\n")
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(journal, "append", lambda *a, **k: None)
    monkeypatch.setattr(waves, "open_milestone_titles", lambda client: ["M1", "current-fixes"])
    monkeypatch.setattr(waves, "read_milestone", lambda title, client=None: {
        "M1": [_issue(5, "five"), _issue(6, "six")],
        "current-fixes": [_issue(20, "twenty"), _issue(21, "twenty-one"), _issue(22, "twenty-two")],
    }[title])
    q = FakeQueue([lane("wave-builder-1"), lane("wave-builder-2"), lane("wave-builder-3")])
    out = waves.run_feed(tmp_path, FakeClient({}), q, fetch=_fetch, cluster=_cluster)
    assert out["milestone"] == "current-fixes"
    assert [(a[0], a[4]) for a in q.added] == [("wave-builder-1", [20]), ("wave-builder-2", [21]), ("wave-builder-3", [5])]


def test_the_loop_runs_one_round_per_interval_on_its_own_thread_and_never_while_one_runs(tmp_path, monkeypatch):
    import threading
    from fichero_builder import queue

    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    ran = []
    monkeypatch.setattr(waves, "run_feed", lambda root, client, q: ran.append(root) or {})
    monkeypatch.setattr(waves, "GhClient", lambda: None)
    assert waves.when_due(tmp_path, every_s=0) is True
    for t in threading.enumerate():
        if t.name == "waves-feed":
            t.join(5)
    assert ran == [tmp_path]
    assert waves.when_due(tmp_path, every_s=3600) is False  # the marker is fresh: not due yet
    assert queue is not None



def test_the_loop_feeds_only_a_project_that_has_a_harness_toml_and_starts_no_round_elsewhere(tmp_path, monkeypatch):
    """The loop's tick (#8653): the feed reads the [brief] rules from harness.toml, so a root without one starts no round and
    reads no GitHub; a project root with one is fed when due."""
    import threading

    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    ran = []
    monkeypatch.setattr(waves, "run_feed", lambda root, client, q: ran.append(root) or {})
    monkeypatch.setattr(waves, "GhClient", lambda: None)
    bare = tmp_path / "bare"
    bare.mkdir()
    assert waves.loop_tick(bare, every_s=0) is False
    project = tmp_path / "project"
    project.mkdir()
    (project / "harness.toml").write_text("[brief]\nrules = []\n", encoding="utf-8")
    assert waves.loop_tick(project, every_s=0) is True
    for t in threading.enumerate():
        if t.name == "waves-feed":
            t.join(5)
    assert ran == [project]


def test_two_files_of_one_name_in_different_folders_do_not_hold_each_other_back(tmp_path, monkeypatch):
    (tmp_path / "harness.toml").write_text('[brief]\nrules = ""\n')
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(journal, "append", lambda *a, **k: None)
    monkeypatch.setattr(waves, "open_milestone_titles", lambda client: ["M1"])
    monkeypatch.setattr(waves, "read_milestone", lambda title, client=None: [_issue(5, "five", ["a/__init__.py"]), _issue(6, "six", ["b/__init__.py"])])
    q = FakeQueue([lane("wave-builder-1"), lane("wave-builder-2")])
    waves.run_feed(tmp_path, FakeClient({}), q, fetch=_fetch, cluster=_cluster)
    assert sorted(a[4][0] for a in q.added) == [5, 6]


def test_one_unreadable_issue_is_held_and_the_rest_of_the_round_is_still_queued(tmp_path, monkeypatch):
    (tmp_path / "harness.toml").write_text('[brief]\nrules = ""\n')
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    rows = []
    monkeypatch.setattr(journal, "append", lambda *a, **k: rows.append(k))
    monkeypatch.setattr(waves, "open_milestone_titles", lambda client: ["M1"])
    monkeypatch.setattr(waves, "read_milestone", lambda title, client=None: [_issue(5, "five", ["a.py"]), _issue(6, "six", ["b.py"])])

    def fetch(n):
        if n == 5:
            raise RuntimeError("gh could not read issues/5")
        return _fetch(n)

    q = FakeQueue([lane("wave-builder-1"), lane("wave-builder-2")])
    waves.run_feed(tmp_path, FakeClient({}), q, fetch=fetch, cluster=_cluster)
    assert [a[4] for a in q.added] == [[6]]
    assert any(r.get("state") == "held" and r.get("issue") == 5 and "could not read" in r.get("why", "") for r in rows)
    assert any(r.get("state") == "handout" and r.get("issue") == 6 for r in rows)
    assert not any(r.get("state") == "handout" and r.get("issue") == 5 for r in rows)


def test_while_a_live_step_edits_swift_a_python_only_issue_is_handed_out_before_a_swift_one():
    busy = lane("wave-builder-1", [step([1], "queued")])
    files = {1: {"App/A.swift"}, 5: {"App/B.swift"}, 6: {"engine/x.py"}}
    r = waves.feed([5, 6], [busy, lane("wave-builder-2")], files, {})
    assert r["assigned"] == [("wave-builder-2", 6)]
    idle = waves.feed([5, 6], [lane("wave-builder-2")], files, {})
    assert idle["assigned"] == [("wave-builder-2", 5)]


def test_a_parked_swift_step_does_not_make_swift_busy():
    parked = lane("wave-builder-1", [step([1], "parked")])
    files = {1: {"App/A.swift"}, 5: {"App/B.swift"}, 6: {"engine/x.py"}}
    r = waves.feed([5, 6], [parked, lane("wave-builder-2")], files, {})
    assert r["assigned"][0] == ("wave-builder-1", 5)
