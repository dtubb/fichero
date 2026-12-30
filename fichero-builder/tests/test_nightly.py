"""dev-workflows.run.nightly-build (#6665): the cutoff by lane median, the freeze candidate, the nightly's parts. A fake clock and fake
runners; nothing builds."""
from __future__ import annotations

import json
from datetime import datetime

import pytest

from fichero_builder import journal, nightly, queue
from test_queue_verb import Fake, lane

CFG = nightly.Cfg((22, 0), (0, 0), "m4", "local", "local", "dev", 14336)


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    _tip_green("f" * 40, datetime(2026, 11, 17, 23, 0))
    for n in ("1.1", "1.2"):
        (tmp_path / f"b{n}").write_text(f"brief {n}")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[loop]\nlanes = 1\nrounds = 1\n')
    return tmp_path


def _tip_green(sha, at):
    import json
    journal.STATE.mkdir(parents=True, exist_ok=True)
    (journal.STATE / "tip-green.json").write_text(json.dumps({"sha": sha, "time": at.timestamp(), "counts": {}}))


def _landed(lane_id, step, sent, landed):
    for ts, st in ((sent, "sent"), (landed, "landed")):
        journal.append("queue", lane=lane_id, step=step, state=st, detail="")
        rows = journal.read()
        rows[-1]["ts"] = ts
        journal.path().write_text("".join(__import__("json").dumps(r, sort_keys=True) + "\n" for r in rows))


def test_the_nightly_table_is_read_whole_and_a_missing_key_is_an_error():
    ok = {"no_new_steps_at": "22:00", "freeze_at": "00:00", "check_runner": "m4", "build_machine": "local", "smoke_machine": "local", "publish": "dev", "check_footprint_mb": 14336}
    assert nightly.load({"nightly": ok}) == CFG and nightly.load({}) is None
    with pytest.raises(ValueError, match="lacks smoke_machine"):
        nightly.load({"nightly": {k: v for k, v in ok.items() if k != "smoke_machine"}})
    with pytest.raises(ValueError, match="not HH:MM"):
        nightly.load({"nightly": {**ok, "freeze_at": "midnight"}})


def test_a_step_after_the_cutoff_starts_only_if_the_lanes_median_fits_before_the_freeze():
    at = lambda h, m: datetime(2026, 11, 17, h, m)  # noqa: E731
    assert nightly.hold_why(at(21, 59), CFG, lambda: 7200) == "", "before the cutoff nothing is held"
    assert nightly.hold_why(at(22, 0), CFG, lambda: 3600) == "" and nightly.hold_why(at(23, 0), CFG, lambda: 3600) == "", "it fits exactly"
    assert "does not fit before the freeze at 00:00" in nightly.hold_why(at(23, 1), CFG, lambda: 3600)
    assert "no landed step" in nightly.hold_why(at(22, 30), CFG, lambda: None)
    assert nightly.hold_why(datetime(2026, 11, 18, 0, 0), CFG, lambda: 9999) == "", "from the freeze on a step starts again"


def test_a_lanes_median_is_over_its_landed_steps_only(state):
    _landed("a", "1", "2026-11-17T10:00:00", "2026-11-17T10:10:00")
    _landed("a", "2", "2026-11-17T11:00:00", "2026-11-17T11:50:00")
    _landed("a", "3", "2026-11-17T12:00:00", "2026-11-17T12:20:00")
    _landed("b", "1", "2026-11-17T10:00:00", "2026-11-17T15:00:00")
    assert nightly.median_land_s(journal.read(), "a") == 20 * 60
    assert nightly.median_land_s(journal.read(), "none") is None


def test_the_loop_holds_a_new_step_after_the_cutoff_and_says_why_once(state):
    lane(state)
    _landed("lane-a", "0.1", "2026-11-17T10:00:00", "2026-11-17T11:30:00")
    fake = Fake()
    fake.procs.nightly, fake.procs.now = CFG, lambda: datetime(2026, 11, 17, 22, 40)
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert fake.starts == [], "a 90 min median does not fit in the 80 min left"
    assert len([r for r in journal.read() if r.get("state") == "night-hold"]) == 1
    fake.procs.now = lambda: datetime(2026, 11, 17, 21, 0)
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert [s[1] for s in fake.starts] == ["1.1"], "before the cutoff the step starts"


class Night:
    def __init__(self, **rc):
        self.rc, self.calls, self.texts, self.alerts = rc, [], [], []
        self.runners = nightly.Runners(head=lambda: "f" * 40, check=self.part("check"), dmg=self.part("dmg"), smoke=self.part("smoke"),
                                       publish=self.part("publish"), text=self.texts.append, test_list=lambda sha: f"try {sha[:7]}")

    def part(self, name):
        def run(sha):
            self.calls.append((name, sha))
            return (self.rc.get(name, 0), f"{name} output\nlast {name}")
        return run


def perf_line(**res):
    return "pytest exit 0\nPERF-RESULT " + json.dumps({"ok": False, "reds": [], "void": "", **res}) + "\n"


@pytest.mark.parametrize("res, want", [
    ({"ok": True}, "green"),
    ({"ok": False, "reds": ["bench_x: 8% over"]}, "red"),
    ({"ok": True, "void": "VOID: the machine was not idle: neither pass nor fail"}, "void"),
    ({"ok": False, "reds": ["REFUSED: no benchmark ran"]}, "refused"),
])
def test_perf_state_is_the_perf_result_verdict_never_the_exit_code(state, res, want):
    """The script exits 0 whatever it found: a VOID or REFUSED run is journalled as such and is never perf-green."""
    n = Night()
    n.runners.perf = lambda sha: (0, perf_line(**res))
    nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-18", n.alerts.append)
    assert [r["state"] for r in journal.read() if r["event"] == "nightly" and r["state"].startswith("perf-")] == [f"perf-{want}"]


