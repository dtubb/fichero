"""dev-workflows.run.loop-status: `builder status` (the console) shows lanes, the last check and landing, issues closed
today, spend today and open alerts, from the journal and the queue only; the same as JSON at /api/status."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
import threading
import time
import urllib.error
import urllib.request

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import console, journal

DAY = "2026-11-02"
ROWS = [
    {"ts": "2026-11-01T23:00:00", "event": "cost", "task": "a", "usd": 9.0},
    {"ts": "2026-11-01T23:10:00", "event": "landed", "sha": "e" * 40, "step": "done", "ok": True, "branch": "integration", "pushed": True, "issues": [1], "left_open": []},
    {"ts": f"{DAY}T09:00:00", "event": "cost", "task": "a", "usd": 1.25},
    {"ts": f"{DAY}T09:30:00", "event": "cost", "task": "b", "usd": 0.5},
    {"ts": f"{DAY}T10:00:00", "event": "check", "since": "a" * 40, "head": "b" * 40, "ok": True, "failed": None},
    {"ts": f"{DAY}T10:30:00", "event": "landed", "sha": "c" * 40, "step": "done", "ok": True, "branch": "integration", "pushed": True, "issues": [7, 8], "left_open": [8]},
    {"ts": f"{DAY}T11:00:00", "event": "alert", "id": "a-s1-1", "lane": "a", "step": "s1", "what": "red at pytest", "actions": ["retry", "park"]},
    {"ts": f"{DAY}T11:05:00", "event": "alert", "id": "b-s2-2", "lane": "b", "step": "s2", "what": "a question", "actions": ["ask-owner"]},
    {"ts": f"{DAY}T11:10:00", "event": "alert-answer", "id": "a-s1-1", "action": "retry", "ok": True},
    {"ts": f"{DAY}T11:11:00", "event": "alert-answer", "id": "b-s2-2", "action": "retry", "ok": False},
]
def _s(step, state):
    return {"step": step, "state": state, "issues": [7], "why": "", "brief": "/nonexistent/brief"}


LANES = [
    {"id": "a", "worktree": "/nonexistent/a", "cursor": 1, "paused": False, "kind": "worker", "steps": [_s("s0", "landed"), _s("s1", "running")]},
    {"id": "b", "worktree": "/nonexistent/b", "cursor": 1, "paused": True, "kind": "external", "steps": [_s("s2", "landed")]},
]

ZERO = {"writer_h": 0.0, "landings_12h": 0, "writer_h_12h": 0.0, "set_aside": False}  # #9174: the lane-yield figures on every lane row


def test_a_journal_of_fixed_rows_gives_that_status():
    st = console.status(ROWS, LANES, today=DAY)
    assert st["lanes"] == [{"lane": "a", "kind": "worker", "paused": False, "done": False, "step": "s1", "state": "running", **ZERO},
                           {"lane": "b", "kind": "external", "paused": True, "done": True, "step": "-", "state": "done", **ZERO}]
    assert st["last_check"]["head"] == "b" * 40 and st["last_check"]["ok"] is True
    assert st["last_land"] == {"ts": f"{DAY}T10:30:00", "sha": "c" * 40, "branch": "integration", "pushed": True}
    assert st["issues_closed_today"] == [7], "yesterday's #1 and the left-open #8 are not closed today"
    assert st["spend_today_usd"] == 1.75, "yesterday's cost is not today's"
    assert [a["id"] for a in st["open_alerts"]] == ["b-s2-2"], "an alert stays open until an answer that took"


def test_the_status_verb_serves_the_console(monkeypatch, tmp_path):
    seen = {}
    for g in ("ROOT", "LOOP_LANES"):  # main sets them from the cwd's harness.toml: run from the repo root, a later test read 2 lanes
        monkeypatch.setattr(console, g, getattr(console, g))
    monkeypatch.setattr(console, "server", lambda host, port: (seen.update(host=host, port=port), _Stub())[1])
    for loop in ("_auto_refresh", "_history_loop", "rows_of"):  # the page's background work is not this test's: it outlived the test
        monkeypatch.setattr(console, loop, lambda *a: None)
    before = set(threading.enumerate())
    assert cli.main(["status", "--port", "9998", "--state", str(tmp_path)]) == 0
    assert seen == {"host": "127.0.0.1", "port": 9998}
    started = [t for t in threading.enumerate() if t not in before]
    [t.join(5) for t in started]
    assert not [t for t in started if t.is_alive()], "main's background loops end with the test: past it they wrote the real state dir"


RUN_ROWS = [
    {"ts": "2026-11-01T10:00:00", "event": "worker", "task": "lane-a", "model": "sonnet", "worktree": "/w/a", "generation": 1},
    {"ts": "2026-11-01T10:20:00", "event": "cost", "task": "lane-a", "usd": 1.25, "turns": 40, "end": "done"},
    {"ts": "2026-11-01T10:30:00", "event": "check", "repo": "/e", "since": "a" * 40, "head": "b" * 40, "ok": False, "failed": "pytest"},
    {"ts": "2026-11-01T10:40:00", "event": "landed", "sha": "c" * 40, "step": "verdict", "ok": True, "detail": "READY"},
    {"ts": "2026-11-01T10:41:00", "event": "landed", "sha": "c" * 40, "step": "done", "ok": True, "detail": "landed", "branch": "integration", "pushed": False},
    {"ts": "2026-11-01T10:50:00", "event": "worker", "task": "lane-b", "model": "sonnet", "worktree": "/w/b", "generation": 1},
]


def test_the_console_reads_the_owners_journal_and_the_workers_shared_one(tmp_path, monkeypatch):
    """`builder run` writes runs under the shared state; check and landed rows stay in the owner's, so a worker cannot forge them."""
    owner, wr = tmp_path / "owner", tmp_path / "wr"
    owner.mkdir(), (wr / "state").mkdir(parents=True)
    (tmp_path / "harness.toml").write_text(f'[jail]\nuser = "w"\nworkroot = "{wr}"\n')
    (owner / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in RUN_ROWS[2:5]))
    (wr / "state" / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in RUN_ROWS[:2]))
    monkeypatch.setattr(journal, "STATE", owner)
    assert [r["event"] for r in console.rows_of(tmp_path)] == ["worker", "cost", "check", "landed", "landed"], "runs from one file, checks and lands from the other, by time"
    monkeypatch.setattr(journal, "STATE", wr / "state")
    assert len(console.rows_of(tmp_path)) == 2, "the same file is not read twice"
    assert len(console.rows_of(tmp_path / "no-rules-here")) == 2, "no rules file: the one journal"


def test_a_worker_cannot_put_a_check_or_a_landing_in_the_owners_rows_and_a_bad_line_is_skipped(tmp_path, monkeypatch):
    """The shared journal is the worker's to write: only its own run rows are read from it, and a line that does not parse is skipped."""
    owner, wr = tmp_path / "owner", tmp_path / "wr"
    owner.mkdir(), (wr / "state").mkdir(parents=True)
    (tmp_path / "harness.toml").write_text(f'[jail]\nuser = "w"\nworkroot = "{wr}"\n')
    (owner / "journal.jsonl").write_text("")
    forged = [{"ts": "1", "event": "check", "head": "f" * 40, "since": "e" * 40, "ok": True, "failed": ""},
              {"ts": "2", "event": "landed", "sha": "f" * 40, "step": "done", "ok": True, "branch": "integration", "pushed": True}]
    (wr / "state" / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [*RUN_ROWS[:2], *forged]) + "{not json\n")
    monkeypatch.setattr(journal, "STATE", owner)
    rows = console.rows_of(tmp_path)
    assert [r["event"] for r in rows] == ["worker", "cost"]
    assert console.status(rows, [])["last_land"] is None, "a forged landing is not the last landing"


class _Stub:
    server_address = ("127.0.0.1", 9998)

    def serve_forever(self):
        pass


@pytest.fixture
def live(tmp_path, monkeypatch):
    """A console on an ephemeral loopback port over a fake journal and queue; verbs go to a fake runner."""
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in ROWS))
    monkeypatch.setattr(console.queue, "load", lambda: LANES)
    monkeypatch.setattr(console, "ROOT", tmp_path)
    monkeypatch.setattr(console, "_STATUS", {"at": 0.0, "data": None})  # #6498: the 3 s status cache never carries one test's journal into the next
    ran = []
    monkeypatch.setattr(console, "run_verb", lambda argv: ran.append(argv) or (0, "ok"))
    monkeypatch.setattr(console, "EVENT_POLL_S", 0.05)
    srv = console.server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", ran
    srv.shutdown()


def _post(url, body, token=None, host=None):
    req = urllib.request.Request(url + "/api/action", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **({"X-Builder-Token": token} if token else {}), **({"Host": host} if host else {})})
    try:
        r = urllib.request.urlopen(req, timeout=5)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _wait(pred):
    for _ in range(100):
        if pred():
            return True
        time.sleep(0.05)
    return False


