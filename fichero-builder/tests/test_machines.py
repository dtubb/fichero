"""dev-workflows.pool.machines-declare-capabilities, .placement-and-fallback, .one-heavy-per-machine; local.throughput.this-mac-lands,
local.throughput.idle-while-waiting-is-a-row (#6887): a `[machines]` entry that declares `role` says how much each Mac may run; the
router places a rung on the runner with the lowest running / declared slots and never on the land Mac while a runner slot is free.
Entries without `role` change nothing."""
from __future__ import annotations

import threading
import types
import time

import pytest

from fichero_builder import check_tool, journal, machines

DOC = {
    "check": {"remote": ["imac:~/g", "imac:~/g2", "m4:~/g"], "build_remotes": ["imac:~/g", "m4:~/g"]},
    "machines": {
        "imac": {"role": "runner", "ssh": "imac", "cores": 8, "ram_gb": 32, "check_slots": 5, "build_slots": 2, "test_workers": 2,
                 "min_free_gb": 20, "work_root": "/Volumes/D/gate", "checks_beside_build": 5},
        "m4air": {"role": "runner", "ssh": "m4", "cores": 10, "ram_gb": 16, "check_slots": 4, "build_slots": 1, "test_workers": 2,
                  "min_free_gb": 20, "work_root": "/Volumes/D/gate", "checks_beside_build": 2},
        "pro": {"role": "land", "cores": 8, "ram_gb": 32, "check_slots": 1, "build_slots": 0, "test_workers": 2,
                "min_free_gb": 30, "work_root": "/Users/Shared/w", "checks_beside_build": 0},
        "m1air": {"ssh": "air", "dir": "~/fichero-gate", "min_free_gb": 5},  # no role: a measure machine, untouched
    },
}


def _ms(doc=DOC):
    return {m.name: m for m in machines.declared(doc)}


def _row(name, **kw):
    return {"runner": name, "reachable": True, "cores": 8, "load": 2.0, "free_ram_gb": 10.0, "free_gb": 50.0, "swap_mb": 0.0, "at": 1000.0, **kw}


def _now(rows):
    return {k: {**r, "at": time.time()} for k, r in rows.items()}


ROWS = {"imac:~/g": _row("imac:~/g", load=4.0), "m4:~/g": _row("m4:~/g", cores=10, load=1.0)}


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)


def test_only_entries_that_declare_role_are_machines_and_a_missing_key_is_refused():
    ms = _ms()
    assert sorted(ms) == ["imac", "m4air", "pro"], "the entry without role is not a machine"
    assert (ms["imac"].check_slots, ms["imac"].build_slots, ms["m4air"].checks_beside_build, ms["pro"].spare) == (5, 2, 2, False)
    bad = {**DOC, "machines": {**DOC["machines"], "imac": {k: v for k, v in DOC["machines"]["imac"].items() if k != "cores"}}}
    with pytest.raises(ValueError, match=r"imac.*cores"):
        machines.declared(bad)


def test_a_runner_host_in_check_remote_that_no_machine_declares_is_refused():
    doc = {**DOC, "check": {**DOC["check"], "remote": [*DOC["check"]["remote"], "mini:~/g"]}}
    with pytest.raises(ValueError, match="mini"):
        machines.declared(doc)


def test_without_a_role_entry_nothing_is_declared_and_the_router_routes_as_today():
    doc = {"check": DOC["check"], "machines": {"m1air": DOC["machines"]["m1air"]}}
    assert machines.declared(doc) == ()
    assert machines.declared({}) == ()


def test_a_rules_file_with_a_machine_lacking_cores_is_refused(tmp_path):
    (tmp_path / "harness.toml").write_text(
        '[check]\nremote = ["imac:~/g"]\n[machines]\nimac = { role = "runner", ssh = "imac", ram_gb = 32, check_slots = 5, build_slots = 2,'
        ' test_workers = 2, min_free_gb = 20, work_root = "/v", checks_beside_build = 5 }\n')
    with pytest.raises(ValueError, match="cores"):
        check_tool.load(tmp_path)
    assert any("cores" in p for p in check_tool.rules_problems(tmp_path))


def test_the_loaded_config_carries_the_machines_and_none_without_role(tmp_path):
    (tmp_path / "harness.toml").write_text('[check]\nremote = ["imac:~/g"]\n[machines]\nimac = { ssh = "imac", dir = "~/g", min_free_gb = 5 }\n')
    assert check_tool.load(tmp_path).machines == ()


