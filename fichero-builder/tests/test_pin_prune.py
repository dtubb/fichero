"""local.pin.hourly-prune (manager 2026-12-18: 169 pinned copies, ~24 GB, nothing pruned them; the disk hit its floor)."""
from __future__ import annotations

import json
import os
import subprocess
import time

import pytest

from fichero_builder import journal, pin_prune, queue


def g(d, *a):
    return subprocess.run(["git", "-C", str(d), *a], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    repo, pins = tmp_path / "engine", tmp_path / "pinned"
    repo.mkdir(), pins.mkdir()
    g(repo, "init", "-q", "-b", "integration")
    shas = []
    for i in range(4):
        (repo / "f.txt").write_text(f"{i}\n")
        g(repo, "add", ".")
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", f"c{i}"], check=True,
                       env={**os.environ, "GIT_COMMITTER_DATE": f"2026-12-1{i}T00:00:00"})
        shas.append(g(repo, "rev-parse", "HEAD"))
    for s in shas:
        g(repo, "branch", f"pinned-{s[:7]}", s), g(repo, "worktree", "add", "-q", str(pins / f"pinned-{s[:7]}"), f"pinned-{s[:7]}")
    (tmp_path / "harness.toml").write_text(f'[check]\nengine_repo = "{repo}"\n[land]\npinned_dir = "{pins}"\n')
    monkeypatch.setattr(queue, "load", lambda: [])
    return repo, pins, [f"pinned-{s[:7]}" for s in shas], tmp_path


def test_a_referenced_pin_survives_and_an_old_unreferenced_one_goes(world, monkeypatch):
    repo, pins, names, root = world
    oldest, used, *_ = names
    monkeypatch.setattr(queue, "load", lambda: [{"id": "x", "session_pin": str(pins / used), "cursor": 0, "steps": [{"state": "sent"}]},
                                                {"id": "done", "session_pin": str(pins / oldest), "cursor": 1, "steps": [{"state": "landed"}]}])
    monkeypatch.setattr(pin_prune, "KEEP", 2)
    assert pin_prune.when_due(root) == "1 removed"
    left = sorted(p.name for p in pins.iterdir())
    assert used in left, "the session pin of a lane with steps left stays; a finished lane's does not hold its copy"
    assert oldest not in left and f"pinned-{oldest[7:]}" not in g(repo, "branch", "--list", "pinned-*"), "an old copy no one names goes, branch too"
    assert set(names[2:]) <= set(left), "the newest KEEP stay"
    row = [r for r in journal.read() if r["event"] == "pin-prune"][-1]
    assert row["removed"] == 1 and row["names"] == [oldest] and row["freed_mb"] >= 0 and row["left"] == 3
    assert pin_prune.when_due(root) == "", "at most once an hour"


def test_a_name_in_a_recent_ladder_json_or_a_running_command_is_kept_and_a_stale_json_keeps_nothing(world, monkeypatch):
    repo, pins, names, root = world
    (journal.STATE / "ladder-x.json").write_text(json.dumps({"pinned": str(pins / names[0])}))
    stale = journal.STATE / "ladder-old.json"
    stale.write_text(json.dumps({"pinned": str(pins / names[1])}))
    old = time.time() - 3 * 3600  # an active check's ladder is written each rung: one 3 h old names nothing in use
    os.utime(stale, (old, old))
    keep = pin_prune.referenced(ps=f"python -m x --pinned {pins / names[2]}\n")
    assert names[0] in keep and names[2] in keep and names[1] not in keep
    gone, _b = pin_prune.prune(str(repo), pins, keep, newest=0)
    assert sorted(gone) == sorted([names[1], names[3]])
    assert sorted(p.name for p in pins.iterdir()) == sorted([names[0], names[2]])