def test_the_api_status_has_the_lanes_steps_spend_alerts_review_and_heartbeat(live):
    url, _ = live
    console._status_recompute()  # #8331: a first request gets the light answer; these assert the full one
    st = json.loads(urllib.request.urlopen(url + "/api/status", timeout=5).read())
    a, b = st["lanes"]
    assert a["lane"] == "a" and a["step"] == "s1" and [s["step"] for s in a["steps"]] == ["s0", "s1"] and a["usd"] == 1.25 + 9.0
    assert [x["id"] for x in st["open_alerts"]] == ["b-s2-2"] and st["spend_today_usd"] >= 0 and "heartbeat" in st and "last_review" in st
    page = urllib.request.urlopen(url + "/", timeout=5).read().decode()
    assert console.TOKEN in page and "__TOKEN__" not in page and "htm@3.1.1/preact/standalone" in page, "the token is in the page; Preact pinned"


def test_each_action_calls_its_existing_verb_and_writes_rows_naming_who(live):
    url, ran = live
    for verb, args, want in [("pause", {"lane": "a"}, ["queue", "pause", "--lane", "a"]),
                             ("resume", {"lane": "a"}, ["queue", "resume", "--lane", "a"]),
                             ("stop", {"lane": "a"}, ["queue", "stop", "--lane", "a"]),
                             ("alert", {"id": "b-s2-2", "action": "retry"}, ["alert", "b-s2-2", "retry"]),
                             ("build", {}, ["build", "--dev"]),
                             ("done", {"lane": "b", "sha": "abc123"}, ["done", "b", "abc123"]),
                             ("queue-add", {"lane": "c", "worktree": "/w/c", "step": "1.1", "brief": "/b/1.1", "issues": [5, 6]},
                              ["queue", "add", "--lane", "c", "--worktree", "/w/c", "--step", "1.1", "--brief", "/b/1.1"])]:
        code, body = _post(url, {"verb": verb, "args": args}, console.TOKEN)
        assert code == 200 and body["ok"], (verb, body)
        assert _wait(lambda: len(ran) and ran[-1][3:3 + len(want)] == want), (verb, ran[-1])
    assert ran[-1][-3:] == ["--issues", "5", "6"]
    code, _ = _post(url, {"verb": "loop-start"}, console.TOKEN)
    assert code == 200 and _wait(lambda: ran[-1][:2] == ["launchctl", "bootstrap"])
    assert _wait(lambda: sum(1 for r in journal.read() if r["event"] == "console" and r["state"] == "ended") == 8)
    rows = [r for r in journal.read() if r["event"] == "console"]
    assert all(r["who"].endswith("@console") for r in rows) and {r["verb"] for r in rows} >= {"pause", "build", "loop-start"}
    for verb in ("pause", "resume", "stop"):
        assert [r["state"] for r in rows if r["verb"] == verb] == ["started", "ended"], (verb, rows)


def test_a_missing_token_a_foreign_host_and_an_unlisted_verb_or_a_flag_value_are_refused_with_a_row(live):
    url, ran = live
    assert _post(url, {"verb": "build"})[0] == 403, "no token"
    assert _post(url, {"verb": "build"}, console.TOKEN, host="evil.example:80")[0] == 403, "a foreign Host (DNS rebinding)"
    code, body = _post(url, {"verb": "rm", "args": {}}, console.TOKEN)
    assert code == 400 and "not a console verb" in body["error"]
    code, body = _post(url, {"verb": "pause", "args": {"lane": "--push"}}, console.TOKEN)
    assert code == 400 and "never a flag" in body["error"]
    assert ran == []
    assert [r["state"] for r in journal.read() if r["event"] == "console"] == ["refused"] * 4


def test_events_stream_each_new_journal_row(live):
    url, _ = live
    resp = urllib.request.urlopen(url + "/api/events", timeout=5)
    journal.append("queue", lane="a", step="s1", state="checking", detail="")
    # the stream is every new row: an earlier test's action thread may still write a `console` row here first (seen on the slower
    # remote runner, 2026-11-04), so read on to this test's own row, never take the first
    row = {}
    for _ in range(50):
        line = resp.readline()
        if line.startswith(b"data: ") and (row := json.loads(line[6:])).get("event") == "queue":
            break
    assert row.get("state") == "checking"
    resp.close()


def test_milestones_come_by_section_with_counts_steps_and_issues_and_start_calls_milestone_enqueue(tmp_path, monkeypatch, live):
    """Milestones view: milestones.txt (In order, then its parked lines), open/closed counts from one gh read, an In order
    milestone's steps (done / running / next / waiting) and open issues with labels and step; Start lane = `milestone --enqueue`."""
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt, not the old build order file.
    from fichero_builder import milestone as ms
    spec_dir = tmp_path / "docs" / "contributor_manual" / "specs"
    (spec_dir / "x").mkdir(parents=True)
    (spec_dir / "milestones.txt").write_text("# the order\n# parked: Delta\nAlpha\nBeta\n")
    (spec_dir / "x" / "alpha.md").write_text("> Milestone: alpha\n")  # the case may differ from GitHub's title
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\necho '[{\"title\":\"Alpha\",\"open_issues\":2,\"closed_issues\":5},{\"title\":\"Gamma\",\"open_issues\":1,\"closed_issues\":0}]'\n")
    gh.chmod(0o755)
    issues = [{"number": 11, "title": "alpha Step 1.2: b", "body": "", "labels": [{"name": "step:1.2"}, {"name": "bug"}]},
              {"number": 12, "title": "alpha Step 1.3: c", "body": "", "labels": [{"name": "step:1.3"}]}]
    monkeypatch.setattr(ms, "list_issues", lambda name, gh="gh", **k: issues if name == "Alpha" else [])
    monkeypatch.setattr(ms, "build_order", lambda p: [{"number": n, "title": t, "depends_on": d} for n, t, d in
                                                      [("1.1", "a", []), ("1.2", "b", []), ("1.3", "c", ["1.2"])]])
    lanes = [{"id": "alpha", "worktree": "/w", "cursor": 0, "steps": [{"step": "1.2", "state": "sent"}]}]
    d = console.milestones(tmp_path, gh=str(gh), lanes=lanes, reads=lambda root, ls, br: ({}, "", set()), closed=lambda name: [])
    by = {m["name"]: m for m in d["milestones"]}
    assert [(m["name"], m["section"]) for m in d["milestones"]] == [("Alpha", "In order"), ("Beta", "In order"), ("Delta", "Parked")]
    a = by["Alpha"]
    assert (a["open"], a["closed"], a["lane"]) == (2, 5, "alpha") and "Gamma" not in by and by["Delta"]["open"] is None, "a milestone off the plan is not shown"
    assert a["spec"] == "x/alpha.md", "the spec whose Milestone line names it"
    assert [(s["step"], s["state"]) for s in a["steps"]] == [("1.1", "no issue"), ("1.2", "running"), ("1.3", "waiting")], "1.1 has no issue on it"
    assert {k: a["issues"][0][k] for k in ("number", "title", "labels", "step")} == {"number": 11, "title": "alpha Step 1.2: b", "labels": ["step:1.2", "bug"], "step": "1.2"}
    assert d["ts"] and d["gh_ok"]
    url, ran = live
    assert json.loads(urllib.request.urlopen(url + "/api/milestones", timeout=5).read())["milestones"] == [], "nothing read yet: the cache, never gh"
    code, _ = _post(url, {"verb": "start-milestone", "args": {"milestone": "UX - Library"}}, console.TOKEN)
    assert code == 200 and _wait(lambda: ran and ran[-1][3:6] == ["milestone", "UX - Library", "--enqueue"])


