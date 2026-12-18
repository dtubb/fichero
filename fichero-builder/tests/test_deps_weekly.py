"""deps.weekly.*, deps.scan.*, deps.backlog.no-pr-older-than-7-days, deps.console.panel, deps.command.dry-run: the five parts of
`builder deps` over a faked gh and a faked shell. One test per part, plus the reliability rules (a network failure is NOT RUN, a second
run in the same week changes nothing, the dry run exits 0 offline with every part not run)."""
from __future__ import annotations

import json
import subprocess
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from fichero_builder import deps, journal, queue
from fichero_builder import deps_weekly as w

NOW = datetime.now(timezone.utc)
TOML = ('[land]\nbranch = "integration"\n[deps]\nenabled = true\npython = true\nswift = true\nsupport = true\nbacklog = true\nscan = true\n'
        'support_build = "3.12-b9"\n[machines]\nimac = { ssh = "imac" }\nair = { ssh = "air" }\n')
UV = "Resolved 400 packages\nUpdate httpx v0.27.0 -> v0.27.2\nUpdate fastapi v0.115.0 -> v1.0.0\nUpdate duckdb v1.4.0 -> v2.0.0\nUpdate numpy v2.1.0 -> v2.1.3\n"
ALERTS: list = []


def iso(days: float) -> str:
    return (NOW - timedelta(days=days)).isoformat()


class World:
    """gh and sh in memory: an issue filed is listed by the next call; comments and merges are recorded."""

    def __init__(self, prs=(), issues=(), releases=(), uv=UV, osv=None, xcode=None, down=False):
        self.prs, self.issues, self.releases, self.uv, self.osv, self.down = list(prs), list(issues), list(releases), uv, osv or {"results": []}, down
        self.xcode = xcode or {"imac": "27B48", "air": "27B48"}
        self.calls: list[tuple] = []

    def gh(self, *a) -> str:
        self.calls.append(a)
        if self.down:
            raise w.NotRun("gh failed: could not resolve host")
        if a[:2] == ("issue", "list"):
            return json.dumps(self.issues)
        if a[:2] == ("issue", "create"):
            n = 100 + len(self.issues)
            self.issues.append({"number": n, "title": a[a.index("--title") + 1], "body": a[a.index("--body") + 1], "createdAt": iso(0)})
            return f"https://github.com/o/r/issues/{n}\n"
        if a[:2] == ("pr", "list"):
            return json.dumps(self.prs)
        if a[:2] == ("pr", "checks"):
            return json.dumps([{"name": "builder", "bucket": "pass"}])
        if a[0] == "api":
            return json.dumps(self.releases)
        return ""

    def sh(self, argv, cwd):
        self.calls.append(tuple(argv))
        if self.down:
            return 1, "network is unreachable"
        if argv[0] == "uv":
            return 0, self.uv
        if argv[0] == "osv-scanner":
            return (1 if self.osv["results"] else 0), json.dumps(self.osv)
        return 0, self.xcode[argv[5]] + "\n"

    def mutations(self):
        return [c for c in self.calls if c[:2] in (("issue", "create"), ("pr", "merge"), ("pr", "comment"))]


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "harness.toml").write_text(TOML)
    (tmp_path / "fichero-server").mkdir()
    (tmp_path / "fichero-server" / "pyproject.toml").write_text('[tool.mypy]\npython_version = "3.12"\n')
    (tmp_path / w.EXCEPTIONS).write_text('[[hold]]\npackage = "duckdb"\nbelow = "2"\nreason = "storage"\nreview = "2099-01-01"\n')
    (tmp_path / "osv-scanner.toml").write_text("")
    for f in w.LOCKS:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("x")
    ALERTS.clear()
    monkeypatch.setattr(queue, "alert", lambda *a, **k: ALERTS.append(a) or "id")
    return tmp_path


def go(root, world, only=w.PARTS, dry=False):
    return w.run_parts(root, tomllib.loads((root / "harness.toml").read_text()), world.gh, world.sh, only=only, dry=dry, out=lambda s: None)


def rel(tag, ssl, days):
    return {"tag_name": tag, "body": f"OpenSSL {ssl}-1", "published_at": iso(days)}


def test_python_patch_minor_one_issue_each_major_its_own_held_left_out(root):
    world = World()
    res = go(root, world, only=("python",))["python"]
    assert res["status"] == "ok" and res["counts"] == {"outdated": 4, "minor": 2, "major": 1, "held": 1, "carried": 0}
    assert sorted(i["title"] for i in world.issues) == ["Python major: fastapi 0.115.0 -> 1.0.0", "Weekly Python pass: 2 patch and minor update(s)"]
    assert all(i["body"].startswith("deps:") and "duckdb" not in i["body"] for i in world.issues)
    creates = [c for c in world.calls if c[:2] == ("issue", "create")]
    assert creates and all(w.MILESTONE in c and w.LABEL in c for c in creates)


