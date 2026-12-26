"""#8262 builder-throughput.test-semaphore: a machine-wide semaphore of N flock slots on test runs."""
from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from fichero_builder import jail, pytest_slots


def test_a_third_run_waits_and_says_so_until_a_slot_frees(tmp_path):
    said, now = [], [0.0]

    def sleep(_s):
        now[0] += 10
        if now[0] >= 40:
            second.__exit__(None, None, None)  # the holder of slot 2 finishes: the waiter gets it

    d = tmp_path / "slots"
    with pytest_slots.slot(d, 2, "a") as one:
        second = pytest_slots.slot(d, 2, "b")
        two = second.__enter__()
        assert {one, two} == {1, 2}
        with pytest_slots.slot(d, 2, "c", say=said.append, clock=lambda: now[0], sleep=sleep) as three:
            assert three == two
    assert said[0].startswith("waiting for a test slot (2 in all, held by ")
    assert "a" in said[0] and "b" in said[0]
    assert any(s.startswith("waiting") for s in said[1:]) and said[-1].startswith(f"test slot {three} taken after 40 s")


def test_the_wrapper_is_executable_and_runs_the_real_pytest_under_a_slot(tmp_path, monkeypatch):
    (tmp_path / "wr").mkdir()
    b = pytest_slots.install_wrapper(str(tmp_path / "wr"), 2)
    wrapper = os.path.join(b, "pytest")
    assert os.stat(wrapper).st_mode & stat.S_IXUSR
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "pytest").write_text("#!/bin/sh\necho ran \"$@\"\nexit 3\n")
    (fake / "pytest").chmod(0o755)
    monkeypatch.setenv("PATH", f"{b}:{fake}:{os.environ['PATH']}")
    r = subprocess.run(["sh", wrapper, "-q", "x"], capture_output=True, text=True)
    assert (r.returncode, r.stdout.strip()) == (3, "ran -q x")
    assert (tmp_path / "wr" / ".test-slots" / "slot-1").exists()


def test_the_wrapper_runs_the_python3_on_the_path_not_the_loops_interpreter(tmp_path):
    (tmp_path / "wr").mkdir()
    b = pytest_slots.install_wrapper(str(tmp_path / "wr"), 2)
    text = (Path(b) / "pytest").read_text()
    assert "exec python3 " in text and sys.executable not in text


def test_the_jail_rejects_a_zero_slot_count_and_puts_the_wrapper_first(tmp_path):
    (tmp_path / "harness.toml").write_text('[jail]\nuser = "u"\ntest_slots = 0\n')
    with pytest.raises(ValueError, match="test_slots"):
        jail.load(tmp_path)
    wr = tmp_path / "wr"
    wr.mkdir()
    (tmp_path / "harness.toml").write_text(f'[jail]\nuser = "u"\nworkroot = "{wr}"\n')
    j = jail.load(tmp_path)
    assert j.test_slots == 2
    argv = j.argv(["true"], env={"PATH": "/usr/bin"})
    path = next(a for a in argv if a.startswith("PATH="))
    assert path.startswith(f"PATH={wr}/.bin:")


def test_the_check_rung_takes_a_slot_only_for_pytest_run_here(tmp_path):
    wr = tmp_path / "wr"
    wr.mkdir()
    j = jail.Jail(user="u", workroot=str(wr), sudo="sudo", enabled=True, test_slots=1)
    seen = []

    def inside():
        seen.append((wr / ".test-slots" / "slot-1").exists() and bool((wr / ".test-slots" / "slot-1").read_text()))
        return "r"
    assert pytest_slots.held_local(j, "pytest", inside) == "r" and pytest_slots.held_local(j, "ruff", inside) == "r"
    assert seen == [True, False] and (wr / ".test-slots" / "slot-1").read_text() == ""
    assert pytest_slots.held_local(None, "pytest", inside) == "r"


def test_main_runs_the_command_and_returns_its_code(tmp_path):
    code = pytest_slots.main(["run", str(tmp_path / "s"), "1", "--", sys.executable, "-c", "raise SystemExit(5)"])
    assert code == 5


def test_a_planted_symlink_is_never_followed_for_a_slot_or_the_wrapper(tmp_path):
    victim = tmp_path / "victim"
    victim.write_text("keep")
    d = tmp_path / "wr" / ".test-slots"
    d.mkdir(parents=True)
    for i in (1, 2):
        (d / f"slot-{i}").symlink_to(victim)
    with pytest.raises(OSError), pytest_slots.slot(d, 2, "x"):
        pass
    b = tmp_path / "wr" / ".bin"
    b.mkdir()
    (b / "pytest").symlink_to(victim)
    (b / "pytest_slots.py").symlink_to(victim)
    pytest_slots.install_wrapper(str(tmp_path / "wr"), 3)
    assert victim.read_text() == "keep" and not victim.stat().st_mode & 0o111
    assert not (b / "pytest").is_symlink() and os.access(b / "pytest", os.X_OK)


def test_a_slots_dir_planted_as_a_symlink_is_refused_and_its_target_left_alone(tmp_path):
    victim = tmp_path / "victim"
    victim.mkdir()
    victim.chmod(0o700)
    wr = tmp_path / "wr"
    wr.mkdir()
    (wr / ".test-slots").symlink_to(victim)
    with pytest.raises(OSError), pytest_slots.slot(wr / ".test-slots", 2, "x"):
        pass
    assert victim.stat().st_mode & 0o7777 == 0o700 and not list(victim.iterdir())


