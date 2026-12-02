"""local.github-sync.*: `builder github-sync` over a faked gh. Milestones get their order line and a due date from the plan and the landing
rate; alerts become batched issues, never one each; a Dependabot major becomes a held issue; a dry run changes nothing."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import time

import pytest

from fichero_builder import deps, github_sync as gs, journal

TOML = '[land]\nbranch = "integration"\n[github_sync]\nenabled = true\n'
BUILD_ORDER = "# Build order\n\n## In order\n\n1. `alpha` — first\n2. `beta` — second\n3. `gamma` — third\n\n## Parked\n\n`later`\n"
ROADMAP = "phases:\n  - id: p1\n    exit: x\n    milestones: [alpha]\n  - id: p2\n    exit: x\n    milestones: [beta, gamma]\n"
NOW = time.mktime((2026, 12, 1, 12, 0, 0, 0, 0, -1))
MS = [{"number": 1, "title": "alpha", "description": "old words", "due_on": None, "state": "open", "open_issues": 6},
      {"number": 2, "title": "beta", "description": "Tier 9 · step 9\n\nkeep me", "due_on": "2026-12-01T00:00:00Z", "state": "open", "open_issues": 7},
      {"number": 4, "title": "stray", "description": "", "due_on": None, "state": "open", "open_issues": 2}]
ALERTS = [{"number": n, "rule": "py/path-injection", "path": f"src/f{n % 4}.py", "line": n} for n in range(1, 8)] + \
         [{"number": 20, "rule": "py/unused", "path": "src/x.py", "line": 3}]
PRS = [{"number": 7, "title": "Bump duckdb from 1.4.1 to 2.0.0", "headRefName": "dependabot/uv/duckdb-2", "baseRefName": "integration",
        "url": "https://github.com/o/r/pull/7", "body": "Bumps [duckdb](https://x) from 1.4.1 to 2.0.0.\n- [Release notes](https://github.com/duckdb/duckdb/releases)"},
       {"number": 8, "title": "Bump the python-minor group with 1 update", "headRefName": "dependabot/uv/g", "baseRefName": "integration",
        "url": "u", "body": "Updates `httpx` from 0.27.0 to 0.27.2"},
       {"number": 9, "title": "Bump actions/checkout from 4 to 5", "headRefName": "dependabot/github_actions/c", "baseRefName": "integration",
        "url": "u", "body": "Bumps [actions/checkout](https://x) from 4 to 5."}]


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "harness.toml").write_text(TOML)
    d = tmp_path / "docs/contributor_manual/specs"
    d.mkdir(parents=True)
    (d / "build-order.md").write_text(BUILD_ORDER)
    (d / "roadmap.yaml").write_text(ROADMAP)
    for _ in range(14):  # 14 landings in the last 7 days: 2 a day
        journal.append("landed", sha="a", step="done", ok=True)
    return tmp_path


def fake_gh(calls, alerts=ALERTS, batches=(), milestones=MS, held=(), analyses=()):
    def jl(rows):
        return "\n".join(json.dumps(r) for r in rows)

    def run(argv, **k):
        a = argv[1:]
        calls.append(a)
        out = ""
        if a[0] == "api" and a[1].startswith("repos/{owner}/{repo}/milestones?"):
            out = jl(milestones)
        elif a[0] == "api" and "code-scanning/analyses" in a[1]:
            out = jl(analyses)
        elif a[0] == "api" and "code-scanning" in a[1]:
            out = jl(alerts)
        elif a[:2] == ["issue", "list"] and "security" in a:
            out = jl(batches[:int(a[a.index("--limit") + 1])])  # gh stops at --limit, as the real one does
        elif a[:2] == ["issue", "list"] and "dependencies" in a:
            out = jl([{"number": 90, "body": f"<!-- sync-dep-pr: {n} -->"} for n in held][:int(a[a.index("--limit") + 1])])
        elif a[:2] == ["pr", "list"]:
            out = json.dumps(PRS)
        return subprocess.CompletedProcess(argv, 0, out, "")
    return run


def writes(calls):
    return [c for c in calls if c[:2] in (["issue", "create"], ["issue", "close"], ["label", "create"]) or (c[0] == "api" and "-X" in c)]


def test_the_order_line_is_the_phase_and_the_place_in_the_order_and_replaces_an_old_one():
    lines = gs.order_lines([{"milestones": ["alpha"]}, {"milestones": ["beta", "gamma"]}], ["alpha", "beta", "gamma"])
    assert lines == {"alpha": "Tier 1 · step 1", "beta": "Tier 2 · step 2", "gamma": "Tier 2 · step 3"}
    assert gs.with_order_line("Tier 9 · step 9\n\nkeep me", "Tier 2 · step 2") == "Tier 2 · step 2\n\nkeep me"
    assert gs.with_order_line("", "Tier 1 · step 1") == "Tier 1 · step 1"
    with pytest.raises(ValueError, match="no roadmap phase"):
        gs.order_lines([{"milestones": ["alpha"]}], ["alpha", "beta"])


def test_due_dates_come_from_the_open_issues_before_and_the_landing_rate():
    lines = {"alpha": "Tier 1 · step 1", "beta": "Tier 2 · step 2", "gamma": "Tier 2 · step 3"}
    existing = {m["title"]: m for m in MS}
    rows = gs.plan_milestones(lines, existing, 2.0, dt.date(2026, 12, 1))
    assert [(r["title"], r["action"], r["due"]) for r in rows] == [("alpha", "update", "2026-12-04"), ("beta", "update", "2026-12-08"), ("gamma", "create", "2026-12-08")]
    assert gs.plan_milestones(lines, existing, 0, dt.date(2026, 12, 1))[1]["due"] is None, "no landings: the date is not touched"
    assert gs.landing_rate([{"event": "landed", "step": "done", "ok": True, "ts": "2026-11-20T00:00:00"}], NOW) == 0, "older than 7 days"


def test_dry_run_prints_the_plan_and_writes_nothing(root):
    calls, said = [], []
    assert gs.main_run(root, run=fake_gh(calls), out=said.append, now=NOW) == 0
    assert writes(calls) == [] and not (root / gs.EXPORT).exists()
    assert not [r for r in journal.read() if r["event"] == "github-sync"]
    text = "\n".join(said)
    assert "would update milestone 'alpha': Tier 1 · step 1, due 2026-12-04" in text and "would create milestone 'gamma'" in text
    assert "not in the plan (left as it is): milestone 'stray'" in text
    assert "next milestone: alpha due 2026-12-04; security batches open: 3" in text and "deps PRs waiting: 3" in text


def test_apply_patches_creates_files_batches_not_alerts_and_holds_the_major(root):
    calls, said = [], []
    assert gs.main_run(root, apply=True, run=fake_gh(calls), out=said.append, now=NOW) == 0
    w = writes(calls)
    assert ["api", "-X", "PATCH", "repos/{owner}/{repo}/milestones/1", "-f", "description=Tier 1 · step 1\n\nold words", "-f", "due_on=2026-12-04T00:00:00Z"] in w
    assert any(c[:4] == ["api", "-X", "POST", "repos/{owner}/{repo}/milestones"] and "title=gamma" in c for c in w)
    assert any(c[:4] == ["api", "-X", "POST", "repos/{owner}/{repo}/milestones"] and "title=security" in c for c in w), "the security milestone is made"
    issues = [c for c in w if c[:2] == ["issue", "create"]]
    sec = [c for c in issues if "security" in c]
    assert len(sec) == 3, "8 alerts in three batches (4 + 3 of one rule, 1 of another), not eight issues"
    assert all("--milestone" in c and c[c.index("--milestone") + 1] == "security" for c in sec)
    dep = [c for c in issues if "dependencies" in c]
    assert len(dep) == 1 and "duckdb 1.4.1 -> 2.0.0" in dep[0][3] and "<!-- sync-dep-pr: 7 -->" in dep[0][5], "only the major: not the group, not the Actions bump"
    assert not [c for c in calls if c[:2] == ["pr", "merge"]]
    assert json.loads((root / gs.EXPORT).read_text())[0] == {"title": "alpha", "state": "open", "description": "Tier 1 · step 1\n\nold words"}
    row = [r for r in journal.read() if r["event"] == "github-sync"][-1]
    assert (row["next_milestone"], row["next_due"], row["security_open"], row["deps_waiting"]) == ("alpha", "2026-12-04", 3, 3)


def test_a_batch_has_three_to_five_alerts_of_one_rule_and_a_second_pass_files_nothing_again(root):
    seven = [{"number": n, "rule": "r", "path": "p", "line": n} for n in range(7)]
    assert [len(b) for b in gs.plan_batches(seven, [])["new"]] == [4, 3]
    assert [len(b) for b in gs.plan_batches(seven + [{"number": 99, "rule": "q", "path": "p", "line": 1}], [])["new"]] == [1, 4, 3], "a rule with one alert: one batch of one"
    assert all(3 <= s <= 5 for s in gs.chunk(97, 3, 5))
    held = [{"number": 50, "alerts": {0, 1, 2, 3}}, {"number": 51, "alerts": {4, 5, 6}}]
    assert gs.plan_batches(seven, held) == {"new": [], "close": []}
    closed_all = gs.plan_batches(seven[:4], held)
    assert closed_all == {"new": [], "close": [51]}, "the issue whose alerts all closed closes; the other keeps its open ones"
    calls = []
    batches = [{"number": 50, "title": "t", "body": "x\n<!-- sync-alerts: 1,2,3,4,5,6,7 -->"}, {"number": 51, "title": "t", "body": "<!-- sync-alerts: 20 -->"}]
    gs.main_run(root, apply=True, run=fake_gh(calls, batches=batches, held=[7]), out=lambda s: None, now=NOW)
    assert [c for c in writes(calls) if c[:2] == ["issue", "create"]] == [], "the alerts and the PR are already filed"


def test_a_closed_alert_batch_is_closed_and_no_landings_leave_due_dates_alone(root, monkeypatch):
    calls, said = [], []
    batches = [{"number": 51, "title": "t", "body": "<!-- sync-alerts: 77 -->"}]
    monkeypatch.setattr(journal, "path", lambda: root / "empty.jsonl")
    gs.main_run(root, apply=True, run=fake_gh(calls, alerts=[], batches=batches), out=said.append, now=NOW)
    assert ["issue", "close", "51", "--comment", "Every alert of this batch is closed (builder github-sync)."] in calls
    assert any("no step landed in the last 7 days" in s for s in said)
    assert not any("due_on=" in " ".join(c) for c in calls if c[0] == "api" and "-X" in c)


def test_the_check_fails_when_the_export_disagrees_with_the_plan():
    lines = {"alpha": "Tier 1 · step 1", "beta": "Tier 2 · step 2"}
    good = [{"title": "alpha", "state": "open", "description": "Tier 1 · step 1\n\nx"}, {"title": "beta", "state": "open", "description": "Tier 2 · step 2"}]
    assert gs.check_export(lines, good) == []
    bad = gs.check_export(lines, [good[0], {"title": "beta", "state": "open", "description": "Tier 1 · step 2"}, {"title": "zzz", "state": "open", "description": ""}])
    assert len(bad) == 1 and "'beta'" in bad[0] and "Tier 2 · step 2" in bad[0]
    assert "not in the cached" in gs.check_export(lines, good[:1])[0]


def test_deps_holds_a_major_for_github_sync_and_still_queues_a_red_one():
    pr = PRS[0]
    assert deps.decide(pr, [{"name": "b", "bucket": "pass"}], "integration")[0] == "hold"
    assert deps.decide(PRS[1], [{"name": "b", "bucket": "fail"}], "integration")[0] == "queue"


def test_the_loop_runs_it_hourly_with_apply_and_not_when_off(root):
    from fichero_builder import queue

    ran = []
    procs = queue.Procs(start=None, alive=None, send=None, rebase=None, row=None, chain=None, landed=None, end_of=None, stop=None,
                        github_sync=lambda: ran.append(1) or 0, github_sync_s=3600.0)
    queue.github_sync_when_due(procs, None)
    queue.github_sync_when_due(procs, None)
    assert ran == [1], "once an hour"
    assert queue.github_sync_job(root)[0] is not None and queue.github_sync_job(root)[1] == 3600.0
    (root / "harness.toml").write_text(TOML.replace("enabled = true", "enabled = false"))
    assert queue.github_sync_job(root)[0] is None


def test_the_guard_script_passes_without_an_export_and_fails_when_the_export_disagrees(root):
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "check_milestones_match_plan.py"

    def run():
        return subprocess.run([sys.executable, str(script), str(root)], capture_output=True, text=True)
    r = run()
    assert r.returncode == 0 and "nothing to compare" in r.stdout
    exp = root / gs.EXPORT
    exp.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"title": "alpha", "state": "open", "description": "Tier 1 · step 1"}, {"title": "beta", "state": "open", "description": "Tier 2 · step 2"},
            {"title": "gamma", "state": "open", "description": "Tier 2 · step 3"}]
    exp.write_text(json.dumps(rows))
    assert run().returncode == 0
    rows[1]["description"] = "Tier 1 · step 2"
    exp.write_text(json.dumps(rows))
    r = run()
    assert r.returncode == 1 and "'beta'" in r.stdout and "builder github-sync --apply" in r.stdout


def test_now_shows_the_next_milestone_its_due_date_the_security_batches_and_the_deps_waiting(root):
    from fichero_builder import console

    assert console.now_view(journal.read(), [])["github"] == {}, "before the first pass"
    gs.main_run(root, apply=True, run=fake_gh([]), out=lambda s: None, now=NOW)
    g = console.now_view(journal.read(), [])["github"]
    assert (g["next_milestone"], g["next_due"], g["security_open"], g["deps_waiting"]) == ("alpha", "2026-12-04", 3, 3)


def test_a_codeql_extraction_error_is_one_issue_per_category_and_closes_when_the_newest_analysis_is_clean(root):
    bad = [{"category": "/language:python", "error": "parse error in geo.py", "warning": ""}, {"category": "/language:python", "error": "", "warning": ""}]
    calls = []
    gs.main_run(root, apply=True, run=fake_gh(calls, analyses=bad), out=lambda s: None, now=NOW)
    made = [c for c in calls if c[:2] == ["issue", "create"] and "extraction" in c[3]]
    assert len(made) == 1 and "sync-extraction: /language:python" in made[0][5]
    filed = [{"number": 60, "title": "t", "body": "<!-- sync-extraction: /language:python -->"}]
    calls = []
    gs.main_run(root, apply=True, run=fake_gh(calls, analyses=bad, batches=filed), out=lambda s: None, now=NOW)
    assert not [c for c in calls if c[:2] == ["issue", "create"] and "extraction" in c[3]], "filed once"
    calls = []
    gs.main_run(root, apply=True, run=fake_gh(calls, analyses=bad[1:], batches=filed), out=lambda s: None, now=NOW)
    assert ["issue", "close", "60"] == [c for c in calls if c[:2] == ["issue", "close"]][0][:3]


def test_the_security_lane_takes_the_oldest_open_batch_only_when_idle_and_never_twice(root):
    (root / "harness.toml").write_text(TOML + 'security_lane = "security"\n[jail]\nworkroot = "/w"\n')
    batches = [{"number": 52, "title": "later", "body": "<!-- sync-alerts: 20 -->"}, {"number": 50, "title": "oldest", "body": "<!-- sync-alerts: 1,2,3 -->"}]
    queued = []
    def enq(lane, tree, step, path):
        queued.append((lane, tree, step, open(path).read()))

    def idle(_lane):
        return (True, set())

    def busy(_lane):
        return (False, set())

    def ran(_lane):
        return (True, {"sec-50"})

    gs.main_run(root, apply=True, run=fake_gh([], batches=batches), out=lambda s: None, now=NOW, lane_of=busy, enqueue=enq)
    assert queued == [], "a busy lane takes nothing"
    gs.main_run(root, run=fake_gh([], batches=batches), out=lambda s: None, now=NOW, lane_of=idle, enqueue=enq)
    assert queued == [], "a dry run queues nothing"
    gs.main_run(root, apply=True, run=fake_gh([], batches=batches), out=lambda s: None, now=NOW, lane_of=idle, enqueue=enq)
    assert [q[:3] for q in queued] == [("security", "/w/wt-security", "sec-50")] and "Fixes #50" in queued[0][3] and "alert #1" in queued[0][3]
    queued.clear()
    gs.main_run(root, apply=True, run=fake_gh([], batches=batches), out=lambda s: None, now=NOW, lane_of=ran, enqueue=enq)
    assert [q[2] for q in queued] == ["sec-52"], "the next oldest once sec-50 has run"
    g = __import__("fichero_builder.console", fromlist=["x"]).now_view(journal.read(), [])["github"]
    assert g["security_oldest"] == 50 and g["security_lane"] == "taking" and g["extraction_errors"] == 0


def test_the_lane_state_reads_the_queue(root, monkeypatch):
    from fichero_builder import queue

    monkeypatch.setattr(queue, "load", lambda: [{"id": "security", "cursor": 1, "steps": [{"step": "sec-1"}]}, {"id": "x", "cursor": 0, "steps": [{"step": "a"}]}])
    assert gs.lane_state("security") == (True, {"sec-1"}) and gs.lane_state("x") == (False, {"a"}) and gs.lane_state("none") == (True, set())


def test_an_extraction_error_with_no_new_alert_batch_still_creates_the_security_milestone_first(root):
    bad = [{"category": "/language:python", "error": "parse error in geo.py", "warning": ""}]
    calls = []
    gs.main_run(root, apply=True, run=fake_gh(calls, alerts=[], analyses=bad), out=lambda s: None, now=NOW)
    w = [c[:2] for c in calls if c[:2] in (["issue", "create"], ["api", "-X"])]
    made = [i for i, c in enumerate(calls) if c[:2] == ["issue", "create"] and "extraction" in c[3]]
    ms = [i for i, c in enumerate(calls) if c[:3] == ["api", "-X", "POST"] and "title=security" in c]
    assert made and ms and ms[0] < made[0], w


def test_more_filed_batches_than_a_page_are_all_read_so_nothing_is_filed_twice(root):
    """gh stops at --limit: a cap below the number of filed batches drops the oldest, and the next pass files them again."""
    alerts = [{"number": n, "rule": "r", "path": "p", "line": n} for n in range(1500)]
    batches = [{"number": 1000 + n, "title": "t", "body": f"<!-- sync-alerts: {n} -->"} for n in range(1500)]
    calls = []
    gs.main_run(root, apply=True, run=fake_gh(calls, alerts=alerts, batches=batches, held=[7]), out=lambda s: None, now=NOW)
    assert [c for c in writes(calls) if c[:2] == ["issue", "create"]] == []


def test_an_order_line_followed_by_windows_line_endings_is_replaced_not_doubled():
    got = gs.with_order_line("Tier 1 · step 2\r\n\r\nbody", "Tier 1 · step 3")
    assert got.count("Tier 1") == 1 and "step 3" in got and "body" in got