def test_pyc_of_another_user_go_as_the_jail_user_and_a_copy_still_there_is_named_not_counted(world, monkeypatch):
    """12-18: in 5 pins the loop's user could not delete fichero_builder/__pycache__/*.pyc a worker wrote ("Permission denied")."""
    repo, pins, names, root = world
    old = names[0]
    (pins / old / "pkg" / "__pycache__").mkdir(parents=True)
    (pins / old / "pkg" / "__pycache__" / "x.pyc").write_text("pyc")
    ran = []
    gone, _b = pin_prune.prune(str(repo), pins, set(), newest=3, as_jail=lambda script: ran.append(script) or subprocess.run(["sh", "-c", script]))
    assert gone == [old] and not (pins / old).exists() and "__pycache__" in ran[0] and str(pins / old) in ran[0]
    # a copy the jail user cannot clear either stays on disk: named in `stuck`, its branch kept, not counted
    nxt = names[1]
    real_rmtree, real_run, stuck = pin_prune.shutil.rmtree, subprocess.run, []
    monkeypatch.setattr(pin_prune.shutil, "rmtree", lambda p, ignore_errors=False: None)
    monkeypatch.setattr(pin_prune.subprocess, "run", lambda argv, **k: subprocess.CompletedProcess(argv, 0, "", "")
                        if argv[3:5] == ["worktree", "remove"] else real_run(argv, **k))
    gone, _b = pin_prune.prune(str(repo), pins, set(), newest=2, stuck=stuck)
    monkeypatch.setattr(pin_prune.shutil, "rmtree", real_rmtree)
    monkeypatch.setattr(pin_prune.subprocess, "run", real_run)
    assert gone == [] and stuck == [nxt] and (pins / nxt).is_dir() and nxt in g(repo, "branch", "--list", "pinned-*")


def test_a_jailed_command_writes_its_pyc_under_the_workroot_never_into_a_pin():
    from fichero_builder import jail
    j = jail.Jail(user="w", workroot="/wr")
    argv = j.argv(["python", "-c", "1"], env={"PATH": "/usr/bin"})
    assert "PYTHONPYCACHEPREFIX=/wr/.pycache" in argv


def test_names_in_old_state_files_and_worker_settings_hold_nothing_but_a_running_trains_record_does(world, monkeypatch):
    """12-18 16:23: kept_referenced=338 (every name in any state or workroot json of 24 h) held 112 copies; the disk hit its floor."""
    repo, pins, names, root = world
    (journal.STATE / "verdicts-x.json").write_text(json.dumps({"pinned": str(pins / names[0])}))
    (journal.STATE / "run-train-1.json").write_text(json.dumps({"pinned": names[1]}))
    old = time.time() - 5 * 3600
    os.utime(journal.STATE / "run-train-1.json", (old, old))
    monkeypatch.setattr(queue, "load", lambda: [{"id": "q", "cursor": 0, "steps": [{"state": "queued", "pinned": str(pins / names[2])}, {"pinned": str(pins / names[3])}]}])
    assert pin_prune.referenced(ps="") == {names[1], names[2]}


def test_a_pin_a_live_writer_session_runs_from_survives_a_rotation_even_when_its_cursor_is_past_the_steps(world, monkeypatch):
    """#8591 (12-24): a rotation deleted a pinned folder while writer sessions still had hooks in it; every Bash call was refused."""
    repo, pins, names, root = world
    oldest, *_ = names
    monkeypatch.setattr(queue, "load", lambda: [{"id": "live", "session_pin": str(pins / oldest), "cursor": 1, "steps": [{"state": "sent"}]}])
    gone, _b = pin_prune.prune(str(repo), pins, pin_prune.referenced(ps=""), newest=1)
    assert oldest not in gone and (pins / oldest).is_dir(), "a registered session still alive on the pin keeps its folder"
    assert f"pinned-{oldest[7:]}" in g(repo, "branch", "--list", "pinned-*")


def test_a_pin_no_live_writer_session_runs_from_is_removed_by_a_rotation(world, monkeypatch):
    """#8591: a folder with no session on it is still removed by the rotation."""
    repo, pins, names, root = world
    oldest, *_ = names
    monkeypatch.setattr(queue, "load", lambda: [{"id": "done", "session_pin": str(pins / oldest), "cursor": 1, "steps": [{"state": "landed"}]}])
    gone, _b = pin_prune.prune(str(repo), pins, pin_prune.referenced(ps=""), newest=1)
    assert oldest in gone and not (pins / oldest).exists()


@pytest.mark.parametrize("state", ["parked", "dropped", "retired", "closed-out"])
def test_a_lane_whose_only_step_is_finished_without_landing_loses_its_pin_on_rotation(world, monkeypatch, state):
    """#8591 review: a parked or dropped step is no work in flight, so its lane's session_pin must not hold the copy forever."""
    repo, pins, names, root = world
    oldest, *_ = names
    monkeypatch.setattr(queue, "load", lambda: [{"id": "p", "session_pin": str(pins / oldest), "cursor": 0, "steps": [{"state": state}]}])
    assert oldest not in pin_prune.referenced(ps="")
    gone, _b = pin_prune.prune(str(repo), pins, pin_prune.referenced(ps=""), newest=1)
    assert oldest in gone and not (pins / oldest).exists()