def test_a_hard_link_planted_as_a_slot_is_refused_and_its_target_left_alone(tmp_path):
    victim = tmp_path / "victim"
    victim.write_text("keep")
    victim.chmod(0o600)
    d = tmp_path / "wr" / ".test-slots"
    d.mkdir(parents=True)
    os.link(victim, d / "slot-1")
    with pytest.raises(OSError), pytest_slots.slot(d, 2, "x"):
        pass
    assert victim.read_text() == "keep" and victim.stat().st_mode & 0o777 == 0o600


def test_no_test_slot_is_given_while_a_swift_test_host_launches_and_it_resumes_after(tmp_path):
    j = jail.Jail(user="u", workroot=str(tmp_path), test_slots=2)
    said, now = [], [0.0]
    gate = pytest_slots.swift_launch(j)

    def sleep(_s):
        now[0] += 10
        if now[0] >= 30:
            gate.__exit__(None, None, None)  # the canary has run: the Swift run lets go

    gate.__enter__()
    with pytest_slots.slot(tmp_path / ".test-slots", 2, "w", say=said.append, clock=lambda: now[0], sleep=sleep) as i:
        assert i == 1
    assert said[0].startswith("waiting: a Swift test host is launching") and now[0] == 30


def test_a_slot_already_held_goes_on_when_a_swift_run_starts(tmp_path):
    j = jail.Jail(user="u", workroot=str(tmp_path), test_slots=2)
    with pytest_slots.slot(tmp_path / ".test-slots", 2, "a"):
        with pytest_slots.swift_launch(j):
            pass


def test_a_swift_gate_held_elsewhere_or_planted_as_a_link_never_fails_the_run(tmp_path):
    j = jail.Jail(user="u", workroot=str(tmp_path), test_slots=2)
    with pytest_slots.swift_launch(j):
        with pytest_slots.swift_launch(j, wait_s=0.6):  # held: the run goes ahead ungated
            ran = True
    assert ran
    gate = tmp_path / ".test-slots" / pytest_slots.SWIFT_GATE
    gate.unlink()
    gate.symlink_to(tmp_path / "elsewhere")  # a planted link: refused, logged, the run goes on
    with pytest_slots.swift_launch(j):
        ran = "again"
    assert ran == "again"


def test_install_wrapper_makes_the_slots_dir_gate_and_slot_files_as_the_owner(tmp_path):
    pytest_slots.install_wrapper(str(tmp_path), 3)
    d = tmp_path / ".test-slots"
    assert stat.S_IMODE(d.stat().st_mode) == 0o755
    assert sorted(p.name for p in d.iterdir()) == ["slot-1", "slot-2", "slot-3", pytest_slots.SWIFT_GATE]
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o644 for p in d.iterdir())


def test_a_slot_file_the_caller_cannot_write_is_still_locked_and_yields(tmp_path):
    d = tmp_path / ".test-slots"
    pytest_slots.install_wrapper(str(tmp_path), 1)
    (d / "slot-1").chmod(0o444)
    if os.access(d / "slot-1", os.W_OK):
        pytest.skip("running as a user that ignores file modes")
    with pytest_slots.slot(d, 1, "ro") as i:
        assert i == 1
        with pytest.raises(OSError):  # held: a second taker would wait
            fd = os.open(d / "slot-1", os.O_RDONLY)
            try:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finally:
                os.close(fd)


def test_slot_files_this_user_cannot_create_run_without_a_slot_and_say_so(tmp_path, monkeypatch):
    def missing(dfd, name, d):  # the jail user in the owner's 755 dir: create is refused, the read-only open finds nothing
        raise FileNotFoundError(name)
    monkeypatch.setattr(pytest_slots, "_open_file", missing)
    said = []
    with pytest_slots.slot(tmp_path / ".test-slots", 2, "x", say=said.append) as i:
        assert i == 0
    assert said and "running without a slot" in said[0]


def test_the_owners_wait_is_bounded_for_a_held_slot_and_a_held_gate_then_runs_without_a_slot(tmp_path):
    """#8262: a jail user holding every slot, or the swift-launch gate, must not hang the owner's check rung: after `wait_s` it says so and yields 0."""
    import fcntl
    d = tmp_path / "slots"
    now = [0.0]
    sleep = lambda s: now.__setitem__(0, now[0] + 10)  # noqa: E731  # an injected clock: no real waiting
    with pytest_slots.slot(d, 1, "holder") as held:
        assert held == 1
        said = []
        with pytest_slots.slot(d, 1, "owner", say=said.append, clock=lambda: now[0], sleep=sleep, wait_s=25) as got:
            assert got == 0
        assert any("running without a slot" in s for s in said) and now[0] == 30
    g = os.open(d / pytest_slots.SWIFT_GATE, os.O_RDONLY)  # a read handle is enough to hold the gate
    fcntl.flock(g, fcntl.LOCK_EX)
    try:
        now[0], said = 0.0, []
        with pytest_slots.slot(d, 1, "owner", say=said.append, clock=lambda: now[0], sleep=sleep, wait_s=25) as got:
            assert got == 0
        assert any("running without a slot" in s for s in said)
    finally:
        os.close(g)
