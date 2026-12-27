"""scripts/release_guard.py: each test reproduces one thing the 2026.11.14
release needed a person for (docs/contributor_manual/specs/harness/release-and-versioning.md,
"The lane runs unattended"). No Apple, network, Messages or tmutil call is real here."""

from __future__ import annotations

import importlib.util
import os
import plistlib
import re
import subprocess
import sys
import time
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "release_guard.py"
_SPEC = importlib.util.spec_from_file_location("release_guard", _SCRIPT)
rg = importlib.util.module_from_spec(_SPEC)
sys.modules["release_guard"] = rg
_SPEC.loader.exec_module(rg)


class Recorder:
    def __init__(self, fail=(), on=None):
        self.calls: list[list[str]] = []
        self.fail = fail
        self.on = on or {}

    def __call__(self, cmd, **_kw):
        self.calls.append(list(cmd))
        for key, fn in self.on.items():
            if key in cmd:
                fn(cmd)
        rc = 1 if any(f in cmd for f in self.fail) else 0
        return subprocess.CompletedProcess(cmd, rc, stdout="", stderr="")


# 1. disk
def test_enough_space_thins_nothing():
    run = Recorder()
    ok, _ = rg.ensure_disk("DMG", 20, free=lambda: 50.0, run=run)
    assert ok and run.calls == []


def test_low_space_thins_snapshots_then_proceeds():
    levels = iter([12.0, 41.0])
    run = Recorder()
    ok, msg = rg.ensure_disk("engine", 20, free=lambda: next(levels), run=run)
    assert ok and "after thinning" in msg
    assert run.calls == [["tmutil", "thinlocalsnapshots", "/", "40000000000", "4"]]


def test_still_low_after_thinning_refuses_and_deletes_nothing():
    run = Recorder()
    ok, msg = rg.ensure_disk("Mac archive", 20, free=lambda: 6.0, run=run)
    assert not ok and "Mac archive" in msg and "never DerivedData" in msg
    assert run.calls == [rg.THIN_CMD]  # the only disk action is the thin


# 2. build number: 2026.11.14 reused build 23, already in the live appcast
FEED = """<rss xmlns:sparkle="http://www.andymatuschak.org/xml-namespaces/sparkle"><channel>
<item><sparkle:version>23</sparkle:version></item>
<item><sparkle:version>23</sparkle:version><sparkle:channel>dev</sparkle:channel></item>
<item><sparkle:version>20</sparkle:version></item></channel></rss>"""


def test_reused_build_is_refused():
    pub = rg.published_builds(FEED, ["release: Fichero 2026.11.13 (build 23)"])
    assert "not above every published build (highest 23)" in rg.build_problem(23, pub)
    assert rg.build_problem(24, pub) is None


def test_next_build_is_above_local_and_every_published_one():
    assert (
        rg.next_build(23, rg.published_builds(FEED, [])) == 24
    )  # pinned version: still bumps
    assert rg.next_build(20, [23]) == 24  # stale local stamp
    assert rg.next_build(30, [23]) == 31
    assert rg.published_builds(
        "", ["Fichero 2026.12.01 (build 40)", "Merge pull request #1"]
    ) == [40]


def test_unreachable_feed_is_blind_not_green():
    def boom():
        raise OSError("offline")

    try:
        rg.published(feed=boom, tags=lambda: [])
    except RuntimeError as exc:
        assert "cannot read the live appcast" in str(exc)
    else:
        raise AssertionError("an unreachable feed must refuse")


def test_local_build_reads_the_xcconfig(tmp_path):
    x = tmp_path / "Version.xcconfig"
    x.write_text("MARKETING_VERSION = 2026.11.14\nCURRENT_PROJECT_VERSION = 23\n")
    assert rg.local_build(x) == 23


def test_the_next_build_counts_the_committed_stamp_so_a_failed_run_does_not_compound(
    tmp_path,
):
    """2026-11-26: each failed release-all run stamped the file one higher before it built (44 built, the file at 46), and the
    publish refused the mismatch. The next build is one above what HEAD commits, however often a run stamped the file."""
    import subprocess

    def g(*a):
        subprocess.run(
            ["git", "-C", str(tmp_path), *a], capture_output=True, text=True, check=True
        )

    g("init", "-q"), g("config", "user.email", "t@t"), g("config", "user.name", "t")
    x = tmp_path / "Version.xcconfig"
    x.write_text("MARKETING_VERSION = 2026.11.26\nCURRENT_PROJECT_VERSION = 43\n")
    g("add", "."), g("commit", "-qm", "stamp")
    x.write_text(
        "MARKETING_VERSION = 2026.11.26\nCURRENT_PROJECT_VERSION = 45\n"
    )  # two failed runs since the build of 44
    assert (
        rg.committed_build(x) == 43 and rg.next_build(rg.committed_build(x), [43]) == 44
    )
    loose = tmp_path / "loose"
    loose.mkdir()
    (loose / "Version.xcconfig").write_text("CURRENT_PROJECT_VERSION = 50\n")
    assert rg.committed_build(loose / "Version.xcconfig") == 50, (
        "an untracked file: its own value"
    )


# 3. iOS: `.buttonStyle(.link)` surfaced only at the archive, 3 h in
def test_ios_preflight_is_an_unsigned_generic_ios_build_that_shows_errors():
    def run(cmd, **_kw):
        return subprocess.CompletedProcess(
            cmd,
            65,
            stdout="Foo.swift:12:5: error: 'link' is unavailable in iOS\nnoise",
            stderr="",
        )

    ok, msg = rg.ios_preflight(
        "p.xcodeproj", "Fichero (App Store)", "App Store", "dev", run=run
    )
    assert not ok and "'link' is unavailable in iOS" in msg and "noise" not in msg
    cmd = rg.ios_preflight_cmd("p.xcodeproj", "S", "C", "dev")
    assert (
        cmd[-1] == "build"
        and "generic/platform=iOS" in cmd
        and "CODE_SIGNING_ALLOWED=NO" in cmd
    )
    assert "archive" not in cmd


# 4. Mac TestFlight export sat > 45 min at "Preparing to upload 0%"
def test_watchdog_kills_a_silent_command(tmp_path):
    log = tmp_path / "export.log"
    start = time.monotonic()
    rc = rg.watchdog(
        [
            sys.executable,
            "-c",
            "print('Preparing to upload 0%', flush=True);import time; time.sleep(60)",
        ],
        idle_seconds=1.5,
        log=log,
        poll=0.2,
    )
    assert rc == 124 and time.monotonic() - start < 20
    assert "Preparing to upload" in log.read_text()