def test_two_runs_at_once_land_on_two_runners():
    ms = _ms()
    first, _ = machines.place(ms.values(), ROWS, "check", 1010.0)
    with machines.take(first, "check"):
        second, why = machines.place(ms.values(), ROWS, "check", 1010.0)
    assert {first.name, second.name} == {"imac", "m4air"}, why


def test_placement_is_lowest_running_over_declared_slots_then_load_per_core():
    ms = _ms()
    assert machines.place(ms.values(), ROWS, "check", 1010.0)[0].name == "m4air", "both idle: the lower load per core"
    with machines.take(ms["m4air"], "check"):
        assert machines.place(ms.values(), ROWS, "check", 1010.0)[0].name == "imac"


def test_a_runner_declaring_no_slots_of_a_kind_is_never_placed_that_kind_and_is_named():
    """A runner without Xcode declares build_slots = 0: a build never waits on it (take() would wait forever), it is named in why."""
    doc = {**DOC, "machines": {**DOC["machines"], "imac": {**DOC["machines"]["imac"], "build_slots": 0}}}
    ms = _ms(doc)
    with machines.take(ms["m4air"], "build"):
        m, why = machines.place(ms.values(), ROWS, "build", 1010.0)
        assert m.name == "m4air" and "waits on m4air" in why and "imac declares no build slots" in why
    only = {k: v for k, v in ms.items() if k != "m4air"}
    m, why = machines.place(only.values(), ROWS, "build", 1010.0)
    assert m is None and "imac declares no build slots" in why


@pytest.mark.parametrize("bad", [-1, 1.5, "2", True])
def test_a_negative_or_non_integer_slot_count_is_refused(bad):
    doc = {**DOC, "machines": {**DOC["machines"], "imac": {**DOC["machines"]["imac"], "check_slots": bad}}}
    with pytest.raises(ValueError, match=r"imac.*check_slots"):
        machines.declared(doc)


def test_a_runner_of_two_build_slots_runs_two_builds_and_a_third_waits_with_a_row():
    imac = _ms()["imac"]
    with machines.take(imac, "build", what="a"), machines.take(imac, "build", what="b"):
        assert machines.running(imac, "build") == 2
        got = []
        t = threading.Thread(target=lambda: got.append(machines.take(imac, "build", what="c", poll_s=0.05).__enter__()))
        t.start()
        time.sleep(0.3)
        assert not got, "the third build waits"
        waits = [r for r in journal.read() if r["event"] == "slot-wait"]
        assert len(waits) == 1 and waits[0]["machine"] == "imac" and waits[0]["what"] == "c"
        assert [w["what"] for w in machines.waiting()] == ["c"]
    t.join(5)
    assert got == [1] or got == [0], "it takes the freed slot"


def test_the_train_has_first_call_on_build_slot_zero():
    imac = _ms()["imac"]
    with machines.take(imac, "build") as i:
        assert i == 1, "a step leaves slot 0 for the train"
        with machines.take(imac, "build", train=True) as j:
            assert j == 0


def test_the_m4_air_never_holds_a_build_and_three_check_slots_at_once():
    m4 = _ms()["m4air"]
    with machines.take(m4, "check"), machines.take(m4, "check"), machines.take(m4, "build"):
        assert not machines.room(m4, "check"), "two checks beside a build: no third"
        release = threading.Event()

        def waiter():  # ends with the test: a waiter left polling takes a slot in a later test's state dir (journal.STATE is global)
            with machines.take(m4, "check", poll_s=0.05):
                release.wait(5)
        t = threading.Thread(target=waiter, daemon=True)
        t.start()
        time.sleep(0.3)
        assert (machines.running(m4, "check"), machines.running(m4, "build")) == (2, 1)
    release.set()
    t.join(5)
    m4b = _ms()["m4air"]
    with machines.take(m4b, "check"), machines.take(m4b, "check"), machines.take(m4b, "check"):
        assert not machines.room(m4b, "build"), "three checks running: no build beside them"


