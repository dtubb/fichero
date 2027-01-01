"""#9403: the loop sets its own writer count from the 15-minute load, swap and unreachable gates; harness.toml is never rewritten.
Fake readings drive every step."""
from __future__ import annotations

import pytest

from fichero_builder import journal, worker_count

T0 = 1_800_000_000.0
CALM = {"load15": 5.0, "swap_pct": 10.0, "down": []}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    worker_count.SCALE.clear()
    (tmp_path / "harness.toml").write_text("[queue]\nworkers = 6\nworkers_max = 8\n")
    return tmp_path


def step(root, at, **reading):
    r = {**CALM, **reading}
    return worker_count.scaled(root, at, lambda: r["load15"], lambda: r)


def rows():
    return [r for r in journal.read() if r.get("state") == "workers-scaled"]


def test_load_over_the_ceiling_takes_one_writer_off_with_the_reason_and_the_file_is_untouched(root):
    before = (root / "harness.toml").read_text()
    assert step(root, T0, load15=31.0) == 5
    assert "load15 31 over the ceiling 30" in rows()[0]["detail"] and "6 -> 5" in rows()[0]["detail"]
    assert (root / "harness.toml").read_text() == before


def test_swap_over_85_percent_and_an_unreachable_gate_each_take_one_off(root):
    assert step(root, T0, swap_pct=86.0) == 5 and "swap 86% over 85%" in rows()[0]["detail"]
    assert step(root, T0 + 600, down=["pro-tester"]) == 4 and "pro-tester unreachable" in rows()[1]["detail"]


def test_no_flapping_one_step_per_ten_minutes(root):
    assert step(root, T0, load15=40.0) == 5
    assert step(root, T0 + 599, load15=40.0) == 5 and len(rows()) == 1
    assert step(root, T0 + 600, load15=40.0) == 4 and len(rows()) == 2


def test_never_below_two(root):
    n = [step(root, T0 + 600 * i, load15=99.0) for i in range(8)]
    assert n[-1] == 2 and min(n) == 2


def test_up_one_only_after_fifteen_minutes_under_half_the_ceiling_and_never_over_workers_max(root):
    assert step(root, T0, load15=40.0) == 5
    assert step(root, T0 + 600, load15=10.0) == 5, "calm just began"
    assert step(root, T0 + 1200, load15=10.0) == 5, "calm for 10 minutes"
    assert step(root, T0 + 1500, load15=10.0) == 6 and "under half the ceiling for 15 min" in rows()[-1]["detail"]
    assert step(root, T0 + 1700, load15=10.0) == 6, "one step per 10 minutes"
    assert step(root, T0 + 2100, load15=10.0) == 7
    assert step(root, T0 + 2700, load15=10.0) == 8
    assert step(root, T0 + 3300, load15=10.0) == 8, "workers_max"


def test_a_load_between_half_and_the_ceiling_restarts_the_calm_clock(root):
    step(root, T0, load15=40.0)
    step(root, T0 + 600, load15=10.0)
    step(root, T0 + 1000, load15=20.0)
    assert step(root, T0 + 1700, load15=10.0) == 5, "calm restarted at 1700"


def test_without_workers_max_the_count_is_the_files_and_zero_stays_zero(root):
    (root / "harness.toml").write_text("[queue]\nworkers = 6\n")
    assert step(root, T0, load15=99.0) is None
    (root / "harness.toml").write_text("[queue]\nworkers = 0\nworkers_max = 8\n")
    assert step(root, T0 + 600, load15=99.0) is None and rows() == []


def test_the_ceiling_comes_from_machines(root):
    (root / "harness.toml").write_text("[queue]\nworkers = 6\nworkers_max = 8\n[machines.pro]\nrole = \"land\"\nload_ceiling = 50\n")
    assert step(root, T0, load15=40.0) == 6, "40 is under the imac's 50"
    assert step(root, T0 + 600, load15=51.0) == 5


def test_an_edit_of_the_file_count_starts_the_scale_again_from_the_file(root):
    assert step(root, T0, load15=40.0) == 5
    (root / "harness.toml").write_text("[queue]\nworkers = 7\nworkers_max = 8\n")
    assert step(root, T0 + 60, load15=10.0) == 7


def test_the_tick_uses_the_scaled_count_as_its_slots(root, monkeypatch):
    monkeypatch.setattr(worker_count, "load15", lambda: 40.0)
    monkeypatch.setattr(worker_count, "pressure", lambda: CALM)
    assert worker_count.tick(root, None, 2, 6, now=T0) == (2, 5)
    assert worker_count.tick(root, None, 2, 6, now=T0 + 60) == (2, 5)


def test_a_missing_harness_file_is_the_files_default_with_no_refused_row(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    assert worker_count.tick(tmp_path, None, 2, 6, now=T0) == (2, 2) and not [r for r in journal.read() if "refused" in str(r.get("state"))]


def test_follow_capacity_owning_the_count_switches_scaled_off(root, monkeypatch):
    monkeypatch.setattr(worker_count, "load15", lambda: 99.0)
    assert worker_count.tick(root, None, 2, 6, now=T0, follow=True) == (2, 6) and rows() == []


def test_swap_and_runners_are_not_read_inside_the_ten_minute_hold(root):
    step(root, T0, load15=40.0)
    def boom():
        raise AssertionError("read inside the hold")
    assert worker_count.scaled(root, T0 + 60, lambda: 40.0, boom) == 5