def test_a_perf_run_with_no_result_line_is_refused_not_green(state):
    n = Night()
    n.runners.perf = lambda sha: (0, "pytest exit 0\n")
    nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-18", n.alerts.append)
    assert [r["state"] for r in journal.read() if r["event"] == "nightly" and r["state"].startswith("perf-")] == ["perf-refused"]


@pytest.mark.parametrize("out", ["PERF-RESULT {bad}\n", 'PERF-RESULT {"ok": tru}\n'])
def test_a_garbled_perf_result_line_is_refused_and_never_raises_out_of_the_night(state, out):
    n = Night()
    n.runners.perf = lambda sha: (0, out)
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-18", n.alerts.append)
    assert [r["state"] for r in journal.read() if r["event"] == "nightly" and r["state"].startswith("perf-")] == ["perf-refused"]


def test_perf_runs_after_the_parts_and_a_red_perf_never_blocks_the_night(state):
    """#8256: perf is the nightly's (idle machine, its own timeout), never a train's or a check's; its red is a row, not a red night."""
    n = Night()
    n.runners.perf = lambda sha: n.calls.append(("perf", sha)) or (0, perf_line(ok=True))
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-18", n.alerts.append)
    assert [c[0] for c in n.calls][-1] == "perf" and not n.alerts
    n2 = Night(perf=1)
    n2.runners.perf = n2.part("perf")
    assert nightly.run_night(CFG, n2.runners, "a" * 40, "2026-11-19", n2.alerts.append) and not n2.alerts
    assert [r["state"] for r in journal.read() if r["event"] == "nightly" and r["state"].startswith("perf-")] == ["perf-green", "perf-red"]


def test_at_the_freeze_the_integration_head_is_the_candidate_once_a_night(state):
    n = Night()
    before, at = datetime(2026, 11, 17, 23, 59), datetime(2026, 11, 18, 0, 0, 5)
    nightly.when_due(CFG, n.runners, before, n.alerts.append, None, [])
    assert n.calls == [], "not yet"
    nightly.when_due(CFG, n.runners, at, n.alerts.append, None, [])
    nightly.when_due(CFG, n.runners, datetime(2026, 11, 18, 0, 5), n.alerts.append, None, [])
    cands = [r for r in journal.read() if r["event"] == "nightly" and r["state"] == "candidate"]
    assert [(c["night"], c["sha"]) for c in cands] == [("2026-11-17", "f" * 40)], "one candidate for the night of the 17th"
    assert sorted(c[0] for c in n.calls).count("check") == 1
    nightly.when_due(CFG, n.runners, datetime(2026, 11, 19, 10, 0), n.alerts.append, None, [])
    assert len([r for r in journal.read() if r.get("state") == "candidate"]) == 1, "a freeze long past is not started late"


def test_the_nightly_publishes_and_texts_only_when_every_part_is_green(state):
    n = Night()
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-17", n.alerts.append) is True
    assert [c[0] for c in n.calls][-2:] == ["smoke", "publish"] and {c[0] for c in n.calls[:2]} == {"check", "dmg"}
    assert n.texts == ["try aaaaaaa"] and n.alerts == []


@pytest.mark.parametrize("red, published", [("check", ()), ("dmg", ()), ("smoke", ("check", "dmg")), ("publish", ("check", "dmg", "smoke"))])
def test_a_red_part_publishes_nothing_and_raises_one_alert_naming_it(state, red, published):
    n = Night(**{red: 1})
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-17", n.alerts.append) is False
    assert len(n.alerts) == 1 and f"red at {red}" in n.alerts[0] and f"last {red}" in n.alerts[0]
    assert n.texts == [] and ("publish" in [c[0] for c in n.calls]) == (red == "publish")


def test_the_parts_run_in_clean_trees_at_the_frozen_sha_and_auto_notes_runs_before_the_dmg(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((machine, script)) or (0, ""))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    r = nightly.real_runners(tmp_path, CFG, "integration", tmp_path / "s")
    r.check("c" * 40), r.dmg("c" * 40)
    check, dmg = seen
    assert check[0] == "m4" and "git clone -q --no-checkout git@x:o/r.git" in check[1] and f"checkout -q {'c' * 40}" in check[1]
    assert "GATE_FOOTPRINT_MB=14336 PYTHONPATH=. python3 -m fichero_builder verify-all --full" in check[1], "the footprint rides the verify command"
    assert "verify-all --full" in check[1] and str(tmp_path) not in check[1].split("verify-all")[0], "never the loop's checkout"
    assert dmg[0] == "local" and f"checkout -q {'c' * 40}" in dmg[1]
    assert dmg[1].index("release_guard.py auto-notes") < dmg[1].index("release-all.sh --dev --skip-testflight")