def test_watchdog_passes_through_a_chatty_command():
    rc = rg.watchdog(
        [
            sys.executable,
            "-c",
            "import time\nfor i in range(4):\n print(i, flush=True); "
            "time.sleep(0.5)\nraise SystemExit(3)",
        ],
        idle_seconds=2,
        poll=0.1,
    )
    assert rc == 3


def _sleeper(path: Path) -> str:
    """A shell word that runs a process named `path.name` sleeping for the seconds after it. A symlink to this Python, not to
    /bin/sleep: where sleep is a multi-call binary that picks its tool by its own name (uutils coreutils, Ubuntu 26.04), a sleep
    named productbuild runs no sleep at all and exits at once."""
    if sys.platform == "darwin":  # a venv Python is re-executed under its real name here, so ps never shows `path.name`; sleep is not multi-call
        os.symlink("/bin/sleep", path)
        return str(path)
    os.symlink(sys.executable, path)
    return f"{path} -c 'import sys, time; time.sleep(float(sys.argv[1]))'"


def test_watchdog_counts_a_silent_busy_child_as_activity_until_the_hard_ceiling(
    tmp_path,
):
    """2026-11-27: the Mac App Store export's productbuild worked ~36 min with no output and the 30-min idle watchdog killed it."""

    child = tmp_path / "productbuild"
    child = _sleeper(child)  # a silent child whose name is the export's work
    cmd = ["/bin/sh", "-c", f"echo exporting; {child} 4; echo done"]
    start = time.monotonic()
    assert (
        rg.watchdog(cmd, idle_seconds=1.0, poll=0.2) == 0
        and time.monotonic() - start >= 3.5
    ), "silent, not idle: it finished"
    assert rg.watchdog(cmd, idle_seconds=1.0, poll=0.2, hard_seconds=2.0) == 124, (
        "the hard ceiling ends it whatever it does"
    )
    other = tmp_path / "napper"
    other = _sleeper(other)
    assert (
        rg.watchdog(
            ["/bin/sh", "-c", f"echo x; {other} 30"], idle_seconds=1.0, poll=0.2
        )
        == 124
    ), "an idle child of another name is idle"


def test_watchdog_prints_a_progress_line_a_minute_naming_the_busy_child_and_the_package_size(
    tmp_path, capsys
):
    """Owner 2026-11-27: the Mac App Store export should print progress, not sit silent: `mac-export 14m: productbuild running,
    Fichero.pkg 640 MB so far`, to the console and the log."""

    child = tmp_path / "productbuild"
    child = _sleeper(child)
    export = tmp_path / "export"
    export.mkdir()
    pkg = export / "Fichero.pkg"
    cmd = ["/bin/sh", "-c", f"head -c 3000000 /dev/zero > {pkg}; {child} 3"]
    log = tmp_path / "mac-export.log"
    assert (
        rg.watchdog(
            cmd,
            idle_seconds=1.0,
            log=log,
            poll=0.1,
            label="mac-export",
            watch=(str(export),),
            progress_seconds=1.0,
        )
        == 0
    )
    lines = [ln for ln in log.read_text().splitlines() if ln.startswith("mac-export ")]
    assert (
        lines
        and lines[0] == "mac-export 0m: productbuild running, Fichero.pkg 3 MB so far"
    ), lines
    assert "mac-export 0m: productbuild running" in capsys.readouterr().out
    assert (
        rg.progress_line("mac-export", 14 * 60 + 5, "", None)
        == "mac-export 14m: no busy child, no package written yet"
    )


def test_watchdog_keeps_a_silent_child_that_is_sending_and_kills_one_that_is_silent_and_idle(
    monkeypatch, capsys
):
    """#7755: altool prints nothing while it uploads; bytes the process tree sends are progress too."""
    cmd = ["/bin/sh", "-c", "echo start; sleep 5; echo done"]
    sent = iter(range(0, 10**9, 5_000_000))
    monkeypatch.setattr(rg, "_sent_bytes", lambda pgid: next(sent))
    assert rg.watchdog(cmd, idle_seconds=1.0, poll=0.1, sample_seconds=0.4, label="mac-upload",
                       progress_seconds=1.0) == 0, "silent but sending: kept"
    assert " MB sent" in capsys.readouterr().out, "the progress line names the bytes sent"
    monkeypatch.setattr(rg, "_sent_bytes", lambda pgid: 7)
    assert rg.watchdog(cmd, idle_seconds=1.0, poll=0.1, sample_seconds=0.4) == 124, "silent and idle: killed"


def test_release_all_names_each_export_for_its_progress_lines():
    r = _script("release-all.sh")
    assert 'guard watchdog --log "$log" --label "$label" --watch "$dir" -- "$@"' in r
    assert (
        'upload_with_watchdog "$RELEASE_DIR/mac-export.log" mac-export "$MAC_EXPORT_DIR" xcodebuild -exportArchive'
        in r
    )
    assert (
        'upload_with_watchdog "$RELEASE_DIR/ios-export.log" ios-export "$IOS_EXPORT_DIR" xcodebuild -exportArchive'
        in r
    )


def test_publish_runs_before_the_testflight_parts():
    """release.lane.github-before-testflight: the publish is run right after the DMG, and both TestFlight parts run after it."""
    r = _script("release-all.sh")
    publish = r.index("run_part Publish publish_part")
    mac = r.index('run_part "Mac TestFlight" mac_testflight')
    ios = r.index('run_part "iOS TestFlight" ios_testflight')
    assert publish < mac < ios


# 5. ASC key evicted to an iCloud dataless placeholder
def test_dataless_key_is_read_once_to_download(tmp_path):
    key = tmp_path / "AuthKey.p8"
    key.write_text("k")
    states = iter([True, False])
    ok, _ = rg.ensure_key(key, dataless=lambda _p: next(states))
    assert ok


def test_key_still_dataless_or_missing_refuses(tmp_path):
    key = tmp_path / "AuthKey.p8"
    key.write_text("k")
    assert not rg.ensure_key(key, dataless=lambda _p: True)[0]
    assert not rg.ensure_key(tmp_path / "none.p8")[0]