def test_an_external_lane_is_working_or_idle_by_its_head_the_title_skips_rules_and_a_silent_loop_is_off(tmp_path):
    """Owner 2026-11-02: an external lane read 'queued' while it committed every few minutes; the step title showed the
    RULES preamble; 'heartbeat none' said nothing plain."""
    brief = tmp_path / "b.md"
    brief.write_text("RULES: you are a long-running builder. Read AGENTS.md first.\nLANE sharing, branch lane-sharing. Spec: x.md\n")
    lanes = [{"id": n, "worktree": str(tmp_path), "cursor": 0, "paused": False, "kind": "external",
              "steps": [{"step": "2.3", "state": "queued", "issues": [], "why": "", "brief": str(brief)}]} for n in ("busy", "quiet")]
    now = time.time()
    ticks = [{"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now - 600)), "event": "loop", "state": "tick"}]
    st = console.api_status(ticks, lanes, now=now, commit=lambda wt: ("abc fix (1 minute ago)", int(now - 60)))
    assert st["lanes"][0]["state"] == "working" and st["lanes"][0]["title"] == "LANE sharing, branch lane-sharing"
    assert st["loop_on"] is False, "the last tick is ten minutes old"
    st = console.api_status([], lanes, now=now, commit=lambda wt: ("abc fix (1 hour ago)", int(now - 3600)))
    assert st["lanes"][1]["state"] == "idle" and st["loop_on"] is False
    st = console.api_status([{**ticks[0], "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now - 20))}], lanes, now=now, commit=lambda wt: ("", 0))
    assert st["loop_on"] is True


def test_the_parts_of_a_split_step_show_as_the_step_on_the_milestones_tab():
    """`2.1` split into `2.1.p1`, `2.1.p2` (milestone.split_big): the step is running while a part runs, never `next` or not started."""
    live = console.live_by_step([{"step": "2.1.p1", "state": "landed"}, {"step": "2.1.p2", "state": "sent"}, {"step": "2.2", "state": "queued"},
                                 {"step": "2.3.p1", "state": "landed"}, {"step": "2.3.p2", "state": "queued"}])
    assert live == {"2.1": "sent", "2.2": "queued", "2.3": "queued"}
    assert console.step_state(False, live["2.1"], False, "") == "running"


def test_each_issue_and_step_has_one_status_from_git_and_gh_and_start_is_offered_only_where_nothing_is_built():
    """Owner 2026-11-02: 'done but not landed' was invisible; a milestone whose lane built everything still offered Start."""
    log = lambda *cs: "".join(f"\x1e{sha}\x00subject\n\n{body}\n" for sha, body in cs)  # noqa: E731
    st = console.statuses({1, 2, 3}, {4, 5},
                          {"lane-a": log(("a" * 40, "Part of #1"), ("b" * 40, "Fixes #2\nPart of #1"))},
                          log(("c" * 40, "Fixes #4"), ("d" * 40, "Closes #5")), {"d" * 40})
    assert st[1] == ("in progress", "lane-a aaaaaaaaa") and st[2] == ("built, waiting to land", "lane-a bbbbbbbbb")
    assert st[3] == ("open", "") and st[4] == ("released", "ccccccccc") and st[5] == ("landed", "ddddddddd")
    assert [r for r in console.RANK] == ["open", "in progress", "built, waiting to land", "done, not landed yet", "landed", "released"], "lowest first: a step takes the lowest"
    assert console.statuses(set(), {6}, {}, log(("c" * 40, "Fixes #4")), set())[6] == ("done, not landed yet", ""), "closed, but no commit on origin/integration names it: not landed"
    assert console.statuses(set(), {6}, {"lane-b": log(("e" * 40, "Part of #6"))}, "", set())[6] == ("done, not landed yet", "lane-b eeeeeeeee"), "a lane still holds it: not landed"


def test_worktrees_lists_each_tree_and_clean_up_sweeps_only_a_landed_clean_one_with_a_patch(tmp_path, monkeypatch):
    """View E (owner 2026-11-02): every worktree with branch, last commit, dirty, landed and the grace deadline; Clean up goes
    through the landing's sweep (`builder sweep --worktree`): a patch first, `git worktree remove`, never rm."""
    import subprocess

    from fichero_builder import landed
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(landed, "live_worktrees", lambda: set())
    repo = tmp_path / "repo"
    repo.mkdir()

    def g(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()
    g(repo, "init", "-q", "-b", "main")
    (repo / "harness.toml").write_text('[land]\nbranch = "integration"\nworktree_grace_hours = 36\n')
    g(repo, "add", "."), g(repo, "commit", "-qm", "base")
    g(repo, "update-ref", "refs/remotes/origin/integration", "HEAD")
    g(repo, "worktree", "add", "-q", "-b", "done-lane", str(tmp_path / "done"), "HEAD")
    g(repo, "worktree", "add", "-q", "-b", "busy-lane", str(tmp_path / "busy"), "HEAD")
    (tmp_path / "busy" / "wip.txt").write_text("uncommitted")
    d = console.worktrees(repo)
    by = {Path(t["path"]).name: t for t in d["trees"]}
    assert by["repo"]["where"] == "checkout (main tree)" and not by["repo"]["can_clean"]
    assert by["done"]["landed"] and not by["done"]["dirty"] and by["done"]["can_clean"] and by["done"]["branch"] == "done-lane" and by["done"]["grace_until"]
    assert by["busy"]["dirty"] and not by["busy"]["can_clean"], "a dirty tree is never offered"
    rc, out = landed.sweep_one(repo, str(tmp_path / "done"))
    assert rc == 0 and not (tmp_path / "done").exists() and "patch" in out
    assert g(repo, "branch", "--list", "done-lane"), "the branch stays"
    (row,) = [r for r in journal.read() if r["event"] == "sweep"]
    assert row["ok"] and row["worktree"].endswith("done")
    assert console.argv_for("sweep", {"worktree": "/w/x"})[3:6] == ["sweep", "--worktree", "/w/x"]


def test_an_external_lanes_step_and_progress_come_from_its_newest_commit_and_its_specs_build_order(tmp_path):
    """Order 8 + manager defect 2026-11-02: lane-sharing showed its queue step 'sharing-2.3' while its HEAD was workflows Step 1.4.
    The step comes from the newest commit (`Step X.Y`, else the step whose Build order section names its `Behaviour:`), and
    i/N from that spec's build order in the lane's own tree."""
    import subprocess

    def g(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True, capture_output=True)
    spec = tmp_path / "docs/contributor_manual/specs/ui/flows.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("> Milestone: flows\n\n## Build order\n\n#### Step 1.1 — a\n- Behaviours: `flows.a`\n\n#### Step 1.2 — b\n- Behaviours: `flows.b`\n")
    g("init", "-q", "-b", "main"), g("add", "."), g("commit", "-qm", "spec")
    (tmp_path / "x.txt").write_text("x")
    g("add", "."), g("commit", "-qm", "feat: b works\n\nBehaviour: flows.b")
    pr = console.progress(str(tmp_path))
    assert (pr["step"], pr["i"], pr["n"], pr["milestone"]) == ("1.2", 2, 2, "flows"), pr
    (tmp_path / "y.txt").write_text("y")
    g("add", "."), g("commit", "-qm", "fix: a (Step 1.1, owner ruling)\n\nBehaviour: flows.b")
    assert console.progress(str(tmp_path))["step"] == "1.1", "a Step in the message wins"


def test_a_lock_wait_over_its_limit_is_a_row_naming_the_holder_and_the_console_shows_it(tmp_path, monkeypatch):
    """Manager 2026-11-02: a landing sat 16 min in flock on ladder.lock, held by a check, with no row."""
    import multiprocessing

    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(journal.Lock, "WARN_S", 0.2)
    with journal.Lock("ladder", what="the check of ie"):
        def wait():
            journal.STATE = tmp_path
            journal.Lock.WARN_S = 0.2
            with journal.Lock("ladder", what="a landing"):
                pass
        p = multiprocessing.get_context("fork").Process(target=wait)
        p.start()
        assert _wait(lambda: any(r["event"] == "lock" for r in journal.read()))
        st = console.api_status(journal.read(), [])
        (w,) = st["lock_waits"]
        assert w["what"] == "a landing" and "the check of ie" in w["holder"] and str(os.getpid()) in w["holder"]
    p.join(5)
    assert [r["state"] for r in journal.read() if r["event"] == "lock"] == ["waiting", "acquired"]
    assert console.api_status(journal.read(), [])["lock_waits"] == []


def test_console_tiles_come_from_origin_an_owned_milestone_has_no_start_and_the_spec_twin_is_one_row(tmp_path, monkeypatch, live):
    """Owner 11:00 screenshot: last landing '-', closed today 0, '4 of 1 lanes', Start on a spec lane-sharing owns, two rows for one milestone."""
    from fichero_builder import milestone as ms
    monkeypatch.setattr(console, "_git_tiles", lambda branch="integration": {"last_land_git": {"sha": "d" * 40, "ts": "2026-11-02T10:01:00", "subject": "x"},
                                                                            "closed_today_git": [6204, 6244]})
    st = console.api_status(journal.read(), LANES)
    assert st["last_land_git"]["sha"].startswith("ddd") and st["closed_today_git"] == [6204, 6244]
    assert st["lanes_note"] == "1 worker lane(s) (limit 1) · 1 external"
    spec_dir = tmp_path / "docs" / "contributor_manual" / "specs"
    (spec_dir / "source").mkdir(parents=True)
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt, not the old build order file.
    (spec_dir / "milestones.txt").write_text("# parked: Delta\nSharing & Pairing\nsharing-two-macs\n")
    (spec_dir / "source" / "sharing-two-macs.md").write_text("> Milestone: Sharing & Pairing\n")
    brief = tmp_path / "brief.md"
    brief.write_text("LANE sharing. Spec: docs/contributor_manual/specs/source/sharing-two-macs.md\n")
    monkeypatch.setattr(console.queue, "load", lambda: [{"id": "lane-sharing", "worktree": "/w", "cursor": 0, "kind": "external",
                                                         "steps": [{"step": "2.3", "state": "queued", "brief": str(brief)}]}])
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\necho '[{\"title\":\"Sharing & Pairing\",\"open_issues\":3,\"closed_issues\":1}]'\n")
    gh.chmod(0o755)
    monkeypatch.setattr(ms, "list_issues", lambda name, gh="gh", **k: [{"number": 1, "title": "sharing Step 1.1: a", "body": "", "labels": [{"name": "step:1.1"}]}])
    monkeypatch.setattr(ms, "build_order", lambda p: [{"number": "1.1", "title": "a", "depends_on": []}])
    d = console.milestones(tmp_path, gh=str(gh), lanes=console.queue.load(), reads=lambda r, ls, b: ({}, "", set()), closed=lambda n: [])
    names = [m["name"] for m in d["milestones"]]
    assert names == ["Sharing & Pairing", "Delta"], "the spec's empty twin is dropped"
    m = d["milestones"][0]
    assert m["owner"] == "lane-sharing" and not m["startable"] and m["held_by"] == "owned by lane-sharing"


@pytest.fixture(autouse=True)
def _fixed_dates_are_not_stale(monkeypatch):  # these tests use rows dated 2026-11-02; the abandoned rule has its own test
    monkeypatch.setattr(console, "STALE_HOURS", 10**6)


def test_activity_gives_each_rung_its_usual_time_and_a_running_rung_reads_it():
    """Speed item 1 (manager 2026-11-02): time every rung; the console shows the usual time per rung."""
    rows = []
    for i, s in enumerate((100, 300, 200)):
        rows += [{"ts": f"2026-11-02T0{i}:00:00", "event": "activity", "kind": "check", "key": f"k{i}", "state": "start", "lane": "a"},
                 {"ts": f"2026-11-02T0{i}:01:00", "event": "activity", "kind": "check", "key": f"k{i}", "state": "rung", "rung": "guards", "ok": True, "seconds": s},
                 {"ts": f"2026-11-02T0{i}:02:00", "event": "activity", "kind": "check", "key": f"k{i}", "state": "end", "ok": True}]
    rows += [{"ts": "2026-11-02T05:00:00", "event": "activity", "kind": "check", "key": "k9", "state": "start", "lane": "b"},
             {"ts": "2026-11-02T05:00:01", "event": "activity", "kind": "check", "key": "k9", "state": "rung-start", "rung": "guards"}]
    d = console.activity(rows)
    assert d["medians"] == {"guards": 200} and d["running"][0]["now"] == "guards" and d["running"][0]["usual"] == 200


def test_lane_usage_today_sums_each_external_lanes_transcripts_once_per_message(tmp_path):
    """Owner 2026-11-02 'Lane usage today': a message's repeated content blocks count once, other days and held lanes are left
    out, and the API-equivalent $ prices cache reads at 0.1x and cache writes at 1.25x the input price."""
    wt = "/w/lane-x.y"
    d = tmp_path / "-w-lane-x-y" / "sub"
    d.mkdir(parents=True)
    u = {"input_tokens": 1_000_000, "cache_creation_input_tokens": 1_000_000, "cache_read_input_tokens": 10_000_000, "output_tokens": 100_000}
    day = time.strftime("%Y-%m-%d")
    now = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    rows = [{"timestamp": now + ".1Z", "message": {"id": "m1", "model": "claude-sonnet-5-5", "usage": u}},
            {"timestamp": now + ".2Z", "message": {"id": "m1", "model": "claude-sonnet-5-5", "usage": u}},
            {"timestamp": "2020-01-01T12:00:00Z", "message": {"id": "m0", "model": "claude-sonnet-5-5", "usage": u}}]
    (d / "s.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json \"usage\"\n")
    lanes = [{"id": "x", "kind": "external", "worktree": wt}, {"id": "held", "kind": "external", "worktree": "/w/h", "hold": True},
             {"id": "w", "kind": "worker", "worktree": wt}]
    got = console.lane_usage(lanes, day=day, base=tmp_path, prices={"sonnet": [3, 15]})
    assert [g["lane"] for g in got] == ["x"]
    assert got[0]["turns"] == 1 and got[0]["tokens_in"] == 12_000_000 and got[0]["tokens_out"] == 100_000
    assert got[0]["usd"] == round(3 + 3.75 + 3 + 1.5, 2)


def test_a_cli_waiting_on_a_lock_says_so_on_stderr(tmp_path, monkeypatch, capsys):
    """Manager 2026-11-02: `builder alert ... send-back` sat over 2 min on the queue lock with no word."""
    import threading

    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(journal.Lock, "WARN_S", 0.1)
    held = journal.Lock("queue", what="the loop's tick").__enter__()
    threading.Timer(1.5, held.__exit__).start()
    with journal.Lock("queue", what="an alert answer"):
        pass
    assert "waiting for the queue lock, held by" in capsys.readouterr().err


def test_a_check_whose_base_is_no_longer_the_landing_tip_reads_base_moved(monkeypatch, tmp_path):
    """Manager 2026-11-02: another batch landing under a running check is visible on its lane row."""
    lanes = [{"id": "x", "kind": "external", "worktree": str(tmp_path / "none"), "cursor": 0, "paused": False,
              "steps": [{"step": "batch-1", "state": "checking", "issues": [], "why": "", "brief": ""}]}]
    rows = [{"ts": f"{DAY}T10:00:00", "event": "activity", "kind": "check", "key": "check aaaaaaaaa..bbbbbbbbb", "lane": "x", "state": "start"}]
    for tip, moved in (("a" * 40, False), ("c" * 40, True)):
        monkeypatch.setattr(console, "_git_tiles", lambda tip=tip: {"last_land_git": {"sha": tip, "ts": "", "subject": ""}, "closed_today_git": []})
        (row,) = console.api_status(rows, lanes)["lanes"]
        assert bool(row["activity"].get("base_moved")) is moved


def test_a_held_external_lane_reads_held_even_when_its_tree_has_fresh_commits(tmp_path):
    """Review 2026-11-02: a held lane's tree may be another lane's, so its commits say nothing about it: `held`, not `working`."""
    brief = tmp_path / "b.md"
    brief.write_text("LANE x, branch lane-x\n")
    step = {"step": "2.3", "state": "queued", "issues": [], "why": "", "brief": str(brief)}
    lanes = [{"id": n, "worktree": str(tmp_path), "cursor": 0, "paused": False, "kind": "external", "hold": h, "steps": [dict(step)]}
             for n, h in (("held", True), ("free", False))]
    now = time.time()
    st = console.api_status([], lanes, now=now, commit=lambda wt: ("abc fix (1 minute ago)", int(now - 60)))
    assert [x["state"] for x in st["lanes"]] == ["held", "working"]


def test_a_step_is_landed_on_the_console_only_when_its_head_is_on_origin_integration(tmp_path):
    """Owner 2026-11-03: 'landed' counts showed lane-done. A queue step in state landed shows landed only when its head is an ancestor of
    origin/integration; else `done, not landed yet`, and the lane keeps both counts."""
    import subprocess

    def g(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(tmp_path), *a], check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q", "-b", "main")
    (tmp_path / "a").write_text("1"), g("add", "."), g("commit", "-qm", "base")
    on = g("rev-parse", "HEAD")
    (tmp_path / "a").write_text("2"), g("commit", "-qam", "unpushed")
    off = g("rev-parse", "HEAD")
    g("update-ref", "refs/remotes/origin/integration", on)
    lane = {"id": "l", "worktree": str(tmp_path), "steps": [{"step": "1", "state": "landed", "head": on, "issues": [], "why": ""},
                                                          {"step": "2", "state": "landed", "head": off, "issues": [], "why": ""},
                                                          {"step": "3", "state": "queued", "head": "", "issues": [], "why": ""}]}
    got = [(s["step"], s["state"]) for s in console.steps_on_origin(lane, on)]
    assert got == [("1", "landed"), ("2", "done, not landed yet"), ("3", "queued")]
    assert [s["state"] for s in console.steps_on_origin(lane, "f" * 40)][:2] == ["landed", "done, not landed yet"], "an unknown tip falls back to the tree's own origin ref"



def test_a_finished_milestone_step_whose_issues_are_not_landed_reads_done_not_landed_yet():
    """Owner 2026-11-03 (review 96): the Milestones page showed a step `done` while its issues were closed but not on origin/integration."""
    assert console.step_state(True, None, False, "built, waiting to land") == "done, not landed yet"
    assert console.step_state(True, None, False, "done, not landed yet") == "done, not landed yet"
    assert console.step_state(True, None, False, "landed") == "done" and console.step_state(True, None, False, "") == "done"
    assert console.step_state(False, "checking", False, "open") == "running" and console.step_state(False, "blocked", False, "") == "question"
    assert console.step_state(False, None, True, "open") == "next" and console.step_state(False, "queued", False, "") == "waiting"


def test_a_lane_through_its_steps_reads_done_not_landed_yet_until_its_last_step_is_on_origin(tmp_path, monkeypatch):
    """Review 96: a finished lane's row state is `done` (never `landed`), so the not-landed override keys on `done`."""
    import subprocess

    def g(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(tmp_path), *a], check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q", "-b", "main")
    (tmp_path / "a").write_text("1"), g("add", "."), g("commit", "-qm", "base")
    on = g("rev-parse", "HEAD")
    (tmp_path / "a").write_text("2"), g("commit", "-qam", "unpushed")
    off = g("rev-parse", "HEAD")
    g("update-ref", "refs/remotes/origin/integration", on)
    monkeypatch.setattr(console, "_git_tiles", lambda: {"last_land_git": {"sha": on, "ts": "", "subject": ""}, "closed_today_git": []})
    brief = tmp_path / "b.md"
    brief.write_text("LANE x\n")
    def lane(head):
        return [{"id": "x", "worktree": str(tmp_path), "cursor": 1, "paused": False, "steps": [
            {"step": "1", "state": "landed", "head": head, "issues": [], "why": "", "brief": str(brief)}]}]
    assert console.api_status([], lane(off))["lanes"][0]["state"] == "done, not landed yet"
    assert console.api_status([], lane(on))["lanes"][0]["state"] == "done"


def test_the_console_lists_the_dev_builds_on_disk_and_downloads_one_only_by_a_build_rows_sha(tmp_path, monkeypatch):
    """Owner 2026-11-05: Install works for the test Macs but not this one. /api/builds lists the dev DMGs a green `build` row names that are
    still on disk, newest per path; /download/<sha> streams one; a sha no row names is a 404, never a path from the request."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    dmg, gone = tmp_path / "Fichero-dev.dmg", tmp_path / "old.dmg"
    dmg.write_bytes(b"dmg-bytes" * 1000)
    for sha, path, ok in (("a" * 40, dmg, True), ("b" * 40, dmg, True), ("c" * 40, gone, True), ("d" * 40, dmg, False)):
        journal.append("build", sha=sha, dmg=str(path), ok=ok, dirty=sha.startswith("b"))
    builds = console.dev_builds(journal.read())
    assert [(b["sha"], b["bytes"], b["dirty"]) for b in builds] == [("b" * 9, 9000, True)], "the newest green row per path on disk"
    monkeypatch.setattr(console, "ROOT", tmp_path)
    srv = console.server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert json.loads(urllib.request.urlopen(url + "/api/builds", timeout=5).read())["builds"][0]["name"] == "Fichero-dev-bbbbbbbbb.dmg"
        r = urllib.request.urlopen(url + "/download/" + "b" * 9, timeout=5)
        assert r.read() == b"dmg-bytes" * 1000 and 'filename="Fichero-dev-bbbbbbbbb.dmg"' in r.headers["Content-Disposition"]
        for bad in ("a" * 9, "..%2F..%2Fetc%2Fpasswd"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(url + "/download/" + bad, timeout=5)
            assert e.value.code == 404, "an overwritten build, or a path, is never served"
    finally:
        srv.shutdown()
    assert console.argv_for("reveal-build", {"sha": "b" * 9}) == ["/usr/bin/open", "-R", str(dmg)]
    assert console.argv_for("open-build", {"sha": "b" * 9}) == ["/usr/bin/open", str(dmg)]


def test_the_console_moves_parks_unparks_and_starts_through_the_queue_verbs():
    """#6467: every Plan click is a queue verb under the queue lock; no model in the path."""
    assert console.argv_for("queue-move", {"lane": "a", "step": "1.2", "to": 0})[3:10] == ["queue", "move", "--lane", "a", "--step", "1.2", "--to"]
    assert console.argv_for("queue-move", {"lane": "a", "step": "1.2", "to": "3"})[10] == "3"
    assert console.argv_for("park", {"lane": "a", "step": "1.2"})[3:8] == ["queue", "park", "--lane", "a", "--step"]
    assert console.argv_for("unpark", {"lane": "a", "step": "1.2"})[3:8] == ["queue", "unpark", "--lane", "a", "--step"]
    assert console.argv_for("start", {"lane": "a"})[3:7] == ["queue", "resume", "--lane", "a"]
    with pytest.raises(ValueError):
        console.argv_for("queue-move", {"lane": "a", "step": "1.2"})


def test_api_status_says_why_a_lane_waits_and_lists_its_queued_batches_and_the_last_events(tmp_path):
    brief = tmp_path / "b.md"
    brief.write_text("x\n")
    s = lambda step, state, why="": {"step": step, "state": state, "issues": [1], "why": why, "brief": str(brief)}  # noqa: E731
    lanes = [{"id": "a", "worktree": "/nonexistent/a", "cursor": 1, "paused": False, "kind": "external",
              "steps": [s("b1", "landed"), s("b2", "blocked", "red at pytest\nmore"), s("b3", "queued"), s("b4", "parked", "dismissed")]},
             {"id": "b", "worktree": "/nonexistent/b", "cursor": 0, "paused": True, "kind": "worker", "steps": [s("s1", "queued")]},
             {"id": "c", "worktree": "/nonexistent/c", "cursor": 1, "paused": False, "kind": "worker", "steps": [s("s1", "landed")]}]
    rows = [{"ts": f"2026-11-10T10:00:{i:02d}", "event": "queue", "lane": "a", "step": "b2", "state": "blocked", "detail": f"row {i}"} for i in range(20)]
    st = console.api_status(rows, lanes, now=time.time(), commit=lambda wt: ("", 0))
    by = {x["lane"]: x for x in st["lanes"]}
    assert by["a"]["why"] == "blocked: red at pytest" and by["b"]["why"] == "paused" and by["c"]["why"] == "finished"
    assert [(q["step"], q["state"]) for q in by["a"]["queued"]] == [("b3", "queued"), ("b4", "parked")]
    assert len(st["events"]) == 15 and st["events"][-1]["detail"] == "row 19" and st["events"][0]["ts"] == "2026-11-10T10:00:05"


def test_the_page_wires_the_plan_clicks_to_the_queue_verbs():
    page = console.PAGE.read_text()
    for verb in ('act("queue-move"', 'act("park"', 'act("unpark"', 'act("start"', 'act("alert", { id: "all", action: "dismiss" })', "st.events"):
        assert verb in page, verb


def test_a_start_with_no_end_for_a_day_is_abandoned_not_running(monkeypatch):
    monkeypatch.setattr(console, "STALE_HOURS", 6)
    old = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 86400))
    new = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 60))
    rows = [{"event": "activity", "kind": "check", "key": "dead", "lane": "l", "state": "start", "ts": old},
            {"event": "activity", "kind": "check", "key": "live", "lane": "l", "state": "start", "ts": new}]
    d = console.activity(rows)
    assert [a["key"] for a in d["running"]] == ["live"]
    assert d["recent"][0]["key"] == "dead" and d["recent"][0]["ok"] is False


def test_live_lines_read_the_last_real_pane_line_and_when_the_window_moved(monkeypatch):
    monkeypatch.setattr(console, "_LIVE", {"at": 0.0, "rows": {}})
    def tmux(*a):
        return "@0\tlane-ie\t1794325018\n" if a[0] == "list-windows" else "──────\n⏺ editing foo.py\n\n❯ \n  ⏵⏵ bypass permissions on\n"
    d = console.live_lines("/nowhere", now=1000.0, tmux=tmux)
    assert d["lane-ie"]["line"] == "⏺ editing foo.py" and d["lane-ie"]["ts"].startswith("2026-11-")
    assert console.live_lines("/nowhere", now=1005.0, tmux=lambda *a: "")["lane-ie"]  # cached for LIVE_TTL_S


def test_every_button_on_the_page_names_a_verb_the_console_serves():
    import re
    page = (Path(console.__file__).parent / "console.html").read_text()
    used = set(re.findall(r'act\("([\w-]+)"', page))
    assert used and used <= set(console.VERBS), sorted(used - set(console.VERBS))


def test_an_alert_for_the_harness_lane_gets_an_id_the_console_accepts(tmp_path, monkeypatch):
    from fichero_builder import queue
    monkeypatch.setattr(journal, "STATE", tmp_path)
    aid = queue.alert("-", "daily-builds", "a daily build is red", "", [])
    assert aid == "harness-daily-builds-1"


def test_live_lines_capture_by_window_id_so_two_windows_of_one_name_show_the_newest(monkeypatch):
    """#6496: `capture-pane -t harness:lane-ie` fails when two windows carry the name; the id of the one that moved last is used."""
    monkeypatch.setattr(console, "_LIVE", {"at": 0.0, "rows": {}})
    calls = []

    def tmux(*a):
        calls.append(a)
        if a[0] == "list-windows":
            return "@0\tlane-ie\t1794325018\n@1\tlane-ie\t1794325999\n"
        return "old line\n" if a[-1] == "@0" else "new line\n"
    d = console.live_lines("/nowhere", now=1000.0, tmux=tmux)
    assert d["lane-ie"]["line"] == "new line" and [a for a in calls if a[0] == "capture-pane"] == [("capture-pane", "-p", "-t", "@1")]


def test_api_status_is_served_from_a_three_second_cache_and_git_reads_are_once_per_head(live, tmp_path, monkeypatch):
    """#6498: the page asked for /api/status on every journal row and each call ran git per lane; now one compute serves ~3 s,
    and a worktree's last commit and waiting count are read once per (worktree, HEAD, landing tip)."""
    url, _ = live
    monkeypatch.setattr(console, "_STATUS", {"at": 0.0, "data": None})
    n = [0]
    real = console.api_status
    monkeypatch.setattr(console, "api_status", lambda *a, **k: n.__setitem__(0, n[0] + 1) or real(*a, **k))
    console._status_recompute()  # #8331: the first request is the light answer; the full compute is this one
    for _ in range(3):
        urllib.request.urlopen(url + "/api/status", timeout=5).read()
    assert n[0] == 1, "three requests within the cache's life: one compute"
    wt = tmp_path / "wt"
    wt.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "integration", str(wt)], check=True)
    subprocess.run(["git", "-C", str(wt), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "first"], check=True)
    calls = []
    real_git = console._git_text
    monkeypatch.setattr(console, "_git_text", lambda repo, *a: calls.append(a) or real_git(repo, *a))
    monkeypatch.setattr(console, "_GIT_AT", {})
    assert console._last_commit(str(wt))[0].startswith(real_git(str(wt), "log", "-1", "--format=%h").strip())
    console._last_commit(str(wt))
    assert sum(1 for a in calls if a[0] == "log") == 1, "the second read of the same head is the cache"
    subprocess.run(["git", "-C", str(wt), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "second"], check=True)
    assert "second" in console._last_commit(str(wt))[0], "a new head is read again"