def test_the_perf_part_runs_in_a_clone_of_its_own_on_the_check_runner_with_its_own_timeout_and_no_build_lock(monkeypatch, tmp_path):
    """#8256: never the build lock, never the build tree (the DMG's clone), a timeout of its own."""
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((machine, script, timeout)) or (0, ""))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    cfg = nightly.Cfg((22, 0), (0, 0), "imac", "local", "local", "dev", 1)
    (tmp_path / "harness.toml").write_text('[check]\nremote = ["imac:~/gate1"]\n')
    r = nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s")
    r.perf("c" * 40), r.dmg("c" * 40)
    perf, dmg = seen
    assert perf[0] == "imac" and "scripts/perf_engine_run.py" in perf[1] and perf[2] == nightly.PERF_S
    assert "build.lock" not in perf[1]
    assert '"$HOME"/gate1/venv/bin/python scripts/perf_engine_run.py' in perf[1], "the [check].remote gate of that host"
    assert "/venv/bin/python scripts/perf_engine_run.py" in perf[1] and "&& python3 scripts/perf_engine_run.py" not in perf[1], "a remote runner uses the gate venv, never a bare python3"

    def tree(script):
        return script.split("cd ")[1].split(" ")[0]
    assert tree(perf[1]) != tree(dmg[1]), "a clone of its own, not the build tree"


def test_a_remote_check_runner_runs_the_check_over_ssh_as_the_login_user_never_the_jail_user(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((machine, script)) or (0, ""))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    cfg = nightly.Cfg((22, 0), (0, 0), "imac", "local", "local", "dev", 14336)
    nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s").check("c" * 40)
    machine, script = seen[0]
    assert machine == "imac" and "verify-all --full --root" in script and "--no-jail" in script
    assert str(tmp_path / "s") not in script, "the loop's state path does not exist on the remote"
    local = nightly.real_runners(tmp_path, nightly.Cfg((22, 0), (0, 0), "local", "local", "local", "dev", 1), "integration", tmp_path / "s")
    local.check("c" * 40)
    assert "--no-jail" not in seen[1][1], "a local check keeps the jail"


def test_verify_as_self_never_requires_or_enters_the_jail(monkeypatch, tmp_path):
    from fichero_builder import verify, check_tool, jail
    monkeypatch.setattr(jail, "load", lambda root: (_ for _ in ()).throw(AssertionError("the jail was read")))
    monkeypatch.setattr(check_tool, "load", lambda root: type("C", (), {"guard_skip": frozenset(), "parallel": 1})())
    monkeypatch.setattr(check_tool, "_git", lambda *a, **k: {"stdout_tail": "f" * 40})
    entered = []
    monkeypatch.setattr(check_tool, "_jail_enter", lambda j: entered.append(j))
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("stop here")))
    with pytest.raises(RuntimeError, match="stop here"):
        verify.verify(tmp_path, as_self=True)
    assert entered == [None]


def test_each_part_has_one_fixed_clone_dir_and_a_machines_dir_is_used(monkeypatch, tmp_path):
    """No per-process /tmp name: the local parts clone under the state dir, a `host:dir` machine under its dir, a bare host under
    ~/fichero-nightly; the next night replaces the clone (rm -rf first)."""
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((machine, script)) or (0, ""))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    cfg = nightly.Cfg((22, 0), (0, 0), "imac:~/code/fichero-worktrees/nightly", "local", "local", "dev", 14336)
    r = nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s")
    r.check("c" * 40), r.dmg("c" * 40), r.smoke("c" * 40)
    check, dmg, smoke = (x[1] for x in seen)
    assert check.startswith('rm -rf "$HOME"/code/fichero-worktrees/nightly/check &&') and "fichero-nightly-" not in check
    assert dmg.startswith(f"rm -rf {tmp_path}/s/nightly/dmg &&") and f"cd {tmp_path}/s/nightly/dmg &&" in smoke, "the smoke runs in the DMG's tree"
    assert f"APP_SRC={tmp_path}/s/nightly/dmg/'fichero/build/xcode/Products/Dev Embedded/Fichero.app'" in smoke, \
        "2026-11-26 03:53: the smoke looked in Products/Release; a --dev build is the Dev Embedded configuration's"


def test_a_smoke_on_another_machine_clones_the_sha_and_copies_the_built_app_over(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((machine, script)) or (0, ""))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    cfg = nightly.Cfg((22, 0), (0, 0), "m4", "local", "m4", "dev", 14336)
    nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s").smoke("c" * 40)
    (m1, s1), (m2, s2), (m3, s3) = seen
    assert (m1, m2, m3) == ("m4", "local", "m4") and f"checkout -q {'c' * 40}" in s1
    # 2026-11-26: the copy sat inside the clone that `_clean_tree` wipes, so each night re-sent 3.7 GB (past the hour); it lives beside it
    assert s2.startswith("rsync -a --delete") and "/Products/Dev Embedded/Fichero.app'/ m4:fichero-nightly/smoke-app/Fichero.app/" in s2
    assert 'rm -rf "$HOME"/fichero-nightly/smoke &&' in s1 and 'mkdir -p "$HOME"/fichero-nightly/smoke-app/Fichero.app' in s1, "the wipe spares the copy"
    assert 'APP_SRC="$HOME"/fichero-nightly/smoke-app/Fichero.app scripts/smoke-release-embedded-backend.sh' in s3
    with pytest.raises(ValueError, match="needs a local build_machine"):
        nightly.real_runners(tmp_path, nightly.Cfg((22, 0), (0, 0), "m4", "imac", "m4", "dev", 1), "integration", tmp_path)


def test_after_the_publish_the_releases_are_cleared_and_the_text_lists_the_build_folder_sizes(state):
    """#6589 2026-11-20: a release on GitHub is deleted locally (DMGs, archives, staging) and the nightly report lists build-folder sizes."""
    n = Night()
    n.runners.cleanup = n.part("cleanup")
    n.runners.sizes = lambda: "3.4G build/releases"
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-17", n.alerts.append) is True
    assert [c[0] for c in n.calls][-2:] == ["publish", "cleanup"]
    assert n.texts == ["try aaaaaaa\nBuild folders:\n3.4G build/releases"] and n.alerts == []