# 6. smoke check before publish
def _fake_attach(version, build, engine_stamp="same"):
    """A mounted Fichero.app; its engine carries the app's own stamp unless `engine_stamp` says otherwise (None: none)."""

    def attach(cmd):
        mount = Path(cmd[cmd.index("-mountpoint") + 1])
        contents = mount / "Fichero.app" / "Contents"
        contents.mkdir(parents=True)
        stamp = f"{version} {build}\n" if engine_stamp == "same" else engine_stamp
        if stamp is not None:
            pkg = (
                contents
                / "Resources"
                / "Fichero Server.app"
                / "Contents"
                / "Resources"
                / "app"
                / "fichero_server"
            )
            pkg.mkdir(parents=True)
            (pkg / "release-stamp.txt").write_text(stamp)
        (contents / "Info.plist").write_bytes(
            plistlib.dumps(
                {"CFBundleShortVersionString": version, "CFBundleVersion": build}
            )
        )

    return attach


def _detach(cmd):
    import shutil

    shutil.rmtree(Path(cmd[2]) / "Fichero.app", ignore_errors=True)


def test_smoke_passes_a_good_dmg(tmp_path):
    dmg = tmp_path / "Fichero.dmg"
    dmg.write_bytes(b"x")
    run = Recorder(on={"attach": _fake_attach("2026.11.14", "24"), "detach": _detach})
    assert rg.smoke(dmg, "2026.11.14", "24", run=run) == []
    tools = [c[0] if c[0] != "xcrun" else c[1] for c in run.calls]
    assert tools == ["stapler", "hdiutil", "codesign", "spctl", "hdiutil"]
    assert "-readonly" in run.calls[1]


def test_smoke_refuses_unstapled_or_wrong_stamp(tmp_path):
    dmg = tmp_path / "Fichero.dmg"
    dmg.write_bytes(b"x")
    run = Recorder(
        fail=("stapler", "spctl"),
        on={"attach": _fake_attach("2026.11.14", "23"), "detach": _detach},
    )
    problems = rg.smoke(dmg, "2026.11.14", "24", run=run)
    assert len(problems) == 3
    assert any("stapler" in p for p in problems) and any(
        "Gatekeeper" in p for p in problems
    )
    assert any("(23), the stamp is 2026.11.14 (24)" in p for p in problems)
    assert run.calls[-1][:2] == ["hdiutil", "detach"]


def test_smoke_refuses_an_engine_stamped_for_another_release(tmp_path):
    """#6723: a release whose engine would report a version other than the app's is not published."""
    dmg = tmp_path / "Fichero.dmg"
    dmg.write_bytes(b"x")
    run = Recorder(
        on={
            "attach": _fake_attach("2026.11.18", "29", engine_stamp="2026.11.17 28\n"),
            "detach": _detach,
        }
    )
    problems = rg.smoke(dmg, "2026.11.18", "29", run=run)
    assert (
        len(problems) == 1
        and "engine is stamped 2026.11.17 (28)" in problems[0]
        and "2026.11.18 (29)" in problems[0]
    )


def test_smoke_refuses_an_engine_with_no_stamp(tmp_path):
    dmg = tmp_path / "Fichero.dmg"
    dmg.write_bytes(b"x")
    run = Recorder(
        on={
            "attach": _fake_attach("2026.11.18", "29", engine_stamp=None),
            "detach": _detach,
        }
    )
    problems = rg.smoke(dmg, "2026.11.18", "29", run=run)
    assert len(problems) == 1 and "no release stamp" in problems[0]


# 7. notify
def test_notify_is_off_without_a_handle():
    spawned = []
    assert rg.notify("hi", env={}, popen=lambda *a, **k: spawned.append(a)) is False
    assert spawned == []


def test_notify_runs_osascript_in_the_background_with_a_timeout():
    spawned = []
    assert rg.notify(
        "Fichero 2026.11.14 (24): Mac TestFlight FAILED",
        env={"FICHERO_NOTIFY_IMESSAGE": "owner"},
        popen=lambda cmd, **kw: spawned.append((cmd, kw)),
    )
    ((cmd, kw),) = spawned
    script = cmd[2]
    assert cmd[:2] == ["osascript", "-e"] and kw["start_new_session"]
    assert "with timeout of 30 seconds" in script and "as «class utf8»" in script
    assert 'participant "owner"' in script
    path = script.split('read POSIX file "')[1].split('"')[0]
    assert "Mac TestFlight FAILED" in Path(path).read_text(encoding="utf-8")


# 8. summary
def test_summary_one_line_per_part_last_status_wins(tmp_path):
    f = tmp_path / "summary.tsv"
    for name, status, reason in [
        ("DMG", "PENDING", ""),
        ("Mac TestFlight", "PENDING", ""),
        ("iOS TestFlight", "SKIPPED", "--skip-ios-testflight"),
        ("Publish", "PENDING", ""),
        ("DMG", "OK", "both tiers"),
        ("Mac TestFlight", "FAILED", "upload stalled\n30 min"),
    ]:
        rg.record(f, name, status, reason)
    assert rg.summary_rows(f) == [
        ("DMG", "OK", "both tiers"),
        ("Mac TestFlight", "FAILED", "upload stalled 30 min"),
        ("iOS TestFlight", "SKIPPED", "--skip-ios-testflight"),
        ("Publish", "SKIPPED", "not reached"),
    ]
    assert len(rg.summary_table(f).splitlines()) == 4


# 9. token-free morning release: the decisions morning-release.sh takes
def test_nothing_new_since_the_last_release_tag_skips():
    def run(cmd, **_kw):
        out = "v2026.11.14\nv2026.11.13\n" if cmd[3] == "tag" else "0\n"
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    assert rg.new_commits("origin/integration", run=run) == (0, "v2026.11.14")


def test_new_commits_are_counted_from_the_newest_tag():
    seen = []

    def run(cmd, **_kw):
        seen.append(cmd)
        out = "v2026.11.14\nv2026.11.13\n" if cmd[3] == "tag" else "7\n"
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")

    assert rg.new_commits("origin/integration", run=run) == (7, "v2026.11.14")
    assert seen[1][-1] == "v2026.11.14..origin/integration"


def test_lock_held_by_a_live_run_exits_and_a_dead_ones_lock_is_taken(tmp_path):
    lock = tmp_path / "morning.lock"
    assert rg.acquire_lock(lock, 111, alive=lambda _p: True)
    assert not rg.acquire_lock(
        lock, 222, alive=lambda pid: pid == 111
    )  # 111 still running
    assert rg.acquire_lock(lock, 333, alive=lambda _p: False)  # 111 died; take over
    assert lock.read_text() == "333"