def test_with_a_runner_slot_free_nothing_is_placed_on_this_mac_and_with_spare_false_nothing_ever_is():
    ms = _ms()
    assert machines.place(ms.values(), ROWS, "check", 1010.0, land_load=0.0)[0].role == "runner"
    held = [machines.take(m, "check") for m in (ms["imac"], ms["m4air"]) for _ in range(m.check_slots)]
    for h in held:
        h.__enter__()
    m, why = machines.place(ms.values(), ROWS, "check", 1010.0, land_load=0.0)
    assert m.role == "runner" and "every" in why, "spare = false: the land Mac never takes it; it waits on a runner"
    spare = {**ms, "pro": machines.Machine(**{**ms["pro"].__dict__, "spare": True})}
    assert machines.place(spare.values(), ROWS, "check", 1010.0, land_load=0.2)[0].name == "pro", "spare, every runner slot busy, load low"
    assert machines.place(spare.values(), ROWS, "check", 1010.0, land_load=0.9)[0].role == "runner", "its load over 0.7 a core"
    assert machines.place(spare.values(), ROWS, "build", 1010.0, land_load=0.0)[0].role == "runner", "never a build on the land Mac"


def test_a_runner_under_its_free_disk_floor_is_skipped_with_a_route_row_and_no_red(monkeypatch):
    ms = _ms()
    rows = {**ROWS, "m4:~/g": _row("m4:~/g", cores=10, load=1.0, free_gb=5.0)}
    m, why = machines.place(ms.values(), rows, "check", 1010.0)
    assert m.name == "imac" and "m4air: 5 GiB free, under 20" in why
    rows["imac:~/g"] = _row("imac:~/g", free_gb=3.0)
    m, why = machines.place(ms.values(), rows, "check", 1010.0)
    assert m is None and "under 20" in why
    monkeypatch.setattr(check_tool, "runner_rows", lambda: _now(rows))  # _run reads the real clock
    cfg = check_tool.Config(remotes=("imac:~/g", "m4:~/g"), machines=tuple(ms.values()))
    monkeypatch.setattr(check_tool, "_remote_run", lambda *a, **k: pytest.fail("no runner fits: nothing runs"))
    monkeypatch.setattr(check_tool, "_local", lambda *a, **k: pytest.fail("never this Mac"))
    r = check_tool._run("pytest", ["python", "-m", "pytest", "tests/a.py"], "/tmp", 5, cfg, remote=True)
    assert r["not_run"] and r["ok"] and "under 20" in r["stdout_tail"], "NOT RUN, never a red"
    route = [x for x in journal.read() if x["event"] == "route"]
    assert len(route) == 1 and route[0]["where"] == "not run" and "under 20" in route[0]["why"]


def test_a_runner_whose_swap_grew_over_five_minutes_takes_no_new_work_load_alone_never_refuses():
    ms = _ms()
    hist = [_row("m4:~/g", swap_mb=100.0, at=800.0), _row("m4:~/g", swap_mb=900.0, at=1000.0)]
    m, why = machines.place(ms.values(), ROWS, "check", 1010.0, history=hist)
    assert m.name == "imac" and "swap" in why
    loaded = {**ROWS, "imac:~/g": _row("imac:~/g", load=80.0), "m4:~/g": _row("m4:~/g", load=90.0)}
    assert machines.place(ms.values(), loaded, "check", 1010.0)[0] is not None


def test_a_placed_check_rung_runs_on_the_slots_own_gate_dir_with_the_machines_test_workers(monkeypatch):
    ms = _ms()
    monkeypatch.setattr(check_tool, "runner_rows", lambda: _now(ROWS))
    cfg = check_tool.Config(remotes=("imac:~/g", "imac:~/g2", "m4:~/g"), machines=tuple(ms.values()))
    ran = []
    monkeypatch.setattr(check_tool, "_remote_run", lambda name, argv, root, t, c, extra, cwd, remote="", workers=None, slot=None:
                        ran.append((remote, workers)) or {"ok": True, "exit_code": 0})
    check_tool._run("pytest", ["python", "-m", "pytest", "tests/a.py"], "/tmp", 5, cfg, remote=True)
    assert ran == [("m4:~/g", 2)]


def test_a_placed_check_rung_holds_its_own_slots_lock_on_the_remote_not_the_gate_dirs_heavy_lock(tmp_path, monkeypatch):
    ms = _ms()
    monkeypatch.setattr(check_tool, "runner_rows", lambda: _now(ROWS))
    monkeypatch.setattr(check_tool, "_ship", lambda root, cfg, remote="": "/v/gate/tree")
    monkeypatch.setattr(check_tool, "_remote_back", lambda remote: None)
    locks = []
    real = check_tool._remote_heavy
    monkeypatch.setattr(check_tool, "_remote_heavy", lambda py, lock, script, **k: locks.append(lock) or real(py, lock, script, **k))
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: {"exit_code": 0, "ok": True, "stderr_tail": ""})
    cfg = check_tool.Config(remotes=("imac:~/g", "imac:~/g2", "m4:~/g"), machines=tuple(ms.values()))
    check_tool._run("pytest", ["python", "-m", "pytest", "tests/a.py"], str(tmp_path), 5, cfg, remote=True)
    assert locks == ["/v/gate/check-slot-3.lock"], "m4air's top check slot (4 slots, a non-train take starts at the top)"