def test_python_skips_a_package_a_dependabot_pull_request_carries(root):
    pr = {"number": 5, "title": "Bump httpx from 0.27.0 to 0.27.2", "body": "", "headRefName": "dependabot/uv/x", "createdAt": iso(1), "url": "u"}
    world = World(prs=[pr])
    assert go(root, world, only=("python",))["python"]["counts"]["carried"] == 1
    assert "httpx" not in world.issues[0]["body"]


def test_swift_reads_the_one_report_issue_and_files_nothing(root):
    body = "deps:swift-pins\n\n| Package | From | To |\n|---|---|---|\n| swift-crypto | 4.5.2 | 5.2.0 |\n| yams | 6.2.2 | 6.3.0 |\n"
    world = World(issues=[{"number": 7, "title": "Swift pins", "body": body, "createdAt": iso(3)}])
    res = go(root, world, only=("swift",))["swift"]
    assert res["counts"] == {"outdated": 2, "issues": 1} and "#7" in res["lines"][0]
    assert world.mutations() == []


def test_support_files_a_newer_build_and_openssl_35_once_and_reads_xcode(root):
    world = World(releases=[rel("3.12-b9", "3.0.16", 60), rel("3.12-b11", "3.5.9", 2), rel("3.13-b18", "3.5.9", 1)])
    res = go(root, world, only=("support",))["support"]
    assert res["counts"] == {"outdated": 1, "xcode_read": 2, "xcode_unread": 0, "xcode_builds": 1} and len(world.issues) == 2
    go(root, world, only=("support",))
    assert len(world.issues) == 2  # no duplicate while one is open


def test_support_two_xcode_builds_is_an_alert_and_an_unread_runner_is_not_equal(root):
    world = World(releases=[rel("3.12-b9", "3.0.16", 5)], xcode={"imac": "27B48", "air": "27B49"})
    go(root, world, only=("support",))
    assert ALERTS and "27B48" in ALERTS[0][2] and "27B49" in ALERTS[0][2]
    world.sh = lambda argv, cwd: (255, "Could not resolve hostname") if argv[5] == "air" else (0, "27B48\n")
    res = go(root, world, only=("support",))["support"]
    assert res["counts"]["xcode_unread"] == 1 and res["counts"]["xcode_builds"] == 1 and any("air: not read" in x for x in res["lines"])


def test_backlog_asks_a_rebase_once_and_alerts_once_a_day(root):
    def pr(n, d):
        return {"number": n, "title": "Bump x", "body": "Bumps x from 1.0 to 1.1", "headRefName": "dependabot/uv/x", "createdAt": iso(d), "url": "u"}
    world = World(prs=[pr(1, 9), pr(2, 8), pr(3, 2)])
    res = go(root, world, only=("backlog",))["backlog"]
    assert res["counts"] == {"older_than_7_days": 2, "open": 3}
    assert len(ALERTS) == 1  # one alert for two pull requests
    go(root, world, only=("backlog",))
    assert len(ALERTS) == 1 and len([c for c in world.calls if c[:2] == ("pr", "comment")]) == 2 and not [c for c in world.calls if c[:2] == ("pr", "merge")]  # the same day: nothing asked or alerted again
    assert w.load_state()["oldest_pr_days"] > 8


def test_backlog_puts_an_old_major_on_the_review_list_once_never_a_silent_park(root):
    from fichero_builder import review_page
    major = {"number": 9, "title": "Bump mcp from 1.9.0 to 2.3.0", "body": "Bumps mcp from 1.9.0 to 2.3.0", "headRefName": "dependabot/uv/mcp-2.3.0",
             "createdAt": iso(9), "url": "https://github.com/o/r/pull/9"}
    minor = {"number": 10, "title": "Bump x", "body": "Bumps x from 1.0 to 1.1", "headRefName": "dependabot/uv/x", "createdAt": iso(9), "url": "u"}
    young = {**major, "number": 11, "createdAt": iso(2)}
    world = World(prs=[major, minor, young])
    go(root, world, only=("backlog",))
    go(root, world, only=("backlog",))
    items = review_page.load()["items"]
    assert [i["id"] for i in items] == ["dep-9"] and "mcp 1.9.0 -> 2.3.0" in items[0]["title"] and items[0]["issue"].endswith("/pull/9")


VULN = {"results": [{"packages": [{"package": {"name": "cryptography", "version": "44.0.0"}, "groups": [{"ids": ["GHSA-1"], "max_severity": "9.1"}],
                                   "vulnerabilities": [{"id": "GHSA-1", "aliases": []}]}]}]}


def test_scan_finding_is_an_alert_and_one_issue(root):
    world = World(osv=VULN)
    assert go(root, world, only=("scan",))["scan"]["counts"] == {"findings": 1}
    assert len(world.issues) == 1 and "GHSA-1" in world.issues[0]["title"] and len(ALERTS) == 1 and ALERTS[0][0] == "deps-security"
    go(root, world, only=("scan",))
    assert len(world.issues) == 1 and len(ALERTS) == 1