def test_failed_smoke_means_no_publish(tmp_path):
    dmg = tmp_path / "Fichero.dmg"
    dmg.write_bytes(b"x")
    rows = [("DMG", "OK", ""), ("Mac TestFlight", "FAILED", "stalled")]
    ok, why = rg.may_publish(
        rows, [dmg], "2026.11.15", "25", smoke_fn=lambda *a: ["not stapled"]
    )
    assert not ok and "not stapled" in why
    ok, _ = rg.may_publish(rows, [dmg], "2026.11.15", "25", smoke_fn=lambda *a: [])
    assert ok  # a failed TestFlight part does not hold the publish back


def test_failed_dmg_part_means_no_publish(tmp_path):
    ok, why = rg.may_publish(
        [("DMG", "FAILED", "stopped (exit 1)")],
        [tmp_path / "Fichero.dmg"],
        "v",
        "1",
        smoke_fn=lambda *a: [],
    )
    assert not ok and "FAILED" in why


def test_a_publish_that_exits_zero_is_publish_ok_and_a_failed_one_is_failed(tmp_path):
    # review: publish-release.sh writes no summary row; the old hand-off waited for one and
    # recorded every publish as FAILED, so no PR was ever opened
    f = tmp_path / "summary.tsv"
    seen = []

    def run(cmd, cwd=None, **_kw):
        seen.append((cmd, cwd))
        return subprocess.CompletedProcess(cmd, 0 if seen[1:] == [] else 1)

    assert rg.publish(
        ["scripts/publish-release.sh"], tmp_path, f, "Fichero 2026.11.15 (25)", run=run
    )
    assert rg.summary_rows(f) == [
        ("Publish", "OK", "published Fichero 2026.11.15 (25)")
    ]
    assert seen[0] == (["scripts/publish-release.sh"], str(tmp_path))
    assert not rg.publish(["scripts/publish-release.sh"], tmp_path, f, "x", run=run)
    assert rg.summary_rows(f)[0][:2] == ("Publish", "FAILED")


def test_the_publish_command_line_records_the_part_in_the_summary_it_is_given(tmp_path):
    f = tmp_path / "out" / "summary.tsv"
    script = tmp_path / "publish.sh"
    script.write_text("#!/bin/sh\nexit 3\n")
    script.chmod(0o755)
    env_before = rg.os.environ.get("FICHERO_RELEASE_SUMMARY")
    rg.os.environ["FICHERO_RELEASE_SUMMARY"] = str(f)
    try:
        assert rg.main(["publish", str(tmp_path), "label", str(script)]) == 1
    finally:
        if env_before is None:
            del rg.os.environ["FICHERO_RELEASE_SUMMARY"]
        else:
            rg.os.environ["FICHERO_RELEASE_SUMMARY"] = env_before
    assert rg.summary_rows(f)[0][:2] == ("Publish", "FAILED")


def test_morning_release_stops_and_texts_when_the_commits_cannot_be_counted(tmp_path):
    # review: `read < <(guard new-commits)` dropped the guard's failure, so a -1 count went on
    # to cut and publish. The real script runs here against a stub guard and a stub git.
    import os
    import shutil

    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    for name in ("morning-release.sh", "find_project_python.sh"):
        shutil.copy(_SCRIPT.parent / name, root / "scripts" / name)
    venv = root / ".venv" / "bin"
    venv.mkdir(parents=True)
    (venv / "python").symlink_to(sys.executable)
    calls = tmp_path / "calls.txt"
    (venv / "git").write_text(f"#!/bin/sh\necho git \"$@\" >> '{calls}'\nexit 0\n")
    (venv / "git").chmod(0o755)
    (root / "scripts" / "release_guard.py").write_text(
        "import sys\n"
        f"open({str(calls)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        "if sys.argv[1] == 'new-commits':\n    print('-1 '); sys.exit(1)\n"
    )
    rc = subprocess.run(
        ["bash", str(root / "scripts" / "morning-release.sh")],
        env={"HOME": str(tmp_path), "PATH": os.environ["PATH"]},
        timeout=60,
    ).returncode
    log = calls.read_text()
    assert rc == 1
    assert "notify Fichero morning release: cannot count commits" in log
    assert "worktree" not in log and "publish" not in log


# 8. release defaults (#6590)
_ROOT = _SCRIPT.parents[1]


def test_disk_floor_default_is_15_gb(monkeypatch):
    monkeypatch.delenv("FICHERO_RELEASE_MIN_FREE_GB", raising=False)
    seen = []
    monkeypatch.setattr(
        rg, "ensure_disk", lambda stage, need, **_k: seen.append(need) or (True, "ok")
    )
    assert rg.main(["disk", "the engine build"]) == 0
    assert seen == [15.0]


NOTES = "# Release Notes\n\nintro\n\n## 2026.11.12\nOld.\n"
LOG = "# Changelog\n\n## 2026-11-12\n\n- old\n"


ISSUES = {
    10: {
        "title": "Sharing asks which library to open",
        "state": "closed",
        "milestone": "sharing-two-macs",
        "labels": ["needs-your-test"],
    },
    11: {
        "title": "Pairing code is shown larger",
        "state": "closed",
        "milestone": "sharing-two-macs",
        "labels": [],
    },
    20: {
        "title": "Importer keeps file dates",
        "state": "open",
        "milestone": "importer",
        "labels": [],
    },
    30: {
        "title": "Sidebar rows scroll smoothly",
        "state": "closed",
        "milestone": "sidebar-crud",
        "labels": [],
    },
}


def _git(repo, *args):
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
    )


def _fixture_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "docs/contributor_manual/specs/harness").mkdir(parents=True)
    spec = (
        repo
        / "docs/contributor_manual/specs/harness/release-channels-and-feature-tiers.md"
    )
    spec.write_text("- `sharing.library-confirmed` [PARTIAL]\n")
    _git(repo.parent, "init", "-q", str(repo))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "init")
    _git(repo, "tag", "v2026.11.17")
    spec.write_text("- `sharing.library-confirmed` [OK]\n")
    for msg in [
        "feat(sharing): ask first (#10)\n\nBehaviour: sharing.library-confirmed\nSpec-change: owner, ask first",
        "fix(sharing): bigger code\n\nFixes #11",
        "fix(importer): dates\n\nPart of #20",
        "fix(sidebar): smooth scroll (#30)",
        "perf: faster open",
        "fix: a crash on launch",
        "test: only a test",
    ]:
        _git(repo, "commit", "-q", "--allow-empty", "-m", msg)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "spec(sharing): ok")
    return repo


