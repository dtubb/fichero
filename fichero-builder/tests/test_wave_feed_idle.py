"""#9520: the wave feeder refills every idle lane by itself.

(1) a lane with no live or queued step gets the next unbuilt step, its dependencies queued first; (2) a head parked 30 minutes or more is
checked against the base, closed if landed, else moved aside; (3) a step whose `After` steps were never queued gets them queued ahead of it;
(4) the dry run says what it would do and why. Fake queue, fake GitHub, no network."""

from fichero_builder import journal, waves

NOW = 1_000_000.0


def lane(lane_id, steps=(), cursor=0):
    return {"id": lane_id, "worktree": f"/wt/{lane_id}", "cursor": cursor, "steps": list(steps)}


def step(issues, state="landed", age_s=0, name=None):
    return {"step": name or f"wb-{issues[0]}", "issues": list(issues), "state": state, "entered_at": NOW - age_s, "queued_at": NOW - age_s}


def issue(n, blocked_by=(), files=(), labels=(), state="open"):
    return {"number": n, "title": f"t{n}", "labels": list(labels), "blocked_by": list(blocked_by), "files": list(files), "state": state}


class FakeQueue:
    def __init__(self, lanes):
        self._lanes, self.added, self.landed_calls, self.moved = lanes, [], [], []

    def load(self):
        return self._lanes

    def add(self, lane_id, worktree, step, brief, issues, waits=None, **kw):
        self.added.append((lane_id, step, list(issues), list(waits or [])))
        return ""

    def landed(self, lane_id, step, sha, only=()):
        self.landed_calls.append((lane_id, step, sha))
        return ""

    def reorder(self, lane_id, step, action, to=None, why=""):
        self.moved.append((lane_id, step, action, to))
        return ""


def run(monkeypatch, tmp_path, issues, lanes, **kw):
    (tmp_path / "harness.toml").write_text('[brief]\nrules = ""\n')
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    rows = []
    monkeypatch.setattr(journal, "append", lambda *a, **k: rows.append(k))
    monkeypatch.setattr(waves, "open_milestone_titles", lambda client: ["M1"])
    monkeypatch.setattr(waves, "read_milestone", lambda title, client=None: issues)
    q = FakeQueue(lanes)
    fetch = lambda n: {"number": n, "title": f"t{n}", "body": "b", "comments": []}  # noqa: E731
    cluster = lambda issues, **k: "\n".join(f"#{i['number']}" for i in issues)  # noqa: E731
    out = waves.run_feed(tmp_path, None, q, fetch=fetch, cluster=cluster, now=NOW, **kw)
    return out, q, rows


def test_a_step_whose_after_steps_were_never_queued_gets_them_queued_ahead_of_it_on_the_idle_lane(monkeypatch, tmp_path):
    # #5 is blocked by #4; #4 sits in a later wave so the plan never hands it out. The chain goes to the lane, the blocker first.
    issues = [issue(4, labels=["step:2.1"]), issue(5, [4], labels=["step:1.2"])]
    out, q, _ = run(monkeypatch, tmp_path, issues, [lane("wave-builder-1")])
    assert [(a[1], a[3]) for a in q.added] == [("wb-4", []), ("wb-5", ["wb-4"])]


def test_an_idle_lane_takes_the_next_unbuilt_step_in_build_order(monkeypatch, tmp_path):
    issues = [issue(5), issue(6)]
    out, q, _ = run(monkeypatch, tmp_path, issues, [lane("wave-builder-1", [step([3])], cursor=1)])
    assert [a[:3] for a in q.added] == [("wave-builder-1", "wb-5", [5])]


def test_a_blocker_another_lane_already_holds_is_not_queued_again_and_its_dependent_waits(monkeypatch, tmp_path):
    issues = [issue(5, [4]), issue(4)]
    busy = lane("wave-builder-2", [step([4], "queued")])
    out, q, _ = run(monkeypatch, tmp_path, issues, [busy, lane("wave-builder-1")])
    assert q.added == []


def test_a_cycle_is_never_queued(monkeypatch, tmp_path):
    issues = [issue(5, [6]), issue(6, [5])]
    out, q, _ = run(monkeypatch, tmp_path, issues, [lane("wave-builder-1")])
    assert q.added == []
    assert out["idle"] and out["idle"][0][0] == "wave-builder-1"


def test_a_head_parked_30_minutes_and_landed_on_the_base_is_closed(monkeypatch, tmp_path):
    head = lane("wave-builder-1", [step([5], "parked", age_s=31 * 60), step([6], "queued")])
    out, q, _ = run(monkeypatch, tmp_path, [issue(7)], [head], base_has=lambda ln, s: "abc1234")
    assert q.landed_calls == [("wave-builder-1", "wb-5", "abc1234")]
    assert q.moved == []