def test_nothing_is_cleared_while_the_release_is_not_published(state):
    n = Night(publish=1)
    n.runners.cleanup = n.part("cleanup")
    nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-17", n.alerts.append)
    assert "cleanup" not in [c[0] for c in n.calls]


def test_a_failed_clear_is_a_row_and_never_unpublishes_the_night(state):
    n = Night(cleanup=1)
    n.runners.cleanup = n.part("cleanup")
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-17", n.alerts.append) is True
    assert [r["state"] for r in journal.read() if r["event"] == "nightly"][-2:] == ["cleanup-red", "published"] and n.alerts == []


def test_the_real_clear_removes_the_trees_releases_and_the_loops_old_dmgs_and_the_sizes_are_du(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((machine, script)) or (0, "1G x"))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    r = nightly.real_runners(tmp_path, CFG, "integration", tmp_path / "s")
    r.cleanup("c" * 40)
    r.sizes()
    clear, size = seen
    assert f"rm -rf {tmp_path}/s/nightly/dmg/build/releases" in clear[1] and f"{tmp_path}/build/releases" in clear[1]
    assert "du -sh" in size[1] and f"{tmp_path}/s/nightly/dmg/build" in size[1]


# local.nightly.detached and local.nightly.notarize-own-timeout (#6589): the loop's re-exec killed the nightly thread seconds after its
# candidate row, and the DMG part's 2-hour timeout cut off notarization

def test_with_a_spawn_the_nightly_starts_detached_never_as_a_thread(state):
    n, spawned, threads = Night(), [], []
    nightly.when_due(CFG, n.runners, datetime(2026, 11, 18, 0, 0, 5), n.alerts.append, {}, threads, spawn=lambda sha, night: spawned.append((sha, night)))
    assert spawned == [("f" * 40, "2026-11-17")] and threads == [] and n.calls == []


class P:
    def __init__(self, pid):
        self.pid = pid


def test_the_detached_nightly_is_one_process_with_a_pid_file_and_a_second_start_refuses(state):
    seen = []
    popen = lambda argv, **k: seen.append((argv, k)) or P(4242)  # noqa: E731
    assert nightly.start_detached(state, journal.STATE, "a" * 40, "2026-11-17", popen=popen, alive=lambda pid: False) == 4242
    argv, k = seen[0]
    assert argv[2:4] == ["fichero_builder", "nightly-run"] and "--sha" in argv and k["start_new_session"] is True, "its own session: a re-exec never ends it"
    assert nightly.running(journal.STATE, alive=lambda pid: pid == 4242)["night"] == "2026-11-17"
    assert nightly.start_detached(state, journal.STATE, "b" * 40, "2026-11-18", popen=popen, alive=lambda pid: True) == 0 and len(seen) == 1
    assert [r["state"] for r in journal.read() if r["event"] == "nightly"] == ["detached", "already-running"]


def test_a_restarted_loop_adopts_a_live_nightly_by_pid_and_a_dead_one_with_no_result_is_one_alert(state):
    alerts = []
    nightly.ADOPTED.clear()
    nightly.start_detached(state, journal.STATE, "a" * 40, "2026-11-17", popen=lambda argv, **k: P(77), alive=lambda pid: False)
    nightly.adopt(journal.STATE, alerts.append, alive=lambda pid: True)
    nightly.adopt(journal.STATE, alerts.append, alive=lambda pid: True)
    assert [r["state"] for r in journal.read() if r["event"] == "nightly"].count("adopted") == 1 and alerts == []
    nightly.adopt(journal.STATE, alerts.append, alive=lambda pid: False)
    assert len(alerts) == 1 and "ended with no result" in alerts[0] and not (journal.STATE / nightly.PID).exists()
    nightly.start_detached(state, journal.STATE, "a" * 40, "2026-11-18", popen=lambda argv, **k: P(78), alive=lambda pid: False)
    journal.append("nightly", state="published", night="2026-11-18", sha="a" * 40, detail="")
    nightly.adopt(journal.STATE, alerts.append, alive=lambda pid: False)
    assert len(alerts) == 1, "a night that published is not an alert"


def test_the_nightly_run_verb_runs_the_night_and_clears_its_own_pid_file(state, monkeypatch):
    import json
    import os

    (state / "harness.toml").write_text((state / "harness.toml").read_text() + '[nightly]\nno_new_steps_at = "22:00"\nfreeze_at = "00:00"\n'
                                        'check_runner = "m4"\nbuild_machine = "local"\nsmoke_machine = "local"\npublish = "dev"\ncheck_footprint_mb = 14336\n')
    journal.STATE.mkdir(parents=True, exist_ok=True)
    (journal.STATE / nightly.PID).write_text(json.dumps({"pid": os.getpid(), "night": "2026-11-17", "sha": "a" * 40}))
    n = Night()
    assert nightly.run_detached(state, journal.STATE, "a" * 40, "2026-11-17", n.alerts.append, runners=n.runners) is True
    assert not (journal.STATE / nightly.PID).exists() and n.texts == ["try aaaaaaa"]