def test_one_capacity_row_a_minute_per_mac():
    ms = _ms()
    with machines.take(ms["imac"], "check"):
        assert machines.capacity(ms.values(), ROWS, waiting_n=3, now=1000.0, land_load=1.6)
        assert machines.capacity(ms.values(), ROWS, waiting_n=3, now=1030.0, land_load=1.6) is None, "under a minute: no row"
    rows = [r for r in journal.read() if r["event"] == "capacity"]
    assert len(rows) == 1 and rows[0]["waiting"] == 3
    imac = rows[0]["macs"]["imac"]
    assert (imac["check"], imac["check_slots"], imac["load_per_core"], imac["free_gb"]) == (1, 5, 0.5, 50.0)
    assert rows[0]["macs"]["pro"]["load_per_core"] == 0.2
    assert "imac 1/5" in machines.capacity_line(journal.read())


def test_three_waiting_steps_and_an_idle_runner_write_exactly_one_idle_while_waiting_row_per_10_min():
    ms = _ms()
    waiting = [{"what": f"step {i}", "since": 0.0, "why": "red-on-base waits for a check slot"} for i in range(3)]
    for now in (600.0, 700.0, 1100.0):
        machines.idle_while_waiting(ms.values(), waiting, now)
    assert len([r for r in journal.read() if r["event"] == "idle-while-waiting"]) == 1
    machines.idle_while_waiting(ms.values(), waiting, 1201.0)
    rows = [r for r in journal.read() if r["event"] == "idle-while-waiting"]
    assert len(rows) == 2 and "step 0" in rows[0]["waited"] and rows[0]["idle"] == ["imac", "m4air"] and rows[0]["why"]