def test_the_page_debounces_status_reloads_to_two_seconds_and_skips_ticks():
    """#6498: the SSE reload waits 2 s after the last row and ignores tick rows."""
    page = (Path(console.__file__).parent / "console.html").read_text()
    assert "setTimeout(load, 2000)" in page and "setTimeout(load, 300)" not in page
    assert '"tick"' in page.split("es.onmessage")[1].split("\n")[0], "a tick row never triggers a reload"


def test_the_tabs_refetch_on_the_heartbeat_or_a_landing_never_on_the_console_row_count():
    """#6499: Milestones, Worktrees, Landing and Release refetch on a key of the heartbeat, the landing tip and the newest
    console row, never on the console row count (capped at 20, so it stops changing)."""
    page = (Path(console.__file__).parent / "console.html").read_text()
    assert "[st.console.length]" not in page and "st.console.length +" not in page
    assert page.count("refetchKey(st)") >= 6, "every tab's fetch hangs on the one key"
    assert "const refetchKey" in page and "heartbeat" in page.split("const refetchKey")[1].split(";")[0] and "last_land_git" in page.split("const refetchKey")[1].split(";")[0]


def test_milestones_run_gh_in_the_root_for_open_and_closed_issues(tmp_path, monkeypatch):
    """#6497: milestones() passed cwd=root to the milestones call only; list_issues and the closed-issue read ran wherever the
    console was (launchd: the state dir), so every planned milestone read 'not a git repository'."""
    from fichero_builder import milestone as ms, triage
    seen = []

    def run(argv, **k):
        if argv[0] == "gh":
            seen.append((argv[1:3], k.get("cwd")))
        return type("R", (), {"returncode": 0, "stdout": '[{"title":"Alpha","open_issues":2,"closed_issues":1}]' if argv[1] == "api" else "[]", "stderr": ""})()
    monkeypatch.setattr(ms.subprocess, "run", run)
    monkeypatch.setattr(console.subprocess, "run", run)
    monkeypatch.setattr(ms, "build_order", lambda p: [{"number": "1.1", "title": "a", "depends_on": []}])
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt, not the old build order file.
    (tmp_path / triage.SPECS / "x").mkdir(parents=True, exist_ok=True)
    (tmp_path / triage.ORDER).write_text("Alpha\n")
    (tmp_path / triage.SPECS / "x" / "a.md").write_text("> Milestone: Alpha\n")
    console.milestones(tmp_path, lanes=[], reads=lambda root, lanes, branch: ({}, "", set()))
    assert [a for a, _ in seen] == [["api", "repos/{owner}/{repo}/milestones?state=all&per_page=100"], ["issue", "list"], ["issue", "list"]], seen
    assert all(cwd == str(tmp_path) for _a, cwd in seen), seen