def test_notarization_has_its_own_budget_and_polls_never_waits(monkeypatch, tmp_path):
    ok = {"no_new_steps_at": "22:00", "freeze_at": "00:00", "check_runner": "m4", "build_machine": "local", "smoke_machine": "local", "publish": "dev", "check_footprint_mb": 14336}
    assert nightly.load({"nightly": ok}).notarize_timeout_min == 90
    cfg = nightly.load({"nightly": {**ok, "notarize_timeout_min": 120}})
    with pytest.raises(ValueError, match="unknown keys"):
        nightly.load({"nightly": {**ok, "notarise_timeout_min": 120}})
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((script, timeout)) or (0, ""))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s").dmg("c" * 40)
    script, timeout = seen[0]
    assert "FICHERO_NOTARY_MAX_POLLS=360" in script and "FICHERO_NOTARY_POLL_SECONDS=20" in script and "--wait" not in script
    assert timeout == nightly.BUILD_S + 2 * 120 * 60


def test_nightly_is_a_known_table(tmp_path):
    from fichero_builder import check_tool

    (tmp_path / "harness.toml").write_text('[nightly]\nfreeze_at = "00:00"\n')
    assert check_tool.rules_warnings(tmp_path) == []


# local.nightly.preflight and the night of 2026-11-24 (journal 2026-11-25 03:23-05:53): the night was lost to a restart between its
# candidate row and its start, the DMG part found no project python in its plain clone, and the check ran on a machine with no jail user

def _venv_root(tmp_path):
    venv = tmp_path / "venv"
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "python").write_text("")
    (tmp_path / "scripts").mkdir(exist_ok=True)
    (tmp_path / "scripts" / "find_project_python.sh").write_text(f'#!/usr/bin/env bash\necho "{venv}/bin/python"\n')
    return venv