EXPECTED = """### What's new

- sharing-two-macs: 2 things finished.
- sidebar-crud: 1 thing finished.

### sharing-two-macs

- Sharing asks which library to open (#10)
- Pairing code is shown larger (#11)

### sidebar-crud

- Sidebar rows scroll smoothly (#30)

### Other changes

- Fixed: a crash on launch
- Improved: faster open
- Builder and test improvements: 1 change.

### Specs

- docs/contributor_manual/specs/harness/release-channels-and-feature-tiers.md: now working: sharing.library-confirmed
- Spec change: owner, ask first

### Test this

- Sharing asks which library to open (#10)

### Still being worked on

- importer: 0 of 1 done.
"""


def test_the_notes_are_made_from_the_record_grouped_by_milestone(tmp_path, monkeypatch):
    repo = _fixture_repo(tmp_path)
    monkeypatch.setattr(rg, "ROOT", repo)
    commits, prev, spec_paths = rg.commit_range("2026.11.18")
    assert prev == "2026.11.17" and len(commits) == 8
    specs = [(p, (repo / p).read_text()) for p in spec_paths]
    # build-order names sharing and sidebar, not importer: importer comes after them
    assert (
        rg.build_notes(commits, ISSUES, specs, ["sharing-two-macs", "sidebar-crud"])
        == EXPECTED
    )
    swapped = rg.build_notes(
        commits, ISSUES, specs, ["sidebar-crud", "sharing-two-macs"]
    )
    assert swapped.index("### sidebar-crud") < swapped.index("### sharing-two-macs")


def test_the_range_starts_at_the_newest_tag_that_is_not_the_version_being_released(
    tmp_path, monkeypatch
):
    repo = _fixture_repo(tmp_path)
    monkeypatch.setattr(rg, "ROOT", repo)
    _git(
        repo, "tag", "v2026.11.19"
    )  # the release's own tag exists already (a run after tagging)
    commits, prev, _specs = rg.commit_range("2026.11.19")
    assert prev == "2026.11.17" and len(commits) == 8


def test_the_intro_names_the_last_release_from_that_tag():
    notes, _log = rg.auto_notes("2026.11.19", NOTES, LOG, "- x\n", "2026.11.18")
    assert "## 2026.11.19\nWhat changed since 2026.11.18.\n" in notes


def test_a_cited_number_that_is_not_an_issue_does_not_lose_the_others(tmp_path):
    import json

    reply = {
        "data": {
            "repository": {
                "i10": {
                    "title": "T",
                    "state": "OPEN",
                    "milestone": None,
                    "labels": {"nodes": []},
                },
                "i11": None,
            }
        },
        "errors": [{"message": "Could not resolve to an Issue with the number of 11."}],
    }
    run = lambda cmd, **_k: subprocess.CompletedProcess(cmd, 1, json.dumps(reply), "")  # noqa: E731
    got = rg.read_issues([10, 11], run=run, cache_file=tmp_path / "c.json")
    assert got is not None and got[10]["title"] == "T" and 11 not in got


def test_the_specs_section_lists_only_behaviours_tagged_ok_in_the_spec():
    commits = [{"subject": "feat: x", "body": "Behaviour: a.one\nBehaviour: a.two"}]
    spec = "- `a.one` [OK] words\n- `a.two` [PARTIAL] words\n"
    body = rg.build_notes(commits, {}, [("a-spec-file", spec)], [])
    assert "- a-spec-file: now working: a.one\n" in body


def test_the_changelog_day_ignores_a_version_suffix():
    assert (
        rg.changelog_day("2026.11.18-beta1")
        == rg.changelog_day("2026.11.18")
        == "2026-11-18"
    )