def test_a_head_parked_30_minutes_and_not_on_the_base_is_moved_aside_so_the_lane_continues(monkeypatch, tmp_path):
    head = lane("wave-builder-1", [step([5], "parked", age_s=31 * 60), step([6], "queued")])
    out, q, _ = run(monkeypatch, tmp_path, [issue(7)], [head], base_has=lambda ln, s: "")
    assert q.moved == [("wave-builder-1", "wb-5", "move", 2)]
    assert q.landed_calls == []


def test_a_head_parked_less_than_30_minutes_is_left_alone(monkeypatch, tmp_path):
    head = lane("wave-builder-1", [step([5], "parked", age_s=10 * 60), step([6], "queued")])
    out, q, _ = run(monkeypatch, tmp_path, [issue(7)], [head], base_has=lambda ln, s: "abc1234")
    assert q.moved == [] and q.landed_calls == []


def test_a_parked_head_with_nothing_behind_it_is_not_moved_and_the_lane_is_fed(monkeypatch, tmp_path):
    head = lane("wave-builder-1", [step([5], "parked", age_s=40 * 60)])
    out, q, _ = run(monkeypatch, tmp_path, [issue(7)], [head], base_has=lambda ln, s: "")
    assert q.moved == []
    assert [a[2] for a in q.added] == [[7]]


def test_the_dry_run_writes_nothing_and_says_what_it_would_do_and_why(monkeypatch, tmp_path):
    issues = [issue(4, labels=["step:2.1"]), issue(5, [4], labels=["step:1.2"])]
    head = lane("wave-builder-2", [step([9], "parked", age_s=50 * 60), step([10], "queued")])
    out, q, rows = run(monkeypatch, tmp_path, issues, [lane("wave-builder-1"), head], base_has=lambda ln, s: "abc1234", dry=True)
    assert q.added == [] and q.landed_calls == [] and q.moved == [] and rows == []
    text = waves.format_feed(out)
    assert "would queue #4 on wave-builder-1" in text and "would queue #5 on wave-builder-1 after #4" in text
    assert "would close wb-9 on wave-builder-2" in text and "parked 50 min" in text and "on the base" in text


def test_the_dry_run_names_why_an_idle_lane_gets_nothing(monkeypatch, tmp_path):
    out, q, _ = run(monkeypatch, tmp_path, [], [lane("wave-builder-1")], dry=True)
    assert "wave-builder-1: idle, nothing to hand out" in waves.format_feed(out)


def test_builder_waves_feed_dry_run_prints_the_round_and_a_real_run_is_refused(monkeypatch, capsys, tmp_path):
    from fichero_builder import __main__ as m

    seen = {}
    monkeypatch.setattr(waves, "GhClient", lambda gh="gh": None)
    monkeypatch.setattr(waves, "run_feed", lambda root, client, q, dry=False: seen.update(dry=dry) or {
        "acts": [], "assigned": [("wave-builder-1", 5)], "waits": {}, "notes": {5: "next unbuilt step in build order"}, "idle": []})
    assert m.main(["waves", "feed", "--dry-run", "--root", str(tmp_path)]) == 0
    assert seen == {"dry": True} and "would queue #5 on wave-builder-1: next unbuilt step in build order" in capsys.readouterr().out
    assert m.main(["waves", "feed"]) == 2


def test_a_head_a_person_parked_is_neither_closed_nor_moved_aside(monkeypatch, tmp_path):
    console = step([5], "parked", age_s=60 * 60)
    console["why"] = "parked from the console"
    held = lane("wave-builder-2", [step([8], "parked", age_s=60 * 60), step([9], "queued")])
    held["hold"] = True
    mine = lane("wave-builder-1", [console, step([6], "queued")])
    out, q, _ = run(monkeypatch, tmp_path, [issue(7)], [mine, held], base_has=lambda ln, s: "abc1234")
    assert q.landed_calls == [] and q.moved == [] and out["acts"] == []


def test_the_base_is_read_only_when_a_head_is_stuck(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(waves, "base_sha_of", lambda root, branch=None: calls.append(branch) or (lambda ln, s: ""))
    run(monkeypatch, tmp_path, [issue(7)], [lane("wave-builder-1", [step([5], "parked", age_s=60)])])
    assert calls == []


def test_a_step_never_timed_is_never_landed_by_its_issues(tmp_path, monkeypatch):
    from fichero_builder import sweep_parked

    monkeypatch.setattr(sweep_parked, "is_landed", lambda *a, **k: False)
    monkeypatch.setattr(sweep_parked, "issue_landed", lambda *a, **k: "deadbeef")
    ln, s = lane("wave-builder-1"), {"step": "wb-5", "issues": [5], "state": "parked"}
    assert sweep_parked.landed_at(ln, s, "integration", None) == ""
    assert sweep_parked.landed_at(ln, s, "integration", 1.0) == "deadbeef"