def test_a_short_wait_or_a_busy_pool_writes_no_idle_row():
    ms = _ms()
    assert machines.idle_while_waiting(ms.values(), [{"what": "s", "since": 500.0, "why": ""}], 600.0) is None
    held = [machines.take(m, "check") for m in (ms["imac"], ms["m4air"]) for _ in range(m.check_slots // 2 + 1)]
    for h in held:
        h.__enter__()
    assert machines.idle_while_waiting(ms.values(), [{"what": "s", "since": 0.0, "why": ""}], 900.0) is None


def test_the_loop_tick_writes_the_capacity_and_idle_rows_from_the_pinned_rules_and_nothing_without_role(tmp_path, monkeypatch):
    """Items 6/7 wired: the loop's tick counts what waits (slot waiters plus `done` steps waiting for a check) into one capacity row
    and, after 10 min with a runner idle, one idle-while-waiting row naming them. Rules without `role`: no row."""
    from fichero_builder import queue
    root = tmp_path / "r"
    root.mkdir()
    (root / "harness.toml").write_text('[check]\nremote = ["imac:~/g"]\n[machines]\nimac = { ssh = "imac", dir = "~/g", min_free_gb = 5 }\n')
    assert queue.machines_tick(root, now=2000.0) is None and not journal.read()
    (root / "harness.toml").write_text(
        '[check]\nremote = ["imac:~/g"]\n[machines]\nimac = { role = "runner", ssh = "imac", cores = 8, ram_gb = 32, check_slots = 5,'
        ' build_slots = 2, test_workers = 2, min_free_gb = 20, work_root = "/v", checks_beside_build = 5 }\n')
    (tmp_path / "b1").write_text("brief 1")
    queue.add("m1", "/w/m1", "1", str(tmp_path / "b1"), [7])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head="h1", entered_at=1000.0)
    queue.save(lanes)
    monkeypatch.setattr(check_tool, "runner_rows", lambda: {"imac:~/g": _row("imac:~/g", at=1990.0)})
    queue.machines_tick(root, now=2000.0)
    cap = [r for r in journal.read() if r["event"] == "capacity"]
    idle = [r for r in journal.read() if r["event"] == "idle-while-waiting"]
    assert len(cap) == 1 and cap[0]["waiting"] == 1 and cap[0]["macs"]["imac"]["check_slots"] == 5
    assert len(idle) == 1 and "m1" in idle[0]["waited"] and idle[0]["idle"] == ["imac"] and "check" in idle[0]["why"]


def test_the_status_text_carries_the_latest_capacity_line_and_none_without_a_row():
    from fichero_builder import console
    assert console.status([], [])["capacity"] == ""
    row = {"event": "capacity", "ts": "2026-12-04T10:00:00", "waiting": 2,
           "macs": {"imac": {"check": 1, "check_slots": 5, "build": 0, "build_slots": 2}}}
    assert "imac 1/5" in console.status([row], [])["capacity"]


def test_the_land_mac_never_takes_the_swift_tests_with_machines_declared(tmp_path):
    """local.throughput.this-mac-lands: with role entries, "local" is never kept for a build or Swift tests, even with
    local_fallback on and this Mac's own row saying gui True; without them it is kept as today."""
    from dataclasses import replace
    journal.append("runner", **{**_row("localhost:~/g"), "gui": True})
    alone = check_tool.Config(swift_tests=("xb", "test"), build_remote="local", build_remotes=("local",), local_fallback=True)
    assert check_tool._build_hosts(check_tool.routed(alone, alone.swift_tests, "swift-tests", gui=True)) == ("local",)
    on = replace(alone, machines=tuple(_ms().values()))
    r = check_tool.routed(on, on.swift_tests, "swift-tests", gui=True)
    assert check_tool._build_hosts(r) == () and r.build_remote == "", "NOT RUN, never this Mac"


def test_a_build_with_machines_declared_takes_a_runner_build_slot_and_is_not_run_when_none_fits(monkeypatch):
    """.one-heavy-per-machine: the heavy lock is per build slot. The build goes to a runner's gate dir holding one build slot (its
    remote lock file is that slot's), one `route` row says where; no runner admitted: NOT RUN, never this Mac and never a red."""
    ms = _ms()
    monkeypatch.setattr(check_tool, "runner_rows", lambda: _now(ROWS))
    cfg = check_tool.Config(remotes=("imac:~/g", "imac:~/g2", "m4:~/g"), build=("xb", "build"), build_remotes=("imac:~/g", "m4:~/g"),
                            build_remote="imac:~/g", machines=tuple(ms.values()))
    ran = []
    monkeypatch.setattr(check_tool, "_remote_build", lambda root, c, cmd=(), name="build", **k:
                        ran.append((c.build_remote, check_tool.BUILD_SLOT[0])) or {"ok": True, "skipped": False, "results": []})
    monkeypatch.setattr(check_tool, "_build_locked", lambda *a, **k: pytest.fail("never this Mac"))
    assert check_tool._build_one("/tmp", ["App/a.swift"], cfg, cfg.build, "build")["ok"]
    assert len(ran) == 1 and ran[0][0] in ("imac:~/g", "imac:~/g2", "m4:~/g") and ran[0][1] is not None
    assert [x["where"] for x in journal.read() if x["event"] == "route"] in (["imac"], ["m4air"])
    low = {k: {**r, "free_gb": 1.0} for k, r in ROWS.items()}
    monkeypatch.setattr(check_tool, "runner_rows", lambda: _now(low))
    r = check_tool._build_one("/tmp", ["App/a.swift"], cfg, cfg.build, "build")
    assert r["not_run"] and "under 20" in r["stdout_tail"] and len(ran) == 1


def test_a_waiter_that_fails_while_polling_leaves_no_waiting_marker(monkeypatch):
    imac = _ms()["imac"]
    with machines.take(imac, "build", what="a"), machines.take(imac, "build", what="b"):
        def boom(_s):
            raise RuntimeError("poll failed")
        monkeypatch.setattr(machines.time, "sleep", boom)
        with pytest.raises(RuntimeError):
            machines.take(imac, "build", what="c").__enter__()
        assert machines.waiting() == []


def test_runner_history_keeps_the_window_and_stops_at_the_first_old_row(monkeypatch):
    t = time.mktime(time.strptime("2026-12-05T10:00:00", "%Y-%m-%dT%H:%M:%S"))
    rows = [{"event": "runner", "runner": "x", "ts": ts} for ts in ("2026-12-05T08:00:00", "2026-12-05T09:58:00", "2026-12-05T09:59:30")]
    monkeypatch.setattr(journal, "read_cached", lambda **_k: rows)
    got = check_tool._runner_history(t, 300)
    assert [r["ts"] for r in got] == ["2026-12-05T09:58:00", "2026-12-05T09:59:30"]


def test_the_status_line_skips_the_writers_capacity_rows_that_carry_no_macs():
    rows = [{"event": "capacity", "waiting": 1, "macs": {"imac": {"check": 1, "check_slots": 5, "build": 0, "build_slots": 2}}},
            {"event": "capacity", "writers": 3, "was": 4, "reason": "pile"}]
    assert machines.capacity_line(rows) == "slots (checks+builds): imac 1/5+0/2; 1 waiting"


def _sys(free, floor=None):
    doc = {**DOC, "machines": {**DOC["machines"], "imac": {**DOC["machines"]["imac"], **({"sys_min_free_gb": floor} if floor else {})}}}
    return _ms(doc)


def test_a_runner_whose_system_volume_is_under_its_floor_takes_no_new_work_and_names_the_disk():
    ms = _sys(3.0)
    rows = {**ROWS, "imac:~/g": _row("imac:~/g", free_sys_gb=3.1), "m4:~/g": _row("m4:~/g", cores=10, load=1.0, free_sys_gb=100.0)}
    m, why = machines.place(ms.values(), rows, "check", 1010.0)
    assert m.name == "m4air" and "imac: 3.1 GiB free on the system volume, under 15" in why
    assert ms["imac"].sys_min_free_gb == 15.0
    assert _sys(3.0, 2.0)["imac"].sys_min_free_gb == 2.0
    _, why = machines.place(_sys(3.0, 2.0).values(), rows, "check", 1010.0)
    assert "system volume" not in why, "a lower floor of its own admits it"


def test_the_watch_raises_one_alert_on_the_first_probe_under_the_floor_and_runs_du_once(monkeypatch):
    ms = tuple(_ms().values())
    calls = []
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, *a, **k: calls.append(host) or types.SimpleNamespace(
        stdout=b"2097152 /Volumes/b/Library\n1048576 /private/var/vm\n", returncode=0, stderr=b""))
    prev = None
    for free in (3.0, 2.7, 2.4):  # the free space changes each tick: still one alert, one du
        row = {"free_sys_gb": free}
        check_tool.sysdisk_watch(ms, "imac", row, prev)
        prev = row
    alerts = [r for r in journal.read() if r["event"] == "alert"]
    assert len(alerts) == 1 and alerts[0]["step"] == "rung-system-disk" and calls == ["imac"]
    assert "imac" in alerts[0]["what"] and "3 GiB" in alerts[0]["what"] and "/Volumes/b/Library 2.0 GiB" in alerts[0]["what"]