def test_the_issue_cache_keeps_only_the_newest_numbers(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(rg, "ISSUE_CACHE_MAX", 2)
    cache = tmp_path / "c.json"
    old = {
        str(n): {"title": "t", "state": "closed", "milestone": None, "labels": []}
        for n in (1, 2, 3)
    }
    cache.write_text(json.dumps(old))
    reply = {
        "data": {
            "repository": {
                "i9": {
                    "title": "n",
                    "state": "CLOSED",
                    "milestone": None,
                    "labels": {"nodes": []},
                }
            }
        }
    }
    run = lambda *a, **k: subprocess.CompletedProcess(a, 0, json.dumps(reply), "")  # noqa: E731
    assert rg.read_issues([9], run=run, cache_file=cache)[9]["title"] == "n"
    assert sorted(json.loads(cache.read_text()), key=int) == ["3", "9"]


def test_milestones_without_a_build_order_go_by_commit_count_and_the_order_is_read_from_the_list():
    commits = [
        {"subject": "fix: a (#20)", "body": ""},
        {"subject": "fix: b (#30)", "body": ""},
        {"subject": "fix: c (#30)", "body": "Part of #30"},
    ]
    issues = {**ISSUES, 20: {**ISSUES[20], "state": "closed"}}
    body = rg.build_notes(commits, issues, [], [])
    assert body.index("### sidebar-crud") < body.index("### importer")
    # Spec-change: the plan moved to the GitHub Project (owner 2026-12-23, #8513/#8514): the order is milestones.txt.
    assert rg.milestone_order(
        "# a comment\n# parked: no\ndev-workflows\n\nimporter\n"
    ) == ["dev-workflows", "importer"]


def test_builder_work_is_one_count_line_and_an_open_milestone_is_progress_not_a_change():
    issues = {
        40: {"title": "Runner caches the wheel", "state": "closed",
             "milestone": "Dev & Build Harness", "labels": []},
        41: {"title": "Lint gate is quicker", "state": "closed",
             "milestone": "Dev & Build Harness", "labels": []},
        50: {"title": "Mac app opens faster", "state": "closed",
             "milestone": "fast-start", "labels": []},
        51: {"title": "Mac app stays fast", "state": "open",
             "milestone": "fast-start", "labels": []},
        52: {"title": "Mac app restores tabs", "state": "open",
             "milestone": "fast-start", "labels": []},
    }
    commits = [
        {"subject": "ci: cache the wheel (#40)", "body": ""},
        {"subject": "test(lint): quicker gate (#41)", "body": ""},
        {"subject": "build(harness): pin the tool", "body": ""},
        {"subject": "fix(start): opens faster (#50)", "body": ""},
        {"subject": "feat(start): stays fast (#51)", "body": ""},
        {"subject": "feat(start): restores tabs (#52)", "body": "Part of #52"},
    ]
    body = rg.build_notes(commits, issues, [], [])
    assert "- Mac app opens faster (#50)\n" in body
    assert "- Builder and test improvements: 3 changes.\n" in body
    assert "Dev & Build Harness" not in body
    assert "Mac app stays fast" not in body and "Mac app restores tabs" not in body
    assert ", closed" not in body and ", in progress" not in body
    assert body.endswith("### Still being worked on\n\n- fast-start: 1 of 3 done.\n")


def test_offline_the_notes_say_the_issues_were_not_read_and_keep_the_commits():
    commits = [{"subject": "fix(sharing): bigger code (#11)", "body": ""}]
    body = rg.build_notes(commits, None, [], [])
    assert "### Issues not read" in body and "#11" in body
    assert "- Fixed: bigger code (#11)" in body


def test_the_issue_reader_batches_one_query_caches_closed_issues_and_offline_is_none(
    tmp_path,
):
    import json

    calls = []
    payload = {
        "data": {
            "repository": {
                "i10": {
                    "title": "T",
                    "state": "CLOSED",
                    "milestone": {"title": "m"},
                    "labels": {"nodes": [{"name": "x"}]},
                },
                "i20": {
                    "title": "U",
                    "state": "OPEN",
                    "milestone": None,
                    "labels": {"nodes": []},
                },
            }
        }
    }

    def fake(cmd, **_k):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")

    cache = tmp_path / "c.json"
    got = rg.read_issues([10, 20], run=fake, cache_file=cache)
    assert got[10] == {
        "title": "T",
        "state": "closed",
        "milestone": "m",
        "labels": ["x"],
    }
    assert got[20]["milestone"] is None and len(calls) == 1
    assert (
        "i10:issue(number:10)" in calls[0][-1]
        and "i20:issue(number:20)" in calls[0][-1]
    )
    assert (
        rg.read_issues([10], run=fake, cache_file=cache)[10]["title"] == "T"
        and len(calls) == 1
    )  # cached
    assert (
        rg.read_issues([20], run=fake, cache_file=cache) is not None and len(calls) == 2
    )  # open: asked again
    down = lambda cmd, **_k: subprocess.CompletedProcess(cmd, 1, "", "no network")  # noqa: E731
    assert rg.read_issues([99], run=down, cache_file=cache) is None
    assert (
        rg.read_issues(
            [99],
            run=lambda *_a, **_k: (_ for _ in ()).throw(OSError("no gh")),
            cache_file=cache,
        )
        is None
    )


def test_the_same_body_goes_to_the_notes_and_the_changelog_and_satisfies_the_docs_gate():
    body = "### m\n\n- A thing (#1), closed\n"
    notes, log = rg.auto_notes("2026.11.15", NOTES, LOG, body, "2026.11.12")
    assert notes.index("## 2026.11.15") < notes.index("## 2026.11.12")
    assert "What changed since 2026.11.12." in notes and body in notes and body in log
    assert log.index("## 2026-11-15") < log.index("## 2026-11-12")
    spec = importlib.util.spec_from_file_location(
        "crd", _ROOT / "scripts" / "check_release_docs_ready.py"
    )
    crd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(crd)
    assert crd.docs_ready("2026.11.15", notes, log) == []


def test_hand_written_sections_are_never_touched():
    notes = "# Release Notes\n\n## 2026.11.15\nMine.\n\n" + NOTES.split("\n\n", 2)[2]
    log = "# Changelog\n\n## 2026-11-15\n\n- mine\n"
    assert rg.auto_notes("2026.11.15", notes, log, "- x\n", "2026.11.12") == (
        notes,
        log,
    )


def test_a_hand_written_unreleased_changelog_section_becomes_the_days_entry():
    log = "# Changelog\n\n## Unreleased\n\n- mine\n\n## 2026-11-12\n\n- old\n"
    _notes, out = rg.auto_notes("2026.11.15", NOTES, log, "- generated\n", "2026.11.12")
    assert (
        out
        == "# Changelog\n\n## Unreleased\n\n## 2026-11-15\n\n- mine\n\n## 2026-11-12\n\n- old\n"
    )


def test_no_user_facing_commits_still_gives_a_nonempty_section():
    assert "Maintenance release" in rg.build_notes(
        [{"subject": "spec: only a spec", "body": ""}], {}, [], []
    )
    assert "Maintenance release" in rg.build_notes([], {}, [], [])


def test_publish_is_verified_against_the_live_appcast():
    naps = []
    answers = iter([False, False, True])
    ok, _ = rg.wait_for_appcast(25, 10, has=lambda _b: next(answers), sleep=naps.append)
    assert ok and len(naps) == 2
    ok, msg = rg.wait_for_appcast(25, 1, has=lambda _b: False, sleep=lambda _s: None)
    assert not ok and "not in the live appcast" in msg
    assert rg.appcast_has_build(25, feed=lambda: FEED.replace("23", "25"))
    assert not rg.appcast_has_build(
        25, feed=lambda: (_ for _ in ()).throw(OSError("down"))
    )


def test_the_site_is_verified_against_the_live_page():
    """#8106: the pushed tubb.ca repo is not the live page; the Site row waits for the version on it."""
    naps = []
    answers = iter([False, True])
    ok, _ = rg.wait_for_site("2026.12.17.2", 10, has=lambda _v: next(answers), sleep=naps.append)
    assert ok and len(naps) == 1
    ok, msg = rg.wait_for_site("2026.12.17.2", 1, has=lambda _v: False, sleep=lambda _s: None)
    assert not ok and "not on the live page" in msg
    assert rg.site_names_version("2026.12.17.2", page=lambda: "<h1>Fichero 2026.12.17.2</h1>")
    assert not rg.site_names_version("2026.12.17.2", page=lambda: "<h1>Fichero 2026.12.14</h1>")
    assert not rg.site_names_version("2026.12.17.2", page=lambda: (_ for _ in ()).throw(OSError("down")))
    # the front of a longer version is not the version
    assert not rg.site_names_version("2026.12.17", page=lambda: "<h1>Fichero 2026.12.17.2</h1>")
    assert rg.site_names_version("2026.12.17", page=lambda: "<h1>Fichero 2026.12.17.</h1>")


def test_deploy_site_ends_with_the_netlify_cli_deploy():
    d = _script("deploy-site.sh")
    assert d.rindex("git " + "push") < d.index('scripts/deploy-appcast.sh"')
    assert 'FICHERO_SITE_DIR="$TUBB_SITE"' in d


def test_queue_sets_a_worker_count():
    import tomllib

    cfg = tomllib.loads((_ROOT / "harness.toml").read_text())
    assert isinstance(cfg["queue"]["workers"], int) and cfg["queue"]["workers"] >= 1, (
        "the owner tunes the count in harness.toml; the test pins only that one is set"
    )


def _script(name):
    return (_ROOT / "scripts" / name).read_text()


def test_morning_release_builds_the_dev_dmg_only_and_publishes_before_testflight():
    m = _script("morning-release.sh")
    assert "--skip-testflight ${FICHERO_MORNING_ARGS---dev}" in m
    assert "Fichero-dev.dmg" not in m
    assert m.index("publish-release.sh") < m.index("--skip-dmg --skip-notarize")


def test_release_all_names_a_single_tier_dmg_fichero_dmg_and_publishes_before_testflight():
    r = _script("release-all.sh")
    assert (
        'case "$DMG_TIER:${#DMG_TIERS[@]}" in\n      dev:2) TIER_DMG_PATH="$DEV_DMG_PATH"'
        in r
    )
    assert r.index("run_part Publish publish_part") < r.index(
        'run_part "Mac TestFlight" mac_testflight'
    )
    assert r.index("guard auto-notes") < r.index("check_release_docs_ready.py")
    assert r.index("guard auto-notes") < r.index(
        'set-release-version.sh" "${STAMP_ARGS'
    )
    assert "verify-appcast" in r


def test_release_all_checks_the_stamp_against_the_requested_version_not_the_stamped_one():
    """release.nightly.version-always-stamped: a bare date that restamps as .N must not pass check-stamp."""
    r = _script("release-all.sh")
    assert 'WANT_VERSION="${FICHERO_RELEASE_VERSION:-}"' in r
    assert r.index("WANT_VERSION=") < r.index('set-release-version.sh" "${STAMP_ARGS')
    assert 'guard check-stamp "${WANT_VERSION:-$FICHERO_RELEASE_VERSION}"' in r


def test_deploy_site_no_longer_relies_on_a_netlify_build_hook_or_the_push():
    d = _script("deploy-site.sh")
    assert "FICHERO_NETLIFY_BUILD_HOOK" not in d and "relying on the push" not in d
    assert "deploy-appcast.sh" in d


def test_the_daily_dev_dmg_is_published_on_the_dev_channel_only():
    c = _script("create-github-release.sh")
    assert 'FICHERO_RELEASE_CHANNEL:-}" = "dev"' in c
    assert "MAIN_ITEM_ARGS=(--channel dev)" in c and "HAVE_DEV_DMG=false" in c
    assert (
        '--ed-signature "$ED_SIGNATURE" \\\n    ${MAIN_ITEM_ARGS[@]+"${MAIN_ITEM_ARGS[@]}"}'
        in c
    )
    assert 'export FICHERO_RELEASE_CHANNEL="${FICHERO_MORNING_CHANNEL-dev}"' in _script(
        "morning-release.sh"
    )
    assert "export FICHERO_RELEASE_CHANNEL=dev" in _script("release-all.sh")


def test_the_dev_channel_follows_the_built_artifact_not_the_publish_flags():
    ra, c = _script("release-all.sh"), _script("create-github-release.sh")
    assert '> "$TIER_DMG_PATH.tier"' in ra and 'rm -f "$DMG_PATH.tier"' in ra
    assert '"$DMG_PATH.tier"' in c and "export FICHERO_RELEASE_CHANNEL=dev" in c
    # the stray dev DMG is dropped before the first upload_asset call, not after
    assert c.index("HAVE_DEV_DMG=false; fi") < c.index('upload_asset "$DMG_PATH"')


def test_spec_ids_in_release_and_versioning_are_unique():
    import collections

    text = (
        _ROOT / "docs/contributor_manual/specs/harness/release-and-versioning.md"
    ).read_text()
    ids = [m for m in re.findall(r"^- `(release\.[\w.\-]+)` —", text, re.M)]
    assert [i for i, n in collections.Counter(ids).items() if n > 1] == []


def test_docs_download_links_name_fichero_dmg_and_the_one_dmg_text_calls_it_the_dev_build():
    # Only the dev build is posted, as Fichero-dev.dmg (owner 2026-11-18, release-channels-and-feature-tiers): the site links name it.
    for md in list((_ROOT / "docs").glob("*.md")) + [_ROOT / "README.md"]:
        assert "releases/latest/download/Fichero.dmg" not in md.read_text(), md.name
    c = _script("create-github-release.sh")
    assert (
        'DOWNLOAD_LINE="Download \\`$ASSET_NAME\\` below (the dev build, with every feature on'
        in c
    )
    assert c.index("DOWNLOAD_LINE=") < c.index('RELEASE_BODY="## Installation')
    assert (
        "still runs it last"
        not in (
            _ROOT / "docs/contributor_manual/specs/harness/release-and-versioning.md"
        ).read_text()
    )


def test_release_all_builds_only_the_dev_dmg_and_public_only_changes_how_it_is_published():
    """release-channels-and-feature-tiers (owner 2026-11-17): one dev DMG is built; no flag publishes it as a dev-channel
    pre-release; --public publishes the same DMG as the public item (Latest, appcast). Both deploy the site (owner 2026-11-27, #7099:
    tubb.ca/apps/fichero kept naming 2026.11.24 after 11.26 and 11.27 shipped)."""
    r, c, p = (
        _script("release-all.sh"),
        _script("create-github-release.sh"),
        _script("publish-release.sh"),
    )
    tiers = r[r.index("# DMG tiers for this run") :]
    tiers = tiers[: tiers.index("\nfi\n")]
    assert (
        "DMG_TIERS=(dev alpha)" not in r
        and "DMG_TIERS=(dev)\n  FICHERO_RELEASE_TIER=dev" in tiers
    )
    assert "--public) PUBLIC_RELEASE=true ;;" in r
    publish = r[r.index("publish_part() {") :]
    public, dev = publish.split("  else\n", 1)
    assert (
        "export FICHERO_RELEASE_PUBLIC=1" in public
        and "unset FICHERO_RELEASE_CHANNEL" in public
    )
    assert (
        "export FICHERO_RELEASE_CHANNEL=dev\n" in dev
        and "FICHERO_SKIP_SITE=1" not in dev.split("fi\n", 1)[0]
        and 'GITHUB_ARGS+=("--prerelease")' in dev
    )
    assert '"${FICHERO_RELEASE_PUBLIC:-0}" != 1 ] && [ -f "$DMG_PATH.tier" ]' in c, (
        "a public run keeps the dev DMG public"
    )
    assert '--github "$@"' in p, "publish-release.sh passes --public on"


def _public_download_line(
    script: str, have_dev_dmg: str, public: str, channel: str = ""
) -> tuple[str, str]:
    """Run create-github-release.sh's clear-the-dev-DMG line and its DOWNLOAD_LINE choice in bash; return both results."""
    clear = next(
        ln
        for ln in script.splitlines()
        if ln.endswith("HAVE_DEV_DMG=false; fi") and "FICHERO_RELEASE_CHANNEL" in ln
    )
    start = script.index('if [ "$HAVE_DEV_DMG" != true ]; then')
    asset = script.index('ASSET_NAME="Fichero.dmg"')
    name = script[
        asset : script.index("\nfi\n", asset) + 4
    ]  # the posted name: Fichero-dev.dmg for the dev build
    pick = script[start : script.index('RELEASE_BODY="## Installation')]
    code = f'{clear}\n{name}\n{pick}\necho "$HAVE_DEV_DMG"; echo "$DOWNLOAD_LINE"'
    done = subprocess.run(
        ["bash", "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
        env={
            "PATH": os.environ["PATH"],
            "HAVE_DEV_DMG": have_dev_dmg,
            "FICHERO_RELEASE_PUBLIC": public,
            "FICHERO_RELEASE_CHANNEL": channel,
        },
    )
    have, line = done.stdout.strip().split("\n", 1)
    return have, line


def test_a_public_release_body_names_only_the_attached_dmg_and_ignores_a_stale_dev_dmg_6665():
    c = _script("create-github-release.sh")
    have, line = _public_download_line(
        c, "true", "1"
    )  # a stale Fichero-dev.dmg is still on disk
    assert (
        have == "false" and "`Fichero-dev.dmg`" in line and "`Fichero.dmg`" not in line
    )
    have, line = _public_download_line(
        c, "true", "0"
    )  # the two-DMG hand run still names both
    assert have == "true" and "Fichero-dev.dmg" in line


# nightly: the stamp must have landed in both the app and the engine
def _stamped(tmp_path, app, engine):
    x, p = tmp_path / "Version.xcconfig", tmp_path / "pyproject.toml"
    x.write_text(f"MARKETING_VERSION = {app}\nCURRENT_PROJECT_VERSION = 3\n")
    p.write_text(
        f'[tool.briefcase]\nversion = "{engine}"\n\n[tool.other]\nversion = "7.1.1"\n\n[project]\nname = "x"\nversion = "{engine}"\n'
    )
    return x, p


def test_engine_version_is_the_pep440_form_of_the_app_version():
    assert [
        rg.engine_version(v)
        for v in ("2026.11.30", "2026.11.30.2", "2026.11.30-beta", "2026.11.30.2-beta")
    ] == ["2026.11.30", "2026.11.30.2", "2026.11.30b1", "2026.11.30b2"]


def test_stamp_that_landed_in_app_and_engine_passes(tmp_path):
    x, p = _stamped(tmp_path, "2026.11.30", "2026.11.30")
    assert rg.stamp_problem("2026.11.30", x, p) is None


def test_stamp_refuses_when_the_app_or_the_engine_differs(tmp_path):
    x, p = _stamped(tmp_path, "2026.11.29", "2026.11.30")
    assert "MARKETING_VERSION is 2026.11.29, not 2026.11.30" in rg.stamp_problem(
        "2026.11.30", x, p
    )
    x, p = _stamped(tmp_path, "2026.11.30", "2026.11.29")
    assert "engine version is 2026.11.29, not 2026.11.30" in rg.stamp_problem(
        "2026.11.30", x, p
    )


def test_a_withdrawn_build_in_the_ledger_is_never_reused_8095(tmp_path):
    """2026-12-17: build 52 was pulled from the appcast (tops at 51) and its tag subject carried no build."""
    ledger = tmp_path / "withdrawn-builds.txt"
    rg.withdraw_build(52, ledger)
    rg.withdraw_build(52, ledger)  # idempotent
    assert ledger.read_text() == "52\n"
    feed = "<sparkle:version>51</sparkle:version>"
    pub = rg.published(
        feed=lambda: feed, tags=lambda: ["release: Fichero 2026.12.17"], releases=lambda: [],
        withdrawn=lambda: rg.withdrawn_builds(ledger),
    )
    assert rg.next_build(51, pub) == 53


def test_a_draft_release_or_tag_body_build_counts_8095():
    pub = rg.published(
        feed=lambda: "<sparkle:version>51</sparkle:version>",
        tags=lambda: ["Fichero 2026.12.17", "", "Sparkle build number (build 52)"],
        releases=lambda: ["Fichero 2026.12.18", "draft body (build 54)"],
        withdrawn=lambda: [],
    )
    assert rg.next_build(51, pub) == 55


def test_an_unreadable_release_list_is_blind_not_green_8095():
    def boom():
        raise RuntimeError("error: cannot list GitHub releases")

    try:
        rg.published(feed=lambda: "", tags=lambda: [], releases=boom, withdrawn=lambda: [])
    except RuntimeError as exc:
        assert "cannot list GitHub releases" in str(exc)
    else:
        raise AssertionError("an unreadable release list must refuse")


def test_numbered_milestone_titles_sort_by_the_plain_name_in_the_order_list():
    """#8649: `01 a` in milestones.txt and `13 b` on an issue are the milestones `a` and `b`."""
    assert rg.milestone_order("# c\n01 a\n13 b\n") == ["a", "b"]
    assert rg._plain("13 Dev & Build Harness") in rg.INTERNAL_MILESTONES