def test_scan_runs_again_when_a_lock_file_changes_and_only_then(root, monkeypatch):
    ran = []
    monkeypatch.setattr(w, "run_parts", lambda *a, **k: ran.append(k["only"]))
    w._STAMP.clear()
    job = w.lock_change_job(root)
    assert job is not None and ran == []  # the tick only looks; the audit is the job's
    job()
    assert w.lock_change_job(root) is None and ran == [("scan",)]
    (root / w.LOCKS[0]).write_text("changed")
    assert w.lock_change_job(root) is not None


def test_a_tick_hashes_nothing_while_the_lock_files_are_unmoved(root, monkeypatch):
    w._STAMP.clear()
    w.lock_change_job(root)()
    monkeypatch.setattr(w, "lock_hash", lambda r: pytest.fail("hashed on a tick with no change"))
    assert w.lock_change_job(root) is None


def test_a_network_failure_is_not_run_with_the_reason_never_zero(root):
    res = go(root, World(down=True))
    assert {k: v["status"] for k, v in res.items()} == dict.fromkeys(w.PARTS, "not run")
    assert all(v["counts"] == {} and v["why"] for v in res.values())


def test_a_second_run_in_the_same_week_changes_nothing(root):
    world = World(releases=[rel("3.12-b9", "3.0.16", 5)], osv=VULN)
    go(root, world)
    n, calls = len(world.issues), len(world.mutations())
    go(root, world)
    assert len(world.issues) == n and len(world.mutations()) == calls


def test_parts_are_off_until_their_key_is_true(root):
    (root / "harness.toml").write_text(TOML.replace("python = true", "python = false"))
    world = World()
    assert go(root, world)["python"]["status"] == "off" and not any(c[0] == "uv" for c in world.calls)


def test_dry_run_lists_five_parts_offline_exit_0_and_changes_nothing(root):
    lines = []

    def offline(argv, **kw):
        return subprocess.CompletedProcess(argv, 1, "", "could not resolve host")
    assert deps.main_run(root, dry=True, out=lines.append, run=offline) == 0
    for p in w.PARTS:
        assert any(ln.startswith(f"{p}: not run") for ln in lines)
    assert not w.state_path().exists()


def test_dry_run_with_a_reachable_world_files_nothing(root):
    world = World(osv=VULN, releases=[rel("3.12-b9", "3.0.16", 5)])
    res = go(root, world, dry=True)
    assert res["python"]["counts"]["major"] == 1 and world.mutations() == [] and not w.state_path().exists() and not ALERTS


def test_console_panel_shows_last_run_counts_by_ecosystem_issues_and_oldest_age(root):
    world = World(issues=[{"number": 7, "title": "t", "body": "deps:swift-pins\n| a |\n|--|\n| x |", "createdAt": iso(4)}])
    go(root, world, only=("python", "swift"))
    p = w.panel()
    assert p["last_run"] and p["outdated"]["python"] == 4 and p["outdated"]["swift"] == 1 and p["outdated"]["support_package"] is None
    assert 7 in p["issues"] and p["oldest_issue_days"] >= 4


def test_the_loop_runs_the_audit_alone_in_its_own_thread_on_a_lock_change_and_the_weekly_pass_waits(root):
    import threading
    ran = []
    procs = queue.Procs(start=None, alive=None, send=None, rebase=None, row=None, chain=None, landed=None, end_of=None, stop=None,
                        deps=lambda: ran.append("weekly") or 0, deps_cfg=deps.load(root),
                        deps_lock=lambda: lambda: ran.append(("lock", threading.current_thread().name)))
    procs.now = lambda: datetime(2026, 11, 23, 10)
    queue.BUILDS.clear()
    queue.deps_when_due(procs, {})
    for t in list(queue.BUILDS):
        t.join(5)
    queue.BUILDS.clear()
    assert ran == [("lock", "deps")]


def test_main_run_dry_reports_the_backlog_and_the_carried_packages_from_a_reachable_github(root):
    pr = {"number": 5, "title": "Bump httpx from 0.27.0 to 0.27.2", "body": "", "headRefName": "dependabot/uv/x", "createdAt": iso(9), "url": "u",
          "baseRefName": "integration"}
    world = World(prs=[pr])

    def run(argv, **kw):
        out = world.gh(*argv[1:]) if argv[0] == "gh" else world.sh(argv, kw.get("cwd"))[1]
        return subprocess.CompletedProcess(argv, 0, out, "")
    lines = []
    assert deps.main_run(root, dry=True, out=lines.append, run=run) == 0
    text = "\n".join(lines)
    assert "'older_than_7_days': 1, 'open': 1" in text and "'carried': 1" in text and world.mutations() == []


def test_the_committed_harness_toml_turns_the_backlog_part_on():
    """The owner's 2026-12-11 brief: a Dependabot PR older than 7 days is landed or raised, so the job and the backlog part are on in the committed file."""
    root = next(p for p in Path(__file__).resolve().parents if (p / "harness.toml").is_file())
    d = tomllib.loads((root / "harness.toml").read_text()).get("deps", {})
    assert d.get("enabled") is True and d.get("backlog") is True, d