def test_the_ladder_process_reads_the_journalled_row_not_a_global(monkeypatch):
    ms = tuple(_ms().values())
    journal.append("runner", runner="imac:~/g", host="imac", free_sys_gb=3.0)
    disk = "imac: 3 GiB free on /System/Volumes/Data, under 15"
    assert check_tool.with_disk_cause("the run timed out", ms, "imac:~/g") == f"the run timed out; likely cause: {disk}"
    assert check_tool.with_disk_cause("", ms, "imac:~/g") == ""
    assert check_tool.with_disk_cause("x", ms, "m4:~/g") == "x"
    fit = {**_row("imac:~/g"), "free_ram_gb": 99.0, "load": 0.1, "free_tmp_gb": 9.0}
    assert check_tool.runner_unfit({**fit, "free_sys_gb": 3.0}, check_tool.Config(machines=ms)) == disk
    assert check_tool.runner_unfit(fit, check_tool.Config(machines=ms)) == disk, "the row without the reading uses the journalled one"
    journal.append("runner", runner="imac:~/g", host="imac", free_sys_gb=40.0)
    assert check_tool.with_disk_cause("x", ms, "imac") == "x"
    assert check_tool.runner_unfit({**fit, "free_sys_gb": 40.0}, check_tool.Config(machines=ms)) != disk


def test_the_probe_script_reads_the_system_data_volume():
    assert "/System/Volumes/Data" in check_tool.PROBE and "sysfree" in check_tool.PROBE


def test_a_machine_without_the_capability_is_never_chosen_whatever_its_place_in_the_list():
    """pool.machines-declare-capabilities: a runner declaring check_slots = 0 gets no check, listed first or last, however idle."""
    doc = {**DOC, "machines": {**DOC["machines"], "imac": {**DOC["machines"]["imac"], "check_slots": 0}}}
    for order in (("imac", "m4air"), ("m4air", "imac")):
        ms = _ms(doc)
        picked = [machines.place([ms[n] for n in order], ROWS, "check", 1010.0)[0] for _ in range(3)]
        assert [m.name for m in picked] == ["m4air"] * 3