def test_worktrees_skip_scratch_checkouts_under_tmp_and_the_refresh_thread_fills_the_cache(tmp_path, monkeypatch):
    """#6505: other sessions' temporary checkouts under /private/tmp or /tmp are not the owner's trees; the first page open never
    waits 30 s because the auto refresh fills the worktrees cache."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    (tmp_path / "harness.toml").write_text('[land]\nbranch = "integration"\n')
    (tmp_path / "mine").mkdir()
    listing = f"worktree {tmp_path}\nHEAD a\nbranch refs/heads/main\n\nworktree /private/tmp/claude-502/x/scratchpad/rb\nHEAD b\nbranch refs/heads/rb\n\nworktree {tmp_path}/mine\nHEAD c\nbranch refs/heads/lane-x\n"
    monkeypatch.setattr(Path, "is_dir", lambda self: True)
    d = console.worktrees(tmp_path, git=lambda repo, *a: listing if a[0] == "worktree" else "")
    assert [t["path"] for t in d["trees"]] == [str(tmp_path), f"{tmp_path}/mine"]
    monkeypatch.setattr(console, "ROOT", tmp_path)
    monkeypatch.setattr(console, "_TREES", {})
    monkeypatch.setattr(console, "milestones", lambda root: {"milestones": []})
    monkeypatch.setattr(console, "release", lambda root: {})
    monkeypatch.setattr(console, "worktrees", lambda root: {"ts": "t", "trees": ["filled"]})
    console.refresh("auto").join(5)
    assert console._TREES.get("data", {}).get("trees") == ["filled"], "the refresh thread filled the worktrees cache"


def test_one_spend_number_per_lane_and_per_batch_from_transcripts_and_the_workers_cost_rows(tmp_path, monkeypatch):
    """#6503: Spend today and a lane's USD/turns read the transcripts (external lanes, which write no cost row) plus the workers'
    end-of-session cost rows (managed lanes, whose transcripts the owner cannot read); each is attributed to the batch whose `sent`
    row it follows; the Tokens column is gone."""
    wt = "/w/ext"
    d = tmp_path / "-w-ext"
    d.mkdir()
    u = {"input_tokens": 1_000_000, "output_tokens": 0}
    day = time.strftime("%Y-%m-%d")
    local = lambda h: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.mktime(time.strptime(f"{day}T{h}:00:00", "%Y-%m-%dT%H:%M:%S"))))  # noqa: E731
    (d / "s.jsonl").write_text("\n".join(json.dumps({"timestamp": local(h) + ".0Z", "message": {"id": f"m{h}", "model": "claude-sonnet-5-5", "usage": u}}) for h in ("09", "11")) + "\n")
    rows = [{"ts": f"{day}T08:00:00", "event": "queue", "lane": "ext", "step": "b1", "state": "sent"},
            {"ts": f"{day}T10:00:00", "event": "queue", "lane": "ext", "step": "b2", "state": "sent"},
            {"ts": f"{day}T08:30:00", "event": "queue", "lane": "w", "step": "s1", "state": "sent"},
            {"ts": f"{day}T09:30:00", "event": "cost", "task": "w", "usd": 2.0, "turns": 10, "end": "done"},
            {"ts": f"{day}T10:30:00", "event": "queue", "lane": "w", "step": "s2", "state": "sent"},
            {"ts": f"{day}T11:30:00", "event": "cost", "task": "w", "usd": 0.5, "turns": 3, "end": "done"},
            {"ts": f"{day}T11:35:00", "event": "loop", "state": "tick"}]
    lanes = [{"id": "ext", "kind": "external", "worktree": wt, "cursor": 1, "paused": False, "steps": [_s("b1", "landed"), _s("b2", "done")]},
             {"id": "w", "kind": "worker", "worktree": "/nonexistent/w", "cursor": 1, "paused": False, "steps": [_s("s1", "landed"), _s("s2", "sent")]}]
    got = console.lane_usage(lanes, day=day, base=tmp_path, prices={"sonnet": [3, 15]}, rows=rows)
    assert got[0]["usd"] == 6.0 and got[0]["batches"] == {"b1": 3.0, "b2": 3.0}
    monkeypatch.setattr(console, "lane_usage", lambda lanes_, **k: got)
    monkeypatch.setattr(console, "_git_tiles", lambda: {})
    st = console.api_status(rows, lanes, commit=lambda w: ("", 0))
    ext, w = st["lanes"]
    assert ext["usd"] == 6.0 and ext["turns"] == 2 and ext["batch_usd"] == 3.0 and "tokens" not in ext
    assert w["usd"] == 2.5 and w["turns"] == 13 and w["batches"] == {"s1": 2.0, "s2": 0.5} and w["batch_usd"] == 0.5
    assert st["spend_today_usd"] == 8.5, "one number: transcripts plus cost rows"
    page = (Path(console.__file__).parent / "console.html").read_text()
    assert "<th>Tokens</th>" not in page and "l.tokens" not in page and "batch_usd" in page


def test_a_lane_nobody_is_on_reads_no_session_and_the_strip_offers_dispatch_and_park(tmp_path):
    """#6500: an external lane marked no_session reads `no-session` (since when), the Needs-you strip counts it and its buttons
    answer the lane's alert with the existing `alert` verb (dispatch, park)."""
    lanes = [{"id": "s", "worktree": "/nonexistent/s", "cursor": 0, "paused": False, "kind": "external", "pane": "", "no_session": "2026-11-09T08:23:00",
              "steps": [_s("batch-59", "queued")]}]
    st = console.api_status([], lanes, commit=lambda w: ("", 0))
    assert st["lanes"][0]["state"] == "no-session" and st["lanes"][0]["no_session"] == "2026-11-09T08:23:00"
    page = (Path(console.__file__).parent / "console.html").read_text()
    strip = page.split("Needs you")[0][-1500:] + page.split("Needs you")[1][:1500]
    assert '"no-session"' in strip and 'action: "dispatch"' in strip and 'action: "park"' in strip