def test_the_local_parts_run_with_the_project_venv_first_and_the_dmg_clone_has_its_venv(monkeypatch, tmp_path):
    """03:40: "error: project Python not found; create .venv in the main checkout": the DMG part's tree is a plain clone."""
    venv = _venv_root(tmp_path)
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((machine, script)) or (0, ""))
    real = nightly.subprocess.run
    monkeypatch.setattr(nightly.subprocess, "run", lambda argv, **k: real(argv, **k) if argv[0] == "bash"
                        else type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    cfg = nightly.Cfg((23, 30), (1, 0), "local", "local", "imac", "dev", 14336)
    r = nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s")
    r.check("c" * 40), r.dmg("c" * 40), r.publish("c" * 40)
    check, dmg, publish = (s for _, s in seen)
    for s in (check, dmg, publish):
        assert s.startswith(f"export PATH={venv}/bin:\"$PATH\" && "), "the venv's python3 before any bare python3"
    tree = f"{tmp_path}/s/nightly/dmg"
    assert f"ln -sfn {venv} {tree}/.venv && echo .venv >> {tree}/.git/info/exclude" in dmg
    assert dmg.index("ln -sfn") < dmg.index("release-all.sh"), "linked before the release scripts look for it"


def test_a_restart_between_the_freeze_and_the_start_does_not_lose_the_night(state):
    """03:23:44 candidate row, 03:23:49 the loop restarted, and nothing ran: with a detached start, the start comes first."""
    n, threads = Night(), []

    def dies(sha, night):
        raise SystemExit("the loop re-execs here")
    with pytest.raises(SystemExit):
        nightly.when_due(CFG, n.runners, datetime(2026, 11, 18, 0, 0, 5), n.alerts.append, {}, threads, spawn=dies)
    assert not [r for r in journal.read() if r.get("state") == "candidate"], "no candidate row: the night is still due"
    spawned = []
    nightly.when_due(CFG, n.runners, datetime(2026, 11, 18, 0, 1), n.alerts.append, {}, threads, spawn=lambda sha, night: spawned.append(night))
    assert spawned == ["2026-11-17"] and [r["state"] for r in journal.read() if r["event"] == "nightly"] == ["candidate"]


def test_a_text_that_cannot_go_after_the_publish_keeps_the_night_published_and_says_so(state):
    """2026-11-25 20:30: the live loop's environment had no FICHERO_NIGHTLY_TEXT_TO; the text raised after the publish and the night
    would have had no `published` row (the adopter then says it ended with no result)."""
    n = Night()

    def no_one(msg):
        raise RuntimeError("FICHERO_NIGHTLY_TEXT_TO names nobody to text")
    n.runners.text = no_one
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-17", n.alerts.append) is True
    states = [r["state"] for r in journal.read() if r["event"] == "nightly"]
    assert states[-2:] == ["published", "text-red"] and n.alerts == ["the nightly of aaaaaaaaa is published but the owner's text failed: FICHERO_NIGHTLY_TEXT_TO names nobody to text"]


def test_the_preflight_names_each_red_of_that_night_before_any_build(monkeypatch, tmp_path):
    cfg = nightly.Cfg((23, 30), (1, 0), "imac:~/code/fichero-worktrees/nightly", "local", "imac", "dev", 14336)
    rules = {"jail": {"user": "fichero-worker", "workroot": "/Users/Shared/fichero-worker"}}
    monkeypatch.delenv("FICHERO_NIGHTLY_TEXT_TO", raising=False)
    bad = nightly.preflight(tmp_path, cfg, rules, which=lambda script: (0, ""))
    assert any("no project venv" in b for b in bad)
    assert not any("jail user" in b for b in bad), "a remote check_runner is no red: it runs as the ssh login user"
    assert any("FICHERO_NIGHTLY_TEXT_TO" in b for b in bad)
    _venv_root(tmp_path)
    monkeypatch.setenv("FICHERO_NIGHTLY_TEXT_TO", "someone")
    tonight = nightly.Cfg((23, 30), (1, 0), "local", "local", "imac", "dev", 14336)
    assert nightly.preflight(tmp_path, tonight, rules, which=lambda script: (0, "3.12.8")) == []
    no_toml = nightly.preflight(tmp_path, tonight, rules, which=lambda s: (1, "No module named 'tomllib'") if "tomllib" in s else (0, ""))
    assert no_toml[0].startswith("the project venv's python")
    no_ssh = nightly.preflight(tmp_path, tonight, rules, which=lambda s: (255, "ssh: connect to host imac: Operation timed out") if "ssh" in s else (0, ""))
    assert no_ssh[0].startswith("imac is not reachable")


def _ci_night(plan):
    from fichero_builder import ci
    from test_ci_train import Clock, FakeHosted
    n, h, clock = Night(), FakeHosted(plan), Clock()
    cfg = ci.Cfg(nightly=True, xcode_cloud_hours_month=25, xcode_workflow="Fichero Full Plan")
    n.runners.ci = lambda sha, night: ci.nightly_part(cfg, h, sha, night, n.alerts.append, clock=clock, sleep=clock.sleep)
    return n, h


def test_the_nightly_dispatches_ci_on_the_frozen_sha_and_verify_waits_for_its_checks(state):
    from test_ci_train import check
    sha = "a" * 40
    n, h = _ci_night({sha: [[check("train-gate", status="in_progress", conclusion="")],
                            [check("train-gate", seconds=1500, cid=2), check("Fichero Full Plan | Test", seconds=1200, cid=3)]]})
    assert nightly.run_night(CFG, n.runners, sha, "2026-11-26", n.alerts.append) is True
    assert ("push", sha, "nightly/2026-11-26") in h.calls and ("dispatch", "nightly/2026-11-26", None) in h.calls
    assert not any(c[0] == "push" and "train/" in c[2] for c in h.calls)
    (row,) = [r for r in journal.read() if r.get("state") == "ci-green"]
    assert "train-gate success 25 min" in row["detail"] and "Fichero Full Plan | Test success 20 min" in row["detail"]
    assert "train-gate success 25 min" in n.texts[0], "the report lists each check with its minutes"


@pytest.mark.parametrize("ci_says", ["red", "missing"])
def test_a_red_or_missing_nightly_check_publishes_nothing(state, ci_says):
    from test_ci_train import check
    sha = "a" * 40
    plan = ({sha: [[check("train-gate", "failure"), check("Fichero Full Plan | Test", cid=3)], [check("train-gate", "failure", cid=4), check("Fichero Full Plan | Test", cid=3)]]} if ci_says == "red"
            else {sha: [[check("engine (1/8)", status="in_progress", conclusion="")]]})
    n, h = _ci_night(plan)
    assert nightly.run_night(CFG, n.runners, sha, "2026-11-26", n.alerts.append) is False
    assert "publish" not in [c[0] for c in n.calls] and n.texts == []
    assert any("red at ci" in a for a in n.alerts)


def test_a_failing_part_leaves_its_whole_log_and_the_row_names_it_and_status_shows_it(state, capsys):
    whole = "".join(f"line {i}\n" for i in range(500)) + "x.swift:3: error: boom\nTest failed\nResult bundle: /r/x.xcresult\n" + "".join(f"tail {i}\n" for i in range(100))
    n = Night(dmg=1)
    n.runners.dmg = lambda sha: (65, whole)
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-11-17", n.alerts.append) is False
    row = next(r for r in journal.read() if r["state"] == "dmg-red")
    log = state / "s" / "nightly" / "logs" / "2026-11-17" / "dmg.log"
    assert row["log"] == str(log) and log.read_text() == whole, "the log is the whole output, not a tail"
    assert "error: boom" in row["detail"] and "Test failed" in row["detail"] and "x.xcresult" in row["detail"]
    assert any(r["state"] == "check-green" and r["log"].endswith("check.log") for r in journal.read())
    assert any(f"dmg-red  log: {log}" in ln for ln in nightly.status(journal.read()))


def test_logs_older_than_seven_days_are_deleted(state):
    for d in ("2026-11-09", "2026-11-10", "2026-11-11", "notadate"):
        (state / "s" / "nightly" / "logs" / d).mkdir(parents=True)
    nightly.keep_log("2026-11-17", "check", "ok")
    left = sorted(p.name for p in (state / "s" / "nightly" / "logs").iterdir())
    assert left == ["2026-11-11", "2026-11-17", "notadate"]


def test_a_pruned_night_folder_that_another_part_already_removed_is_not_an_error(state, monkeypatch):
    (state / "s" / "nightly" / "logs" / "2026-11-01").mkdir(parents=True)
    real = nightly.shutil.rmtree
    monkeypatch.setattr(nightly.shutil, "rmtree", lambda d, **k: (real(d, **k), real(d, **k)))  # the second part's rmtree finds it gone
    assert nightly.keep_log("2026-11-17", "check", "ok").read_text() == "ok"


def test_the_tip_watchs_whole_suite_run_and_probe_have_clones_of_their_own(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append(script) or (1, ""))
    real = nightly.subprocess.run
    monkeypatch.setattr(nightly.subprocess, "run", lambda argv, **k: real(argv, **k) if argv[0] == "bash"
                        else type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    cfg = nightly.Cfg((23, 30), (1, 0), "local", "local", "imac", "dev", 14336)
    r = nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s")
    r.check("c" * 40), r.check("c" * 40, "tip-check"), r.probe("c" * 40, "tests/unit/test_a.py::test_x")
    night, tip, probe = seen
    assert f"{tmp_path}/s/nightly/check" in night and f"{tmp_path}/s/nightly/check" not in tip and f"{tmp_path}/s/nightly/tip-check" in tip
    assert f"{tmp_path}/s/nightly/tip-probe" in probe and "pytest tests/unit/test_a.py::test_x" in probe
    assert r.probe("c" * 40, "tests/unit/test_a.py::test_x") is True


def test_the_release_takes_the_green_tip_waits_with_one_alert_naming_the_reds_rechecks_every_30_min_and_gives_up_at_0800(state):
    from fichero_builder import tip_watch
    n = Night()
    (journal.STATE / "tip-green.json").unlink()
    tip_watch.write({"reds": ["t/test_a.py::test_x"]})
    at = lambda h, m: datetime(2026, 11, 18, h, m, 5)  # noqa: E731
    nightly.when_due(CFG, n.runners, at(0, 0), n.alerts.append, None, [])
    nightly.when_due(CFG, n.runners, at(0, 10), n.alerts.append, None, [])
    assert n.calls == [] and len(n.alerts) == 1 and "t/test_a.py::test_x" in n.alerts[0], "one alert, naming the tip's reds"
    assert len([r for r in journal.read() if r.get("state") == "waiting"]) == 1 and not [r for r in journal.read() if r.get("state") == "candidate"]
    nightly.when_due(CFG, n.runners, at(0, 31), n.alerts.append, None, [])
    assert len([r for r in journal.read() if r.get("state") == "waiting"]) == 2 and len(n.alerts) == 1, "looks again after 30 min, no second alert"
    _tip_green("a" * 40, at(3, 0))  # a tip greens at 03:00: that sha is the candidate, no head is taken
    nightly.when_due(CFG, n.runners, at(3, 1), n.alerts.append, None, [])
    assert {c[1] for c in n.calls} == {"a" * 40}
    m = Night()
    (journal.STATE / "tip-green.json").unlink()
    nightly.when_due(CFG, m.runners, datetime(2026, 11, 19, 0, 0, 5), m.alerts.append, None, [])
    nightly.when_due(CFG, m.runners, datetime(2026, 11, 19, 8, 1), m.alerts.append, None, [])
    nightly.when_due(CFG, m.runners, datetime(2026, 11, 19, 8, 40), m.alerts.append, None, [])
    assert m.calls == [] and len(m.alerts) == 2 and "skipped for the day" in m.alerts[1], "gives up once, with an alert"


def test_a_green_tip_older_than_24_h_or_already_released_is_no_candidate(state):
    rows = [{"event": "nightly", "state": "published", "sha": "e" * 40, "ts": "2026-11-10T01:00:00"}]
    now = datetime(2026, 11, 18, 0, 0, 5)
    _tip_green("f" * 40, datetime(2026, 11, 17, 0, 30, 0))
    assert nightly.green_candidate(now, rows) == "f" * 40
    _tip_green("f" * 40, datetime(2026, 11, 16, 23, 0, 0))
    assert nightly.green_candidate(now, rows) == "", "older than 24 h"
    _tip_green("e" * 40, datetime(2026, 11, 17, 23, 0, 0))
    assert nightly.green_candidate(now, rows) == "", "the sha of the last release"
    _tip_green("f" * 40, datetime(2026, 11, 17, 0, 30, 0))
    rows[0]["ts"] = "2026-11-17T01:00:00"
    assert nightly.green_candidate(now, rows) == "", "greened before the last release"


def test_a_decided_night_reads_no_journal_on_later_ticks_and_the_first_tick_reads_the_nightly_rows_only(state, monkeypatch):
    n = Night()
    monkeypatch.setattr(journal, "read", lambda *a, **k: pytest.fail("the whole journal is parsed"))
    real, seen = journal.read_cached, []
    monkeypatch.setattr(journal, "read_cached", lambda *a, markers=(), **k: seen.append(markers) or real(*a, markers=markers, **k))
    nightly.when_due(CFG, n.runners, datetime(2026, 11, 18, 0, 0, 5), n.alerts.append, None, [])  # candidate row written
    assert seen == [(b'"nightly"',)], "one read, of the nightly rows only"
    nightly.when_due(CFG, n.runners, datetime(2026, 11, 18, 0, 1), n.alerts.append, None, [])  # sees the row: decided
    nightly.when_due(CFG, n.runners, datetime(2026, 11, 18, 12, 0), n.alerts.append, None, [])
    assert len(seen) == 2, "once decided, no tick reads again"


def test_status_gives_each_nights_alerts_per_landing_without_those_a_rule_answered(state):
    """#6893 gains-auto: the night's report line says alerts per landing (target 0.5) and the rules' auto rows per landing."""
    rows = [{"ts": "2026-11-17T10:00:00", "event": "nightly", "night": "2026-11-17", "state": "check-green"}]
    rows += [{"ts": "2026-11-17T11:00:0%d" % i, "event": "queue", "state": "landed"} for i in range(4)]
    rows += [{"ts": "2026-11-17T12:00:00", "event": "alert", "id": 1}, {"ts": "2026-11-17T12:01:00", "event": "alert", "id": 2},
             {"ts": "2026-11-17T12:02:00", "event": "alert-answer", "id": 2, "rule": "runner-down"},
             {"ts": "2026-11-17T12:03:00", "event": "auto", "rule": "runner-down"},
             {"ts": "2026-11-18T12:00:00", "event": "alert", "id": 3}]
    assert "  alerts per landing 0.25 (1 alerts, 4 landings; 1 answered by a rule)" in nightly.status(rows)
    rows = [r for r in rows if r["event"] != "queue"]
    assert "  alerts per landing: none landed" in nightly.status(rows)


def test_the_perf_interpreter_is_the_check_remote_gate_of_the_host_never_the_nightly_dir_and_no_gate_is_refused(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append(script) or (0, ""))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    cfg = nightly.Cfg((22, 0), (0, 0), "imac:~/fichero-nightly", "local", "local", "dev", 1)
    (tmp_path / "harness.toml").write_text('[check]\nremote = ["air:~/ga", "imac:~/gate1", "imac:~/gate2"]\n')
    nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s").perf("c" * 40)
    assert '"$HOME"/gate1/venv/bin/python scripts/perf_engine_run.py' in seen[0] and "fichero-nightly/venv" not in seen[0]
    (tmp_path / "harness.toml").write_text('[check]\nremote = ["air:~/ga"]\n')
    seen.clear()
    rc, out = nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s").perf("c" * 40)
    assert seen == [] and nightly.perf_rung.verdict(nightly.perf_rung.read(out)) == "refused", "no gate for the host: nothing is dispatched"
    (tmp_path / "harness.toml").write_text('[check]\nremote = ["imac:~/gate1"]\nremote_python = "/opt/py/bin/python"\n')
    nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s").perf("c" * 40)
    assert "/opt/py/bin/python scripts/perf_engine_run.py" in seen[0]


def _hosted_fakes(monkeypatch, got):
    from fichero_builder import actions, ci
    made, calls = [], []

    class H:
        def __init__(self, cfg, root):
            made.append((cfg, root))

        def jobs(self, run):
            calls.append(("jobs", self, run))
            return [{"id": 5, "conclusion": "failure"}, {"id": 6, "conclusion": "success"}]

        def failed_log(self, run, job):
            calls.append(("log", self, job))
            return f"log {job}"

    def fetch(root, sha, branch, land, mode, only, timeout_s, h=None, **k):
        calls.append(("fetch", h, branch, mode))
        return got
    monkeypatch.setattr(ci, "Hosted", H)
    monkeypatch.setattr(actions, "fetch_swift", fetch)
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    return made, calls


def test_the_nightly_hosted_swift_uses_one_client_from_the_loaded_ci_table(monkeypatch, tmp_path):
    (tmp_path / "harness.toml").write_text('[land]\nbranch = "integration"\n[ci]\nnightly = true\nrepo = "o/r"\nremote = "up"\n')
    made, calls = _hosted_fakes(monkeypatch, {"state": "red", "run": 9})
    r = nightly.real_runners(tmp_path, CFG, "integration", tmp_path / "s")
    assert r.hosted_swift is not None
    assert r.hosted_swift("c" * 40, "n") == ("red", "9", "log 5")
    fetch = next(c for c in calls if c[0] == "fetch")
    assert fetch[2:] == ("nightly", "tests") and fetch[1] is not None
    h_cfg = next(cfg for cfg, _ in made if cfg.wait_min == 100)
    assert (h_cfg.repo, h_cfg.remote, h_cfg.start_min) == ("o/r", "up", 100)
    assert {id(c[1]) for c in calls} == {id(fetch[1])}, "the push, the jobs and the logs go through the same client"
    assert [c[0] for c in calls] == ["fetch", "jobs", "log"]


def test_the_nightly_hosted_swift_is_off_when_the_ci_nightly_is_off(monkeypatch, tmp_path):
    (tmp_path / "harness.toml").write_text('[land]\nbranch = "integration"\n[ci]\nnightly = false\n')
    _hosted_fakes(monkeypatch, {"state": "green", "run": 1})
    assert nightly.real_runners(tmp_path, CFG, "integration", tmp_path / "s").hosted_swift is None


def test_the_preflight_names_the_briefcase_requires_the_venv_lacks_in_one_row(monkeypatch, tmp_path):
    """#6444 item 3: a worker venv missing a briefcase-only require (htrmopo, spaCy) is one preflight row, not a red test an hour later."""
    _venv_root(tmp_path)
    (tmp_path / "fichero-server").mkdir()
    (tmp_path / "fichero-server" / "pyproject.toml").write_text(
        '[tool.briefcase.app.x]\nrequires = ["fastapi", "htrmopo>=1", "spacy[extra]==3.8"]\n[tool.briefcase.app.x.macOS]\nrequires = ["en-core-web-sm @ https://h/x.whl"]\n')
    monkeypatch.setenv("FICHERO_NIGHTLY_TEXT_TO", "someone")
    tonight = nightly.Cfg((23, 30), (1, 0), "local", "local", "imac", "dev", 14336)
    seen = []
    def which(s):
        if "importlib.metadata" in s:
            seen.append(s)
            return 1, "missing: htrmopo spacy"
        return 0, "3.12.8"
    bad = nightly.preflight(tmp_path, tonight, {}, which=which)
    assert len(bad) == 1 and "htrmopo spacy" in bad[0] and "briefcase" in bad[0], bad
    assert all(n in seen[0] for n in ("fastapi", "htrmopo", "spacy", "en-core-web-sm")), seen[0]
    assert nightly.preflight(tmp_path, tonight, {}, which=lambda s: (0, "3.12.8")) == []