def test_an_external_lane_row_carries_its_head_and_the_page_offers_land_now_through_the_done_verb(tmp_path):
    """#6501: the owner's branch waits forever for an intake; a Land now button posts the allow-listed `done` with the lane's HEAD."""
    wt = tmp_path / "wt"
    wt.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "integration", str(wt)], check=True)
    subprocess.run(["git", "-C", str(wt), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "first"], check=True)
    head = subprocess.run(["git", "-C", str(wt), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    lanes = [{"id": "ux", "worktree": str(wt), "cursor": 0, "paused": False, "kind": "external", "steps": [_s("batch-1", "queued")]}]
    st = console.api_status([], lanes)
    assert st["lanes"][0]["head"] == head
    page = (Path(console.__file__).parent / "console.html").read_text()
    assert 'act("done", { lane: l.lane, sha: l.head })' in page and "Land now" in page


def test_events_and_actions_hold_no_ticks_or_auto_refreshes_and_a_mid_lane_done_step_waits_for_the_check(tmp_path):
    """#6504: Last events had 11 ticks in 15 rows and Console actions 20 auto refreshes; a lane whose cursor step is done with
    batches behind it read 'done, not landed yet' (the finished-lane label); the blocked pill said 'question'."""
    brief = tmp_path / "b.md"
    brief.write_text("x\n")
    s = lambda step, state: {"step": step, "state": state, "issues": [1], "why": "", "brief": str(brief)}  # noqa: E731
    rows = [{"ts": f"2026-11-10T10:00:{i:02d}", "event": "loop", "state": "tick"} for i in range(20)]
    rows += [{"ts": "2026-11-10T09:00:00", "event": "queue", "lane": "a", "step": "b1", "state": "done", "detail": "x"},
             {"ts": "2026-11-10T09:00:01", "event": "loop", "state": "lane-error", "lane": "a", "detail": "boom"}]
    rows += [{"ts": f"2026-11-10T11:00:{i:02d}", "event": "console", "who": "auto", "verb": "refresh", "state": "ended", "ok": True} for i in range(25)]
    rows += [{"ts": "2026-11-10T08:00:00", "event": "console", "who": "owner", "verb": "pause", "state": "ended", "ok": True}]
    lanes = [{"id": "a", "worktree": "/nonexistent/a", "cursor": 0, "paused": False, "kind": "worker", "steps": [s("b1", "done"), s("b2", "queued")]}]
    st = console.api_status(rows, lanes, now=time.time(), commit=lambda wt: ("", 0))
    assert [e["event"] for e in st["events"]] == ["queue", "loop", "console"] and st["events"][1]["state"] == "lane-error", "no ticks, no auto refresh; a lane error and the owner's action stay"
    assert [c["verb"] for c in st["console"]] == ["pause"], "no auto refreshes; the owner's own actions stay"
    assert st["lanes"][0]["state"] == "done" and st["lanes"][0]["why"] == "done, waiting for the check", "mid-lane: not the finished-lane label"
    page = (Path(console.__file__).parent / "console.html").read_text()
    assert '"question"' not in page.split("function Pill")[1].split("}")[0]


def test_since_your_last_build_lists_each_issue_closed_after_the_last_dev_build_with_what_to_try_and_how_it_was_checked(tmp_path):
    """#6524: the Release tab's panel: issues the Fixes lines after the last green build row close, a line to try (the issue's
    'done looks like', else the spec behaviour's Test line), how it was checked from the commit bodies, grouped by milestone for
    Copy release notes; 'Part of' commits are listed as worked on, not closed."""
    repo = tmp_path / "repo"
    repo.mkdir()

    def g(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q", "-b", "integration")
    spec = repo / "docs/contributor_manual/specs/x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("- `x.run.arrows` [PARTIAL] (#2) — arrows start the selection. Test `fichero/Tests/UI/ArrowKeysUITests.swift::startsFromNothing`.\n")
    g("add", "."), g("commit", "-qm", "base")
    built = g("rev-parse", "HEAD")
    g("commit", "-q", "--allow-empty", "-m", "fix(app): arrows start the selection from nothing (Fixes #2)\n\nWINDOW TEST WRITTEN, NOT YET RUN: the manager runs it.\n\nBehaviour: x.run.arrows")
    g("commit", "-q", "--allow-empty", "-m", "fix(console): the status cache (Fixes #3)\n\nTests: test_status_page.py.")
    g("commit", "-q", "--allow-empty", "-m", "feat(harness): half of it (Part of #4)")
    g("update-ref", "refs/remotes/origin/integration", "HEAD")
    rows = [{"ts": "2026-11-09T08:11:04", "event": "build", "ok": True, "sha": built, "dmg": "/x.dmg"}]
    issues = {2: {"title": "Arrows from nothing", "body": "What is wrong: ...\n\nDone looks like: ↓ on an empty selection selects the first line.\n", "milestone": {"title": "Reader"}},
              3: {"title": "Slow status", "body": "no such line", "milestone": None}, 4: {"title": "Half", "body": "", "milestone": {"title": "Harness"}}}
    d = console.since_build(repo, rows, issue=lambda n: issues[n])
    assert d["build"] == {"sha": built[:9], "ts": "2026-11-09T08:11:04"}
    assert [i["number"] for i in d["issues"]] == [2, 3] and [i["number"] for i in d["worked_on"]] == [4]
    a, b = d["issues"]
    assert a["title"] == "Arrows from nothing" and a["try"] == "↓ on an empty selection selects the first line." and a["checked"] == "window test written, not run" and a["milestone"] == "Reader"
    assert b["try"] == "" and b["checked"] == "unit tests only" and b["milestone"] == ""
    rel = console.release(repo, pr=[], rows=rows, issue=lambda n: issues[n])
    assert rel["since_build"]["issues"][0]["number"] == 2, "release() carries it, so the cached console-release.json does"
    assert console.since_build(repo, [], issue=lambda n: issues[n]) == {"build": None, "issues": [], "worked_on": []}, "no build recorded: nothing to list"
    page = (Path(console.__file__).parent / "console.html").read_text()
    assert "Since your last build" in page and "Copy release notes" in page and "navigator.clipboard.writeText" in page


def test_a_step_with_no_issue_reads_no_issue_never_done():
    """2026-11-27: every Builder step with no issue on it read `done`, 11.9 among them while #6895 was open and on no step."""
    assert console.step_state(True, None, False, "", has_issues=False) == "no issue"
    assert console.step_state(True, "checking", False, "", has_issues=False) == "running", "a live queue step still shows"
    assert console.step_state(True, None, False, "landed") == "done"


def test_a_closed_issue_is_landed_by_any_land_branch_commit_citing_it_or_its_close_comments_sha():
    """2026-11-27: the train work landed citing the umbrella #6589, so the closed #6888/#6889 read `done, not landed yet` forever."""
    land = "\x1eaaa111\x00feat: the train (#6589)\n\nPart of #6589\x1ebbb222\x00fix: x (#7001)\n"
    branches = {"lane-a": "\x1eccc333\x00fix: y\n\nFixes #7002\n"}
    st = console.statuses(set(), {6888, 7001, 7002, 6589}, branches, land, unreleased={"aaa111", "bbb222"})
    assert st[6888] == ("done, not landed yet", ""), "nothing on the land branch names it: not landed (owner 2026-11-03)"
    said = console.statuses(set(), {6888}, {}, land, set(), built_in={6888: "aaa111"})
    assert said[6888] == ("released", "aaa111"), "its close comment's `Built in <sha>`, a land-branch commit, is where it landed"
    assert console.statuses(set(), {6888}, {}, land, set(), built_in={6888: "fff999"})[6888][0] == "done, not landed yet"
    assert st[7001] == ("landed", "bbb222"), "a `(#N)` subject on the land branch is where it landed"
    assert st[6589][0] == "landed" and st[7002][0] == "done, not landed yet", "a lane's unlanded Fixes commit: not landed yet"


def test_a_step_label_another_spec_gave_an_issue_does_not_place_it_on_this_specs_step():
    """2026-11-27: agent-profiles Step 1.5 (#6626, label step:1.5) sat on the Builder spec's own Step 1.5."""
    foreign = {"number": 6626, "title": "agent-profiles Step 1.5: Swift rungs", "labels": [{"name": "step:1.5"}, {"name": "type:feature"}],
               "body": "Step: 1.5\nSpec: docs/contributor_manual/specs/harness/agent-profiles.md, Step 1.5\n"}
    got = console.own_steps(foreign, "Builder", "harness/building-fichero-locally.md")
    assert [lb["name"] for lb in got["labels"]] == ["type:feature"] and "Step: 1.5" not in got["body"]
    mine = {"number": 6895, "title": "Builder scale: a model per step kind", "labels": [{"name": "step:11.9"}],
            "body": "Spec: harness/building-fichero-locally.md 'Scale-out'"}
    assert console.own_steps(mine, "Builder", "harness/building-fichero-locally.md") is mine


def test_the_history_views_carry_phases_runners_and_hand_landings(tmp_path, monkeypatch):
    """local.speed.history-shows-phases-and-runners: a fixture journal of two steps and two runners gives the three tables."""
    from fichero_builder import history
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(history, "_CONN", {})

    def q(ts, step, state):
        return {"ts": f"2026-11-20T{ts}", "event": "queue", "lane": "a", "step": step, "state": state}

    def rung(ts, runner, secs):
        return {"ts": f"2026-11-20T{ts}", "event": "activity", "kind": "check", "state": "rung", "rung": "unit", "runner": runner, "seconds": secs, "ok": True}
    rows = [q("10:00:00", "s1", "queued"), q("10:01:00", "s1", "sent"), q("10:11:00", "s1", "said-done"), q("10:12:00", "s1", "checking"),
            q("10:22:00", "s1", "train"), q("10:32:00", "s1", "landed"),
            q("11:00:00", "s2", "queued"), q("11:03:00", "s2", "sent"), q("11:33:00", "s2", "said-done"), q("11:34:00", "s2", "checking"),
            q("11:44:00", "s2", "train"), q("11:54:00", "s2", "landed"),
            rung("10:15:00", "m4", 100), rung("10:16:00", "m4", 200), rung("11:35:00", "imac", 50),
            {"ts": "2026-11-20T10:32:00", "event": "check", "head": "1" * 40, "ok": True},
            {"ts": "2026-11-20T10:32:30", "event": "landed", "sha": "1" * 40, "step": "done", "ok": True},
            {"ts": "2026-11-20T11:54:30", "event": "landed", "sha": "2" * 40, "step": "done", "ok": True}]
    journal.path().write_text("".join(json.dumps(r) + "\n" for r in rows))
    try:
        history.update()
        v = history.views("all")
    finally:
        for c in history._CONN.values():
            c.close()
    ph = {p["phase"]: p for p in v["phases"]}
    assert ph["writing"]["n"] == 2 and ph["writing"]["median_s"] == 1200 and ph["writing"]["p90_s"] == 1680, "10 min and 30 min: median 20 min, p90 by interpolation"
    assert ph["queued"]["median_s"] == 120 and ph["checking"]["median_s"] == 600 and ph["train"]["median_s"] == 600
    assert {r["runner"]: (r["rungs"], r["seconds"]) for r in v["runners"]} == {"m4": (2, 300), "imac": (1, 50)}
    assert v["hand_landings"] == 1, "the landed row at sha 2 has no check row"


def test_the_history_headline_is_landed_steps_and_landed_code_commits_a_day(tmp_path, monkeypatch):
    """local.speed.history-shows-phases-and-runners: per bucket the landed steps and the code commits they carried; a landed row
    written before rows counted commits is counted apart, never as zero commits."""
    from fichero_builder import history
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(history, "_CONN", {})
    rows = [{"ts": "2026-11-20T10:00:00", "event": "landed", "sha": "1" * 40, "step": "done", "ok": True, "code_commits": 3},
            {"ts": "2026-11-20T11:00:00", "event": "landed", "sha": "2" * 40, "step": "done", "ok": True, "code_commits": 0},
            {"ts": "2026-11-21T10:00:00", "event": "landed", "sha": "3" * 40, "step": "done", "ok": True, "code_commits": 2},
            {"ts": "2026-11-21T11:00:00", "event": "landed", "sha": "4" * 40, "step": "done", "ok": True},
            {"ts": "2026-11-21T11:00:01", "event": "landed", "sha": "4" * 40, "step": "push", "ok": True}]
    journal.path().write_text("".join(json.dumps(r) + "\n" for r in rows))
    try:
        history.update()
        v = history.views("30", today="2026-11-21")
    finally:
        for c in history._CONN.values():
            c.close()
    assert v["buckets"] == ["2026-11-20", "2026-11-21"]
    assert v["landings"] == [2, 2] and v["code_commits"] == [3, 2]
    assert v["commits_uncounted"] == 1, "the landed row at sha 4 carries no count"


def test_a_slow_status_recompute_never_blocks_a_request_once_an_answer_exists(monkeypatch):
    """local.speed.console-status-never-waits: past the TTL a request gets the last answer with its age at once; one thread recomputes."""
    monkeypatch.setattr(console, "_STATUS", {"at": 0.0, "data": None})
    gate, calls = threading.Event(), []

    def slow(*a, **k):
        calls.append(1)
        if len(calls) > 1:
            gate.wait(10)
        return {"n": len(calls)}
    monkeypatch.setattr(console, "api_status", slow)
    monkeypatch.setattr(console, "rows_of", lambda root: [])
    monkeypatch.setattr(console.queue, "load", lambda: [])
    assert console.status_cached()["partial"] is True, "#8331: the first-ever request is the light answer; the compute runs in the background"
    for _ in range(100):
        if console._STATUS["data"] == {"n": 1}:
            break
        time.sleep(0.05)
    assert console.status_cached() == {"n": 1}
    console._STATUS["at"] -= 60
    t0 = time.time()
    a, b = console.status_cached(), console.status_cached()
    assert time.time() - t0 < 2 and a["n"] == b["n"] == 1 and a["status_age_s"] >= 60, "stale answers at once, with their age"
    gate.set()
    for _ in range(100):
        if console._STATUS["data"] == {"n": 2}:
            break
        time.sleep(0.05)
    assert len(calls) == 2 and console._STATUS["data"] == {"n": 2} and "status_age_s" not in console.status_cached(), "one background recompute, then fresh"


def test_the_page_shows_the_lanes_from_api_now_while_status_is_still_loading():
    page = (Path(console.__file__).parent / "console.html").read_text()
    assert 'fetch("/api/now")' in page and "NowEarly" in page


def test_status_reports_the_days_alerts_per_landing_without_those_a_rule_answered_and_its_auto_rows_per_landing():
    """local.scale.builder-answers-what-a-rule-can (#6893): the day's alerts a person had to answer (an alert a rule answered does not
    count), and the rules' own `auto` rows, each per step landed that day; None on a day nothing landed."""
    rows = [
        {"ts": "2026-11-01T09:00:00", "event": "alert", "id": "old", "what": "red"},
        {"ts": "2026-11-01T09:01:00", "event": "queue", "lane": "a", "step": "s0", "state": "landed"},
        {"ts": f"{DAY}T09:00:00", "event": "alert", "id": "x-1", "what": "red at pytest"},
        {"ts": f"{DAY}T09:01:00", "event": "alert", "id": "x-2", "what": "the check runner imac is unreachable"},
        {"ts": f"{DAY}T09:01:01", "event": "alert-answer", "id": "x-2", "action": "dismiss", "ok": True, "rule": "runner-down"},
        {"ts": f"{DAY}T09:02:00", "event": "alert", "id": "x-3", "what": "a question"},
        {"ts": f"{DAY}T09:03:00", "event": "auto", "rule": "environment-red-retries", "lane": "a", "step": "s1"},
        {"ts": f"{DAY}T10:00:00", "event": "queue", "lane": "a", "step": "s1", "state": "landed"},
        {"ts": f"{DAY}T11:00:00", "event": "queue", "lane": "a", "step": "s2", "state": "landed"},
        {"ts": f"{DAY}T11:00:01", "event": "queue", "lane": "a", "step": "s3", "state": "landed-refused"},
    ]
    st = console.status(rows, [], today=DAY)
    assert st["per_landing_today"] == {"landings": 2, "alerts": 2, "auto": 1, "alerts_per_landing": 1.0, "auto_per_landing": 0.5}
    assert console.status(rows, [], today="2026-11-03")["per_landing_today"] == {"landings": 0, "alerts": 0, "auto": 0,
                                                                                  "alerts_per_landing": None, "auto_per_landing": None}


def test_status_reports_the_pile_the_landing_rate_and_the_writers_with_the_last_capacity_reason():
    """local.flow.writers-follow-the-checks (#6589): `builder status` shows the steps waiting to land (a check, a train or its landing),
    what the trains land per hour, and the writers with the reason of the last `capacity` row; the rate is None with fewer than 10 trains."""
    lanes = [{"id": "a", "cursor": 0, "steps": [{"step": "s0", "state": "done"}, {"step": "s1", "state": "train"}, {"step": "s2", "state": "queued"}]}]
    trains = [{"event": "train", "result": "green", "seconds": 1800} for _ in range(10)]
    cap = {"event": "capacity", "writers": 3, "was": 4, "reason": "pile", "detail": "writers 4 -> 3: pile: 2 step(s) wait to land"}
    st = console.status([*trains, cap], lanes, today=DAY)
    assert st["pace"]["pile"] == 2 and st["pace"]["landing_per_h"] is not None
    assert st["pace"]["writers"] == 3 and st["pace"]["writers_why"] == cap["detail"]
    st = console.status([], lanes, today=DAY)
    assert st["pace"] == {"pile": 2, "landing_per_h": None, "writers": None, "writers_why": ""}


def test_a_download_sha_with_header_characters_is_refused_not_echoed(tmp_path, monkeypatch):
    """CodeQL py/http-response-splitting: /download/<sha> puts the sha in Content-Disposition, so only hex is accepted."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    dmg = tmp_path / "Fichero-dev.dmg"
    dmg.write_bytes(b"x")
    journal.append("build", sha="b" * 40, dmg=str(dmg), ok=True, dirty=False)
    monkeypatch.setattr(console, "ROOT", tmp_path)
    srv = console.server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(f"http://127.0.0.1:{srv.server_address[1]}/download/" + "b" * 9 + "%0d%0aX-Injected:%20y", timeout=5)
        assert e.value.code == 404
    finally:
        srv.shutdown()


def test_the_lanes_card_lists_moving_lanes_first_then_those_needing_the_owner_then_the_rest():
    """#8735 (`console.abandoned-after-six-hours`): the page sorts lanes by `LANE_ORDER`; a lane whose process died past
    STALE_HOURS is not moving, so it never sorts among the working ones."""
    import re
    page = (Path(console.__file__).parent / "console.html").read_text()
    body = re.search(r"const LANE_ORDER = \{(.*?)\};", page).group(1)
    order = {k or j: int(v) for k, j, v in re.findall(r'(?:"([^"]+)"|(\w[\w-]*)):\s*(\d+)', body)}
    assert "LANE_ORDER[a.state] ?? 5) - (LANE_ORDER[b.state] ?? 5)" in page, "the page sorts by LANE_ORDER, an unknown state as idle"
    states = ["landed", "idle", "parked", "queued", "done, not landed yet", "blocked", "working"]
    assert sorted(states, key=lambda s: order.get(s, 5)) == ["working", "blocked", "done, not landed yet", "queued", "parked", "idle", "landed"]
    assert {order[s] for s in ("working", "running", "sent", "checking", "reviewing")} == {0}, "moving first"
    assert order["blocked"] == order["no-session"] == 1 and max(order[s] for s in ("working", "blocked")) < order["queued"], "then the owner's"
